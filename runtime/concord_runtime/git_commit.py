"""Safe Git commit proposals for one Concord requirement."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any, Iterable


COMMIT_TYPES = (
    "feat", "fix", "refactor", "docs", "test", "chore",
    "build", "ci", "perf", "style", "revert",
)
MESSAGE_RE = re.compile(
    rf"^(?:{'|'.join(COMMIT_TYPES)})(?:\([a-z0-9._/-]+\))?: \S(?:.*\S)?\Z"
)


def validate_commit_message(message: str) -> str:
    if not isinstance(message, str) or not MESSAGE_RE.fullmatch(message):
        raise ValueError("commit message must use Conventional Commit format")
    if len(message) > 50:
        raise ValueError("commit message must not exceed 50 characters")
    if "\n" in message or "\r" in message:
        raise ValueError("commit message must be one line")
    if message.endswith((".", "。")):
        raise ValueError("commit message must not end with punctuation")
    return message


def _normalize_files(files: Iterable[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for value in files:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("commit candidate paths must be non-empty strings")
        portable_value = value.replace("\\", "/")
        path = PurePosixPath(portable_value)
        if (
            path.is_absolute()
            or re.match(r"^[A-Za-z]:/", portable_value)
            or ".." in path.parts
            or str(path) in {"", "."}
        ):
            raise ValueError(f"commit candidate must stay inside the repository: {value}")
        text = str(path)
        if text not in seen:
            normalized.append(text)
            seen.add(text)
    if not normalized:
        raise ValueError("at least one commit candidate is required")
    return normalized


def _git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        check=check,
    )


def _status_entries(root: Path) -> list[dict[str, str]]:
    raw = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    tokens = raw.split(b"\0")
    entries: list[dict[str, str]] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if not token:
            continue
        text = token.decode("utf-8", errors="surrogateescape")
        if len(text) < 4:
            raise ValueError("unexpected git status output")
        xy = text[:2]
        path = text[3:].replace("\\", "/")
        entry = {"xy": xy, "path": path}
        if ("R" in xy or "C" in xy) and index < len(tokens):
            entry["source"] = tokens[index].decode(
                "utf-8", errors="surrogateescape"
            ).replace("\\", "/")
            index += 1
        entries.append(entry)
    return entries


def _display_status(xy: str) -> str:
    if xy == "??" or "A" in xy:
        return "A"
    if "D" in xy:
        return "D"
    if "R" in xy:
        return "R"
    return "M"


def _filesystem_mode(path: Path) -> bytes:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return b"missing"
    return f"{stat.S_IFMT(mode):o}:{mode & 0o111:o}".encode("ascii")


def _fingerprint(root: Path, files: list[dict[str, str]]) -> str:
    digest = hashlib.sha256()
    digest.update(_git(root, "rev-parse", "HEAD").stdout.strip())
    digest.update(b"\0")
    pathspecs = sorted({
        path
        for item in files
        for path in (item["path"], item.get("source"))
        if path is not None
    })
    digest.update(
        _git(
            root, "--literal-pathspecs", "diff", "--binary", "--full-index",
            "HEAD", "--", *pathspecs,
        ).stdout
    )
    digest.update(b"\0")
    for item in files:
        relative = item["path"]
        digest.update(relative.encode("utf-8", errors="surrogateescape"))
        digest.update(b"\0")
        digest.update(item["status"].encode("ascii"))
        digest.update(b"\0")
        digest.update(item.get("source", "").encode("utf-8", errors="surrogateescape"))
        digest.update(b"\0")
        path = root / Path(relative)
        digest.update(_filesystem_mode(path))
        digest.update(b"\0")
        if path.is_symlink():
            digest.update(os.readlink(path).encode("utf-8", errors="surrogateescape"))
        elif path.is_file():
            digest.update(path.read_bytes())
        else:
            digest.update(b"<deleted>")
        digest.update(b"\0")
    return digest.hexdigest()


def inspect_commit_candidates(
    project_root: str | os.PathLike[str],
    candidate_files: Iterable[str],
) -> dict[str, Any]:
    root = Path(project_root).resolve()
    candidates = _normalize_files(candidate_files)
    entries = _status_entries(root)
    by_path: dict[str, dict[str, str]] = {}
    for entry in entries:
        by_path[entry["path"]] = entry
        if "source" in entry:
            by_path[entry["source"]] = entry
    files: list[dict[str, str]] = []
    selected_entries: set[int] = set()
    for candidate in candidates:
        entry = by_path.get(candidate)
        if entry is None:
            raise ValueError(f"commit candidate has no working tree change: {candidate}")
        entry_id = id(entry)
        if entry_id in selected_entries:
            continue
        selected_entries.add(entry_id)
        item = {"path": entry["path"], "status": _display_status(entry["xy"])}
        if "source" in entry:
            item["source"] = entry["source"]
        files.append(item)
    files.sort(key=lambda item: item["path"])

    candidate_set = {
        path
        for entry in entries
        if id(entry) in selected_entries
        for path in (entry["path"], entry.get("source"))
        if path is not None
    }
    unrelated_staged = sorted(
        entry["path"]
        for entry in entries
        if entry["xy"][0] not in {" ", "?"}
        and entry["path"] not in candidate_set
        and entry.get("source") not in candidate_set
    )
    return {
        "files": files,
        "unrelated_staged": unrelated_staged,
        "diff_fingerprint": _fingerprint(root, files),
    }


def execute_commit(
    project_root: str | os.PathLike[str],
    candidate_files: Iterable[str],
    message: str,
    expected_fingerprint: str,
) -> dict[str, Any]:
    root = Path(project_root).resolve()
    files = _normalize_files(candidate_files)
    validate_commit_message(message)
    inspected = inspect_commit_candidates(root, files)
    if inspected["diff_fingerprint"] != expected_fingerprint:
        raise ValueError("candidate diff changed after review")
    if inspected["unrelated_staged"]:
        names = ", ".join(inspected["unrelated_staged"])
        raise ValueError(f"unrelated staged files prevent automatic commit: {names}")
    pathspecs = [item["path"] for item in inspected["files"]]
    _git(root, "--literal-pathspecs", "add", "-A", "--", *pathspecs)
    try:
        _git(root, "commit", "-m", message)
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"git commit failed: {detail}") from exc
    commit_hash = _git(root, "rev-parse", "HEAD").stdout.decode("ascii").strip()
    return {
        "commit_hash": commit_hash,
        "message": message,
        "files": inspected["files"],
    }
