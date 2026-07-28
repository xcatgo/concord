"""Deterministic Markdown state runtime for Concord workflows."""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from fnmatch import fnmatchcase
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


STATE_VERSION = 2

PHASES = {
    "REQUIREMENT_CLARIFICATION",
    "REQUIREMENT_CONFIRMED",
    "TECHNICAL_PLAN",
    "PLAN_REVIEW",
    "READY_TO_IMPLEMENT",
    "IMPLEMENTING",
    "CODE_REVIEW",
    "COMPLETED",
    "ARCHIVED",
}

TIER_PATHS = {
    "S": [
        "REQUIREMENT_CLARIFICATION",
        "READY_TO_IMPLEMENT",
        "IMPLEMENTING",
        "CODE_REVIEW",
        "COMPLETED",
        "ARCHIVED",
    ],
    "M": [
        "REQUIREMENT_CLARIFICATION",
        "REQUIREMENT_CONFIRMED",
        "TECHNICAL_PLAN",
        "READY_TO_IMPLEMENT",
        "IMPLEMENTING",
        "CODE_REVIEW",
        "COMPLETED",
        "ARCHIVED",
    ],
    "L": [
        "REQUIREMENT_CLARIFICATION",
        "REQUIREMENT_CONFIRMED",
        "TECHNICAL_PLAN",
        "PLAN_REVIEW",
        "READY_TO_IMPLEMENT",
        "IMPLEMENTING",
        "CODE_REVIEW",
        "COMPLETED",
        "ARCHIVED",
    ],
    "XL": [
        "REQUIREMENT_CLARIFICATION",
        "REQUIREMENT_CONFIRMED",
        "TECHNICAL_PLAN",
        "PLAN_REVIEW",
        "READY_TO_IMPLEMENT",
        "IMPLEMENTING",
        "CODE_REVIEW",
        "COMPLETED",
        "ARCHIVED",
    ],
}

M_STRICT_PATH = [
    "REQUIREMENT_CLARIFICATION",
    "REQUIREMENT_CONFIRMED",
    "TECHNICAL_PLAN",
    "PLAN_REVIEW",
    "READY_TO_IMPLEMENT",
    "IMPLEMENTING",
    "CODE_REVIEW",
    "COMPLETED",
    "ARCHIVED",
]

CHINESE_PHASES = {
    "初始化": "REQUIREMENT_CLARIFICATION",
    "需求澄清": "REQUIREMENT_CLARIFICATION",
    "需求确认": "REQUIREMENT_CONFIRMED",
    "技术方案": "TECHNICAL_PLAN",
    "计划审核": "PLAN_REVIEW",
    "待实施": "READY_TO_IMPLEMENT",
    "实施中": "IMPLEMENTING",
    "代码审核": "CODE_REVIEW",
    "已完成": "COMPLETED",
    "已归档": "ARCHIVED",
}

SPAWN_ROLES = {
    "REQUIREMENT_CLARIFICATION": "planner",
    "REQUIREMENT_CONFIRMED": "plan-reviewer",
    "TECHNICAL_PLAN": "plan-reviewer",
    "PLAN_REVIEW": "plan-reviewer",
    "IMPLEMENTING": "implementer",
    "CODE_REVIEW": "code-reviewer",
    "COMPLETED": "summarizer",
}

LOCK_FIELDS = {
    "id",
    "owner",
    "role",
    "requirement_guid",
    "phase",
    "command",
    "created_at",
    "expires_at",
}

ASSURANCE_MODES = {"light", "strict"}
ASSURANCE_SOURCES = {"auto", "user", "config"}
CONFIGURED_ASSURANCE_MODES = {"auto", "light", "strict"}
WORKFLOW_TYPES = {"standard", "maintenance_package"}
MAINTENANCE_ITEM_TYPES = {"bug", "cleanup", "refactor", "docs", "test"}
MAINTENANCE_LEVELS = {"low", "medium", "high"}
MAINTENANCE_SOURCES = {"user", "planner", "implementer", "reviewer"}
MAINTENANCE_ITEM_STATUSES = {"open", "batched", "done", "deferred", "split"}
MAINTENANCE_BATCH_STATUSES = {"planned", "implementing", "reviewing", "done"}
DECISION_POINTS = {"DP1", "DP2", "DP3", "DP4", "BATCH_FREEZE", "MAINTENANCE_COMPLETE_OR_CONTINUE"}
DISCOVERY_MARKERS = ("TODO", "FIXME", "BUG", "HACK")
DISCOVERY_TEXT_SUFFIXES = {
    ".c", ".cc", ".cpp", ".cs", ".css", ".go", ".h", ".hpp", ".html", ".java",
    ".js", ".jsx", ".json", ".kt", ".md", ".mjs", ".py", ".rs", ".sh", ".ts",
    ".tsx", ".txt", ".vue", ".xml", ".yaml", ".yml",
}
DISCOVERY_SKIP_DIRS = {
    ".git", ".concord", ".pytest_cache", "__pycache__", "build", "dist",
    "node_modules", "target", "vendor",
}
TIER_ORDER = {"S": 0, "M": 1, "L": 2, "XL": 3}
HARD_RISK_TERMS = {
    "安全",
    "权限",
    "登录",
    "鉴权",
    "支付",
    "账务",
    "审计",
    "迁移",
    "批量删除",
    "不可逆",
    "数据一致性",
    "并发",
    "事务",
    "竞态",
    "幂等",
    "公共 api",
    "api",
    "协议",
    "兼容旧版本",
    "跨项目",
    "外部 link",
    "共享库",
    "ci/cd",
    "部署",
    "构建",
    "线上问题",
    "不能丢数据",
    "高风险",
    "auth",
    "permission",
    "login",
    "payment",
    "migration",
    "concurrency",
    "transaction",
    "deploy",
}


def _now_datetime() -> datetime:
    return datetime.now(timezone.utc).astimezone()


def _now() -> str:
    return _now_datetime().isoformat(timespec="seconds")


def initial_state() -> dict[str, Any]:
    return {
        "version": STATE_VERSION,
        "revision": 0,
        "focus_requirement": None,
        "operation_lock": None,
        "requirements": [],
        "events": [],
    }


def _directory_parts(directory: str) -> tuple[str, str, str]:
    name = Path(directory.replace("\\", "/")).name
    match = re.fullmatch(r"(\d{4})_(.+)_(UNCLASSIFIED|S|M|L|XL)", name)
    if not match:
        raise ValueError(
            "requirement directory name must be <four-digit-seq>_<name>_<tier>"
        )
    return match.group(1), match.group(2), match.group(3)


def _has_cjk(value: str) -> bool:
    return bool(re.search(r"[\u3400-\u4dbf\u4e00-\u9fff]", value))


def _validate_requirement_directory_language(
    name: str, directory: str, language: str | None,
) -> None:
    language = language or "cn"
    if language not in {"cn", "en"}:
        raise ValueError("language must be cn or en")
    if language == "cn":
        _, display_name, _ = _directory_parts(directory)
        if not _has_cjk(name) or not _has_cjk(display_name):
            raise ValueError(
                "cn requirement names and directories must use Chinese display names"
            )


def _seq_from_directory(directory: str) -> str:
    return _directory_parts(directory)[0]


def next_requirement_seq(state_or_path: dict[str, Any] | str | os.PathLike[str]) -> str:
    state = load_state(state_or_path) if not isinstance(state_or_path, dict) else state_or_path
    validate_state(state)
    used = [int(str(item["seq"])) for item in state["requirements"]]
    return f"{(max(used) + 1) if used else 0:04d}"


def _normalize_requirement_directory(directory: str) -> str:
    normalized = str(directory).replace("\\", "/").strip()
    if (
        not normalized
        or normalized.startswith("/")
        or re.match(r"^[A-Za-z]:", normalized)
        or any(part == ".." for part in normalized.split("/"))
        or not normalized.startswith("docs/concord/")
    ):
        raise ValueError("requirement directory must be a relative docs/concord path")
    _directory_parts(normalized)
    return normalized


def new_requirement(
    name: str,
    tier: str,
    directory: str,
    guid: str | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    now = _now()
    normalized_directory = _normalize_requirement_directory(directory)
    directory_tier = _directory_parts(normalized_directory)[2]
    if directory_tier != tier:
        raise ValueError("requirement directory tier must match requirement tier")
    _validate_requirement_directory_language(name, normalized_directory, language)
    return {
        "guid": guid or str(uuid.uuid4()),
        "seq": _seq_from_directory(normalized_directory),
        "name": name,
        "tier": tier,
        "phase": "REQUIREMENT_CLARIFICATION",
        "directory": normalized_directory,
        "workflow_type": "standard",
        "maintenance": None,
        "assurance": None,
        "review_gate": None,
        "pending": None,
        "created_at": now,
        "last_updated": now,
    }


def _parse_timestamp(value: str, field: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an ISO 8601 timestamp") from exc


def validate_state(state: dict[str, Any]) -> None:
    if not isinstance(state, dict):
        raise ValueError("state must be a mapping")
    if state.get("version") != STATE_VERSION:
        raise ValueError(f"unsupported state version {state.get('version')!r}")
    if not isinstance(state.get("revision"), int) or state["revision"] < 0:
        raise ValueError("revision must be a non-negative integer")

    requirements = state.get("requirements")
    if not isinstance(requirements, list):
        raise ValueError("requirements must be a list")
    seen_guids: set[str] = set()
    seen_seqs: set[str] = set()
    for item in requirements:
        if not isinstance(item, dict):
            raise ValueError("requirement entries must be mappings")
        guid = str(item.get("guid", ""))
        seq = str(item.get("seq", ""))
        tier = item.get("tier")
        phase = item.get("phase")
        try:
            parsed_guid = uuid.UUID(guid)
        except ValueError as exc:
            raise ValueError(f"invalid requirement guid {guid!r}") from exc
        if parsed_guid.version != 4 or str(parsed_guid) != guid:
            raise ValueError(f"requirement guid must be a canonical UUID v4: {guid!r}")
        if guid in seen_guids or seq in seen_seqs:
            raise ValueError(f"duplicate requirement guid or seq: {guid} / {seq}")
        seen_guids.add(guid)
        seen_seqs.add(seq)
        if tier == "UNCLASSIFIED":
            if phase != "REQUIREMENT_CLARIFICATION":
                raise ValueError("unclassified requirements must remain in clarification")
        elif tier not in TIER_PATHS:
            raise ValueError(f"invalid tier {tier!r}")
        elif phase not in PHASES or phase not in _effective_tier_path(item):
            raise ValueError(f"phase {phase!r} is not valid for tier {tier!r}")
        item["directory"] = _normalize_requirement_directory(item.get("directory", ""))
        directory_seq, _, directory_tier = _directory_parts(item["directory"])
        if directory_seq != seq:
            raise ValueError("requirement directory seq must match requirement seq")
        if directory_tier != tier:
            raise ValueError("requirement directory tier must match requirement tier")
        item.setdefault("workflow_type", "standard")
        workflow_type = item.get("workflow_type")
        if workflow_type not in WORKFLOW_TYPES:
            raise ValueError("workflow_type must be standard or maintenance_package")
        item.setdefault("maintenance", None)
        _validate_maintenance_state(item)
        item.setdefault("assurance", None)
        assurance = item.get("assurance")
        if assurance is not None:
            if not isinstance(assurance, dict) or set(assurance) != {
                "mode", "source", "reason",
            }:
                raise ValueError("assurance must contain mode, source, and reason")
            if assurance.get("mode") not in ASSURANCE_MODES:
                raise ValueError("assurance mode must be light or strict")
            if assurance.get("source") not in ASSURANCE_SOURCES:
                raise ValueError("assurance source must be auto, user, or config")
            if not isinstance(assurance.get("reason"), str) or not assurance["reason"].strip():
                raise ValueError("assurance reason must be a non-empty string")
        review_gate = item.get("review_gate")
        if review_gate is not None:
            required_gate = {
                "status", "expected_reviewers", "completed_reviewers",
                "diff_fingerprint", "reviewed_at",
            }
            if not isinstance(review_gate, dict) or set(review_gate) != required_gate:
                raise ValueError("review_gate has invalid fields")
            expected_reviewers = review_gate["expected_reviewers"]
            completed_reviewers = review_gate["completed_reviewers"]
            if (
                review_gate["status"] != "pass"
                or not isinstance(expected_reviewers, list)
                or not expected_reviewers
                or any(not isinstance(value, str) or not value for value in expected_reviewers)
                or len(set(expected_reviewers)) != len(expected_reviewers)
                or not isinstance(completed_reviewers, list)
                or sorted(completed_reviewers) != sorted(expected_reviewers)
            ):
                raise ValueError("review_gate requires every expected reviewer to pass")
            if not re.fullmatch(r"[0-9a-f]{64}", str(review_gate["diff_fingerprint"])):
                raise ValueError("review_gate diff_fingerprint must be SHA-256")
            _parse_timestamp(review_gate["reviewed_at"], "review_gate.reviewed_at")
        pending = item.get("pending")
        if pending is not None:
            if not isinstance(pending, dict) or pending.get("type") not in {
                "decision",
                "blocked",
                "rollback",
                "git_commit",
            }:
                raise ValueError("pending must be a decision, blocked, rollback, git_commit, or null")
            if pending["type"] == "decision":
                if pending.get("decision_point") not in DECISION_POINTS:
                    raise ValueError("decision pending requires a known decision_point")
                if not pending.get("question"):
                    raise ValueError("decision pending requires a question")
            if pending["type"] == "blocked" and not pending.get("reason"):
                raise ValueError("blocked pending requires a reason")
            if pending["type"] == "rollback" and not all(
                pending.get(key) for key in ("from", "to", "reason")
            ):
                raise ValueError("rollback pending requires from, to, and reason")
            if pending["type"] == "git_commit":
                required = {
                    "language", "message", "files", "diff_fingerprint",
                    "generated_at", "question",
                }
                if not required.issubset(pending):
                    raise ValueError("git_commit pending is missing required fields")
                if pending["language"] not in {"cn", "en"}:
                    raise ValueError("git_commit language must be cn or en")
                message = pending["message"]
                conventional = re.fullmatch(
                    r"(?:feat|fix|refactor|docs|test|chore|build|ci|perf|style|revert)"
                    r"(?:\([a-z0-9._/-]+\))?: \S(?:.*\S)?",
                    message if isinstance(message, str) else "",
                )
                if (
                    not conventional
                    or len(message) > 50
                    or "\n" in message
                    or "\r" in message
                    or message.endswith((".", "。"))
                ):
                    raise ValueError("git_commit message must be a one-line Conventional Commit <= 50 characters")
                files = pending["files"]
                if not isinstance(files, list) or not files:
                    raise ValueError("git_commit files must be a non-empty list")
                for file in files:
                    allowed_fields = {"path", "status"}
                    if isinstance(file, dict) and file.get("status") == "R":
                        allowed_fields.add("source")
                    if (
                        not isinstance(file, dict)
                        or set(file) != allowed_fields
                        or not isinstance(file["path"], str)
                        or file["status"] not in {"A", "M", "D", "R"}
                        or (file["status"] == "R" and not isinstance(file.get("source"), str))
                    ):
                        raise ValueError("git_commit files require path and A/M/D/R status")
                fingerprint = pending["diff_fingerprint"]
                if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
                    raise ValueError("git_commit diff_fingerprint must be SHA-256")
                _parse_timestamp(pending["generated_at"], "git_commit.generated_at")
                if not isinstance(pending["question"], str) or not pending["question"].strip():
                    raise ValueError("git_commit question is required")

    focus = state.get("focus_requirement")
    if focus is not None and focus not in seen_guids:
        raise ValueError(f"focus requirement {focus!r} does not exist")

    lock = state.get("operation_lock")
    if lock is not None:
        if not isinstance(lock, dict) or not LOCK_FIELDS.issubset(lock):
            raise ValueError("operation_lock is missing required fields")
        if lock["requirement_guid"] not in seen_guids:
            raise ValueError("operation_lock references an unknown requirement")
        _parse_timestamp(lock["created_at"], "operation_lock.created_at")
        _parse_timestamp(lock["expires_at"], "operation_lock.expires_at")

    events = state.get("events")
    if not isinstance(events, list) or any(not isinstance(event, dict) for event in events):
        raise ValueError("events must be a list of mappings")


def _scalar_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _emit_mapping(value: dict[str, Any], indent: int = 0) -> list[str]:
    lines: list[str] = []
    prefix = " " * indent
    for key, item in value.items():
        if isinstance(item, dict) and item:
            lines.append(f"{prefix}{key}:")
            lines.extend(_emit_mapping(item, indent + 2))
        elif isinstance(item, list) and item:
            lines.append(f"{prefix}{key}:")
            lines.extend(_emit_list(item, indent + 2))
        else:
            lines.append(f"{prefix}{key}: {_scalar_text(item)}")
    return lines


def _emit_list(value: list[Any], indent: int) -> list[str]:
    lines: list[str] = []
    prefix = " " * indent
    for item in value:
        if isinstance(item, dict) and item:
            first_key = next(iter(item))
            first_value = item[first_key]
            if not isinstance(first_value, (dict, list)) or not first_value:
                lines.append(f"{prefix}- {first_key}: {_scalar_text(first_value)}")
                lines.extend(_emit_mapping({key: value for key, value in item.items() if key != first_key}, indent + 2))
            else:
                lines.append(f"{prefix}-")
                lines.extend(_emit_mapping(item, indent + 2))
        elif isinstance(item, dict):
            lines.append(f"{prefix}- {{}}")
        elif isinstance(item, list):
            lines.append(f"{prefix}-")
            lines.extend(_emit_list(item, indent + 2))
        else:
            lines.append(f"{prefix}- {_scalar_text(item)}")
    return lines


def _parse_scalar(value: str) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value.strip().strip('"').strip("'")


def _frontmatter_lines(text: str) -> list[tuple[int, str]]:
    if not text.startswith("---\n"):
        raise ValueError("state.md is missing YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("state.md frontmatter is not closed")
    parsed: list[tuple[int, str]] = []
    for raw in text[4:end].splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent % 2:
            raise ValueError("state.md frontmatter indentation must use two spaces")
        parsed.append((indent, raw.strip()))
    return parsed


def _parse_node(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    if index >= len(lines) or lines[index][0] != indent:
        raise ValueError("invalid state.md frontmatter indentation")
    if lines[index][1].startswith("-"):
        result: list[Any] = []
        while index < len(lines) and lines[index][0] == indent and lines[index][1].startswith("-"):
            token = lines[index][1][1:].strip()
            index += 1
            if token and ":" in token and not token.startswith(('"', "'")):
                key, raw_value = token.split(":", 1)
                item: dict[str, Any] = {key: _parse_scalar(raw_value.strip())}
                if index < len(lines) and lines[index][0] == indent + 2:
                    child, index = _parse_node(lines, index, indent + 2)
                    if not isinstance(child, dict):
                        raise ValueError("list mapping continuation must be a mapping")
                    item.update(child)
                result.append(item)
            elif token:
                result.append(_parse_scalar(token))
            elif index < len(lines) and lines[index][0] == indent + 2:
                child, index = _parse_node(lines, index, indent + 2)
                result.append(child)
            else:
                result.append(None)
        return result, index

    result_map: dict[str, Any] = {}
    while index < len(lines) and lines[index][0] == indent and not lines[index][1].startswith("-"):
        token = lines[index][1]
        if ":" not in token:
            raise ValueError(f"invalid state.md frontmatter line {token!r}")
        key, raw_value = token.split(":", 1)
        index += 1
        if raw_value.strip():
            result_map[key] = _parse_scalar(raw_value.strip())
        elif index < len(lines) and lines[index][0] == indent + 2:
            child, index = _parse_node(lines, index, indent + 2)
            result_map[key] = child
        else:
            result_map[key] = None
    return result_map, index


def _parse_frontmatter(text: str) -> dict[str, Any]:
    lines = _frontmatter_lines(text)
    if not lines:
        raise ValueError("state.md frontmatter is empty")
    state, index = _parse_node(lines, 0, 0)
    if index != len(lines) or not isinstance(state, dict):
        raise ValueError("state.md frontmatter has trailing or invalid content")
    return state


def _render_body(state: dict[str, Any]) -> str:
    focused = None
    if state["focus_requirement"]:
        focused = next(
            (item for item in state["requirements"] if item["guid"] == state["focus_requirement"]),
            None,
        )
    lines = ["# Concord State", "", "> Generated by Concord runtime. Edit through runtime commands.", "", "## Current Focus", ""]
    if focused:
        assurance = focused.get("assurance")
        assurance_summary = (
            f"{assurance['mode']} ({assurance['source']}): {assurance['reason']}"
            if assurance else "-"
        )
        lines.extend(
            [
                f"- Requirement: {focused['seq']} {focused['name']} ({focused['tier']})",
                f"- Phase: {focused['phase']}",
                f"- Workflow Type: {focused.get('workflow_type', 'standard')}",
                f"- Assurance: {assurance_summary}",
                f"- GUID: `{focused['guid']}`",
                f"- Next: {_pending_summary(focused.get('pending'))}",
            ]
        )
    else:
        lines.append("No focused requirement.")
    lines.extend(["", "## Operation Lock", ""])
    lock = state.get("operation_lock")
    if lock:
        lines.append(f"- `{lock['role']}` by `{lock['owner']}` until {lock['expires_at']} (`{lock['id']}`)")
    else:
        lines.append("No active operation.")
    lines.extend([
        "",
        "## Requirements",
        "",
        "| Seq | Name | Tier | Phase | Workflow | Assurance | Pending |",
        "|---|---|---|---|---|---|---|",
    ])
    for item in state["requirements"]:
        assurance = item.get("assurance")
        assurance_mode = assurance["mode"] if assurance else "-"
        lines.append(
            f"| {item['seq']} | {item['name']} | {item['tier']} | {item['phase']} | "
            f"{item.get('workflow_type', 'standard')} | {assurance_mode} | {_pending_summary(item.get('pending'))} |"
        )
    if not state["requirements"]:
        lines.append("| - | - | - | - | - | - | - |")
    lines.extend(["", "## Event Log", ""])
    for event in reversed(state["events"]):
        artifacts = ", ".join(event.get("artifacts", []))
        suffix = f" [{artifacts}]" if artifacts else ""
        lines.append(
            f"- {event.get('at', '')} `{event.get('actor', 'main-session')}` "
            f"**{event.get('action', 'event')}**: {event.get('summary', '')}{suffix}"
        )
    if not state["events"]:
        lines.append("No events recorded.")
    return "\n".join(lines) + "\n"


def _pending_summary(pending: dict[str, Any] | None) -> str:
    if not pending:
        return "-"
    if pending.get("type") == "decision":
        return f"{pending.get('decision_point', 'decision')}: {pending.get('question', '')}"
    return str(pending.get("reason") or pending.get("required_action") or pending.get("type"))


def _effective_tier_path(item: dict[str, Any]) -> list[str]:
    tier = item.get("tier")
    assurance = item.get("assurance")
    assurance_mode = assurance.get("mode") if isinstance(assurance, dict) else None
    if tier == "M" and assurance_mode == "strict":
        return M_STRICT_PATH
    return TIER_PATHS[tier]


def _maintenance_open_item_ids(item: dict[str, Any]) -> list[str]:
    maintenance = item.get("maintenance")
    if not isinstance(maintenance, dict):
        return []
    return [
        backlog_item["id"]
        for backlog_item in maintenance.get("backlog", [])
        if backlog_item.get("status") == "open"
    ]


def _active_maintenance_batch(item: dict[str, Any]) -> dict[str, Any] | None:
    maintenance = item.get("maintenance")
    if not isinstance(maintenance, dict):
        return None
    for batch in maintenance.get("batches", []):
        if batch.get("frozen") and batch.get("status") in {"planned", "implementing", "reviewing"}:
            return batch
    return None


def _is_maintenance_package(item: dict[str, Any]) -> bool:
    return item.get("workflow_type") == "maintenance_package"


def _assurance_policy(item: dict[str, Any] | None) -> dict[str, Any] | None:
    if item is None:
        return None
    mode = (item.get("assurance") or {}).get("mode")
    strict = mode == "strict"
    return {
        "mode": mode,
        "report_style": "evidence" if strict else "brief",
        "reviewer_pool": "configured_pool" if strict else "single",
        "plan_review_required": strict and item.get("tier") in {"M", "L", "XL"},
        "dp4_batches": strict and item.get("tier") in {"L", "XL"},
    }


def _serialize_state(state: dict[str, Any]) -> str:
    frontmatter = "\n".join(_emit_mapping(state))
    return f"---\n{frontmatter}\n---\n\n{_render_body(state)}"


def load_state(path: str | os.PathLike[str]) -> dict[str, Any]:
    state = _parse_frontmatter(Path(path).read_text(encoding="utf-8"))
    validate_state(state)
    return state


def _replace_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(_serialize_state(state))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


@contextmanager
def _state_write_lock(path: Path, timeout_seconds: float = 5.0):
    lock_path = path.with_name(f".{path.name}.write-lock")
    token = str(uuid.uuid4())
    deadline = time.monotonic() + timeout_seconds
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+b")
    acquired = False
    try:
        while not acquired:
            try:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except OSError:
                if time.monotonic() >= deadline:
                    raise ValueError(f"state write lock is busy: {lock_path}")
                time.sleep(0.01)
        handle.seek(0)
        handle.truncate()
        handle.write(json.dumps({"pid": os.getpid(), "token": token}).encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())
        yield
    finally:
        try:
            if acquired:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


def write_state(
    path: str | os.PathLike[str],
    state: dict[str, Any],
    expected_revision: int | None = None,
) -> dict[str, Any]:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with _state_write_lock(target):
        return _write_state_locked(target, state, expected_revision)


def _write_state_locked(
    target: Path,
    state: dict[str, Any],
    expected_revision: int | None,
) -> dict[str, Any]:
    current_revision = load_state(target)["revision"] if target.exists() else state.get("revision", 0)
    if expected_revision is not None and current_revision != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {current_revision}")
    next_state = json.loads(json.dumps(state, ensure_ascii=False))
    next_state["revision"] = current_revision + 1
    validate_state(next_state)
    _replace_state(target, next_state)
    _sync_requirement_root_documents(target, next_state)
    return next_state


def _find_requirement(state: dict[str, Any], guid: str) -> dict[str, Any]:
    for item in state["requirements"]:
        if item["guid"] == guid:
            return item
    raise ValueError(f"requirement {guid!r} does not exist")


def _require_operation_access(
    state: dict[str, Any], guid: str | None, operation_id: str | None
) -> None:
    lock = state.get("operation_lock")
    if lock is None:
        if operation_id is not None:
            raise ValueError("operation id was provided but no operation lock is active")
        return
    if operation_id != lock["id"]:
        raise ValueError("the exact active operation id is required for this state write")
    if guid is not None and lock["requirement_guid"] != guid:
        raise ValueError("operation lock belongs to a different requirement")


def _validate_string_list(value: Any, field: str, allow_empty: bool = True) -> None:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f"{field} must be a list of non-empty strings")
    if not allow_empty and not value:
        raise ValueError(f"{field} must not be empty")


def _validate_maintenance_boundary(boundary: Any) -> None:
    if not isinstance(boundary, dict) or set(boundary) != {"include", "exclude", "stop_condition"}:
        raise ValueError("maintenance boundary requires include, exclude, and stop_condition")
    _validate_string_list(boundary["include"], "maintenance.boundary.include", allow_empty=False)
    _validate_string_list(boundary["exclude"], "maintenance.boundary.exclude")
    if not isinstance(boundary["stop_condition"], str) or not boundary["stop_condition"].strip():
        raise ValueError("maintenance.boundary.stop_condition is required")


def _validate_maintenance_item(item: Any) -> None:
    required = {
        "id", "type", "severity", "risk", "source", "summary",
        "affected_files", "requires_test", "suggested_action", "status",
    }
    optional = {"linked_requirement", "discovery_key"}
    if not isinstance(item, dict) or not required.issubset(item) or set(item) - required - optional:
        raise ValueError("maintenance backlog item has invalid fields")
    if not re.fullmatch(r"item-\d{3,}", str(item["id"])):
        raise ValueError("maintenance backlog item id must look like item-001")
    if item["type"] not in MAINTENANCE_ITEM_TYPES:
        raise ValueError("maintenance backlog item type is invalid")
    if item["severity"] not in MAINTENANCE_LEVELS or item["risk"] not in MAINTENANCE_LEVELS:
        raise ValueError("maintenance backlog item severity and risk must be low, medium, or high")
    if item["source"] not in MAINTENANCE_SOURCES:
        raise ValueError("maintenance backlog item source is invalid")
    if not isinstance(item["summary"], str) or not item["summary"].strip():
        raise ValueError("maintenance backlog item summary is required")
    _validate_string_list(item["affected_files"], "maintenance backlog affected_files")
    if not isinstance(item["requires_test"], bool):
        raise ValueError("maintenance backlog requires_test must be boolean")
    if not isinstance(item["suggested_action"], str) or not item["suggested_action"].strip():
        raise ValueError("maintenance backlog suggested_action is required")
    if item["status"] not in MAINTENANCE_ITEM_STATUSES:
        raise ValueError("maintenance backlog item status is invalid")
    linked = item.get("linked_requirement")
    if linked is not None:
        try:
            parsed_guid = uuid.UUID(str(linked))
        except ValueError as exc:
            raise ValueError("maintenance linked_requirement must be a UUID v4 or null") from exc
        if parsed_guid.version != 4 or str(parsed_guid) != linked:
            raise ValueError("maintenance linked_requirement must be a canonical UUID v4 or null")
    discovery_key = item.get("discovery_key")
    if discovery_key is not None and (not isinstance(discovery_key, str) or not discovery_key.strip()):
        raise ValueError("maintenance discovery_key must be a non-empty string or null")


def _validate_maintenance_batch(batch: Any, item_ids: set[str]) -> None:
    required = {"id", "items", "frozen", "status", "reason", "created_at", "completed_at", "summary"}
    if not isinstance(batch, dict) or set(batch) != required:
        raise ValueError("maintenance batch has invalid fields")
    if not re.fullmatch(r"B\d+", str(batch["id"])):
        raise ValueError("maintenance batch id must look like B1")
    _validate_string_list(batch["items"], "maintenance batch items", allow_empty=False)
    if len(set(batch["items"])) != len(batch["items"]):
        raise ValueError("duplicate maintenance batch item")
    unknown = [item_id for item_id in batch["items"] if item_id not in item_ids]
    if unknown:
        raise ValueError(f"maintenance batch references unknown items: {', '.join(unknown)}")
    if not isinstance(batch["frozen"], bool):
        raise ValueError("maintenance batch frozen must be boolean")
    if batch["status"] not in MAINTENANCE_BATCH_STATUSES:
        raise ValueError("maintenance batch status is invalid")
    if not isinstance(batch["reason"], str) or not batch["reason"].strip():
        raise ValueError("maintenance batch reason is required")
    _parse_timestamp(batch["created_at"], "maintenance.batch.created_at")
    if batch["completed_at"] is not None:
        _parse_timestamp(batch["completed_at"], "maintenance.batch.completed_at")
    if batch["summary"] is not None and not isinstance(batch["summary"], str):
        raise ValueError("maintenance batch summary must be a string or null")


def _validate_maintenance_state(requirement: dict[str, Any]) -> None:
    workflow_type = requirement.get("workflow_type")
    maintenance = requirement.get("maintenance")
    if workflow_type == "standard":
        if maintenance is not None:
            raise ValueError("standard requirements must not contain maintenance data")
        return
    if not isinstance(maintenance, dict) or set(maintenance) != {"boundary", "backlog", "batches"}:
        raise ValueError("maintenance_package requirements require boundary, backlog, and batches")
    _validate_maintenance_boundary(maintenance["boundary"])
    backlog = maintenance["backlog"]
    batches = maintenance["batches"]
    if not isinstance(backlog, list) or not isinstance(batches, list):
        raise ValueError("maintenance backlog and batches must be lists")
    item_ids: set[str] = set()
    for backlog_item in backlog:
        _validate_maintenance_item(backlog_item)
        if backlog_item["id"] in item_ids:
            raise ValueError(f"duplicate maintenance backlog item id: {backlog_item['id']}")
        item_ids.add(backlog_item["id"])
    batch_ids: set[str] = set()
    active_batches = 0
    referenced_statuses: dict[str, str] = {}
    for batch in batches:
        _validate_maintenance_batch(batch, item_ids)
        if batch["id"] in batch_ids:
            raise ValueError(f"duplicate maintenance batch id: {batch['id']}")
        batch_ids.add(batch["id"])
        if batch["frozen"] and batch["status"] in {"planned", "implementing", "reviewing"}:
            active_batches += 1
            for item_id in batch["items"]:
                referenced_statuses[item_id] = "batched"
        if batch["status"] == "done":
            for item_id in batch["items"]:
                referenced_statuses[item_id] = "done"
    if active_batches > 1:
        raise ValueError("only one active frozen maintenance batch is allowed")
    for backlog_item in backlog:
        expected_status = referenced_statuses.get(backlog_item["id"])
        if expected_status == "batched" and backlog_item["status"] != "batched":
            raise ValueError("active frozen batch items must remain batched")
        if expected_status == "done" and backlog_item["status"] != "done":
            raise ValueError("completed maintenance batch items must be done")
        if backlog_item["status"] == "batched" and expected_status != "batched":
            raise ValueError("batched maintenance items must belong to an active frozen batch")


def _require_maintenance(item: dict[str, Any]) -> dict[str, Any]:
    if not _is_maintenance_package(item) or not isinstance(item.get("maintenance"), dict):
        raise ValueError("requirement is not a maintenance_package")
    return item["maintenance"]


def _next_maintenance_item_id(backlog: list[dict[str, Any]]) -> str:
    numbers = []
    for item in backlog:
        match = re.fullmatch(r"item-(\d+)", str(item.get("id", "")))
        if match:
            numbers.append(int(match.group(1)))
    return f"item-{(max(numbers) if numbers else 0) + 1:03d}"


def _next_maintenance_batch_id(batches: list[dict[str, Any]]) -> str:
    numbers = []
    for batch in batches:
        match = re.fullmatch(r"B(\d+)", str(batch.get("id", "")))
        if match:
            numbers.append(int(match.group(1)))
    return f"B{(max(numbers) if numbers else 0) + 1}"


def _path_matches_any(path: str, patterns: list[str]) -> bool:
    if not patterns:
        return False
    normalized = path.replace("\\", "/")
    for pattern in patterns:
        clean = pattern.replace("\\", "/").strip()
        if not clean:
            continue
        if normalized == clean or normalized.startswith(clean.rstrip("/") + "/"):
            return True
        if fnmatchcase(normalized, clean):
            return True
    return False


def _discovery_paths(project_root: Path, include: list[str], exclude: list[str], max_files: int) -> list[Path]:
    candidates: list[Path] = []
    for path in sorted(project_root.rglob("*")):
        if len(candidates) >= max_files:
            break
        if not path.is_file():
            continue
        if any(part in DISCOVERY_SKIP_DIRS for part in path.relative_to(project_root).parts):
            continue
        if path.suffix.lower() not in DISCOVERY_TEXT_SUFFIXES:
            continue
        rel = path.relative_to(project_root).as_posix()
        if include and not _path_matches_any(rel, include):
            continue
        if exclude and _path_matches_any(rel, exclude):
            continue
        candidates.append(path)
    return candidates


def _discovered_item_from_line(item_id: str, relpath: str, line_number: int, line: str) -> dict[str, Any]:
    marker = next((value for value in DISCOVERY_MARKERS if value in line.upper()), "TODO")
    marker_text = line.strip()
    item_type = "bug" if marker in {"FIXME", "BUG"} else "cleanup"
    severity = "medium" if item_type == "bug" else "low"
    discovery_key = f"{marker}:{relpath}:{' '.join(marker_text.lower().split())}"
    return {
        "id": item_id,
        "type": item_type,
        "severity": severity,
        "risk": "low",
        "source": "planner",
        "summary": f"{marker} in {relpath}:{line_number}: {marker_text}",
        "affected_files": [relpath],
        "requires_test": item_type == "bug",
        "suggested_action": marker_text,
        "status": "open",
        "discovery_key": discovery_key,
    }


def propose_maintenance_batch(
    state_or_path: dict[str, Any] | str | os.PathLike[str],
    guid: str,
    max_items: int = 3,
) -> dict[str, Any]:
    if max_items < 1:
        raise ValueError("max_items must be positive")
    state = load_state(state_or_path) if not isinstance(state_or_path, dict) else state_or_path
    validate_state(state)
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    if _active_maintenance_batch(requirement):
        raise ValueError("another frozen batch is already active")
    open_items = [item for item in maintenance["backlog"] if item["status"] == "open"]
    eligible = [item for item in open_items if item["risk"] != "high"]
    selected = sorted(
        eligible,
        key=lambda item: (
            item["affected_files"][0].rsplit("/", 1)[0] if item["affected_files"] else "",
            {"high": 0, "medium": 1, "low": 2}[item["severity"]],
            item["id"],
        ),
    )[:max_items]
    excluded = [item["id"] for item in open_items if item not in selected]
    batch_id = _next_maintenance_batch_id(maintenance["batches"])
    return {
        "batch_id": batch_id,
        "items": [item["id"] for item in selected],
        "excluded_items": excluded,
        "reason": (
            f"{batch_id} groups {len(selected)} open low/medium-risk maintenance item(s)."
            if selected else
            "No low/medium-risk open maintenance items; discuss high-risk items or summarize."
        ),
    }


def init_maintenance(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    boundary: dict[str, Any],
    operation_id: str | None = None,
) -> dict[str, Any]:
    _validate_maintenance_boundary(boundary)
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    if _is_maintenance_package(item) and item.get("maintenance"):
        raise ValueError("maintenance work package is already initialized")
    item["workflow_type"] = "maintenance_package"
    item["maintenance"] = {"boundary": boundary, "backlog": [], "batches": []}
    item["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": item["phase"],
            "action": "maintenance-initialized",
            "summary": f"Initialized maintenance work package: {boundary['stop_condition']}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def add_maintenance_item(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    item: dict[str, Any],
    operation_id: str | None = None,
) -> dict[str, Any]:
    next_item = {**item, "status": item.get("status", "open")}
    _validate_maintenance_item(next_item)
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    if any(existing["id"] == next_item["id"] for existing in maintenance["backlog"]):
        raise ValueError(f"duplicate maintenance backlog item id: {next_item['id']}")
    maintenance["backlog"].append(next_item)
    requirement["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": requirement["phase"],
            "action": "maintenance-item-added",
            "summary": f"{next_item['id']}: {next_item['summary']}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def discover_maintenance_items(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    project_root: str | os.PathLike[str],
    max_files: int = 200,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if max_files < 1:
        raise ValueError("max_files must be positive")
    root = Path(project_root).resolve()
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    boundary = maintenance["boundary"]
    existing_keys = {
        item.get("discovery_key") or f"manual:{','.join(item['affected_files'])}:{item['summary']}"
        for item in maintenance["backlog"]
    }
    added = 0
    for candidate in _discovery_paths(root, boundary["include"], boundary["exclude"], max_files):
        rel = candidate.relative_to(root).as_posix()
        try:
            lines = candidate.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for line_number, line in enumerate(lines, start=1):
            if not any(marker in line.upper() for marker in DISCOVERY_MARKERS):
                continue
            item_id = _next_maintenance_item_id(maintenance["backlog"])
            discovered = _discovered_item_from_line(item_id, rel, line_number, line)
            key = discovered["discovery_key"]
            if key in existing_keys:
                continue
            maintenance["backlog"].append(discovered)
            existing_keys.add(key)
            added += 1
    requirement["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": requirement["phase"],
            "action": "maintenance-discovered",
            "summary": f"Discovered {added} maintenance backlog item(s)",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def update_maintenance_item(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    item_id: str,
    status: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if status not in MAINTENANCE_ITEM_STATUSES:
        raise ValueError("maintenance backlog item status is invalid")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    backlog_item = next((entry for entry in maintenance["backlog"] if entry["id"] == item_id), None)
    if backlog_item is None:
        raise ValueError(f"maintenance backlog item {item_id!r} does not exist")
    backlog_item["status"] = status
    requirement["last_updated"] = _now()
    return write_state(path, state, expected_revision)


def split_maintenance_item(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    item_id: str,
    name: str,
    tier: str,
    directory: str,
    operation_id: str | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    if tier not in TIER_PATHS:
        raise ValueError(f"invalid tier {tier!r}")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    backlog_item = next((entry for entry in maintenance["backlog"] if entry["id"] == item_id), None)
    if backlog_item is None:
        raise ValueError(f"maintenance backlog item {item_id!r} does not exist")
    if backlog_item["status"] in {"batched", "done"}:
        raise ValueError("active or completed maintenance items cannot be split")
    split_requirement = new_requirement(name, tier, directory, language=language)
    backlog_item["status"] = "split"
    backlog_item["linked_requirement"] = split_requirement["guid"]
    state["requirements"].append(split_requirement)
    state["focus_requirement"] = split_requirement["guid"]
    requirement["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": requirement["phase"],
            "action": "maintenance-item-split",
            "summary": f"{item_id} -> {split_requirement['seq']} {split_requirement['name']}",
            "artifacts": [split_requirement["directory"]],
            "details": {"linked_requirement": split_requirement["guid"]},
        }
    )
    return write_state(path, state, expected_revision)


def freeze_maintenance_batch(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    batch_id: str,
    items: list[str],
    reason: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    if any(batch["id"] == batch_id for batch in maintenance["batches"]):
        raise ValueError(f"frozen batch {batch_id} already exists")
    if _active_maintenance_batch(requirement):
        raise ValueError("another frozen batch is already active")
    backlog_by_id = {entry["id"]: entry for entry in maintenance["backlog"]}
    if not items:
        raise ValueError("maintenance batch items must not be empty")
    for item_id in items:
        if item_id not in backlog_by_id:
            raise ValueError(f"maintenance backlog item {item_id!r} does not exist")
        if backlog_by_id[item_id]["status"] != "open":
            raise ValueError(f"maintenance backlog item {item_id!r} is not open")
    batch = {
        "id": batch_id,
        "items": items,
        "frozen": True,
        "status": "planned",
        "reason": reason,
        "created_at": _now(),
        "completed_at": None,
        "summary": None,
    }
    _validate_maintenance_batch(batch, set(backlog_by_id))
    for item_id in items:
        backlog_by_id[item_id]["status"] = "batched"
    maintenance["batches"].append(batch)
    requirement["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": requirement["phase"],
            "action": "maintenance-batch-frozen",
            "summary": f"{batch_id}: {', '.join(items)}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def complete_maintenance_batch(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    batch_id: str,
    summary: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if not summary.strip():
        raise ValueError("maintenance batch completion summary is required")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    requirement = _find_requirement(state, guid)
    maintenance = _require_maintenance(requirement)
    batch = next((entry for entry in maintenance["batches"] if entry["id"] == batch_id), None)
    if batch is None:
        raise ValueError(f"maintenance batch {batch_id!r} does not exist")
    if not batch["frozen"] or batch["status"] == "done":
        raise ValueError("maintenance batch is not active")
    backlog_by_id = {entry["id"]: entry for entry in maintenance["backlog"]}
    for item_id in batch["items"]:
        backlog_by_id[item_id]["status"] = "done"
    batch["status"] = "done"
    batch["completed_at"] = _now()
    batch["summary"] = summary
    if requirement["phase"] == "CODE_REVIEW":
        requirement["phase"] = "READY_TO_IMPLEMENT"
        requirement["review_gate"] = None
    requirement["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": requirement["phase"],
            "action": "maintenance-batch-completed",
            "summary": f"{batch_id}: {summary}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def list_maintenance_backlog(state_or_path: dict[str, Any] | str | os.PathLike[str], guid: str) -> list[dict[str, Any]]:
    state = load_state(state_or_path) if not isinstance(state_or_path, dict) else state_or_path
    validate_state(state)
    item = _find_requirement(state, guid)
    maintenance = _require_maintenance(item)
    return maintenance["backlog"]


def _project_root_for_state(path: str | os.PathLike[str]) -> Path:
    state_path = Path(path)
    if state_path.parent.name == ".concord":
        return state_path.parent.parent
    return state_path.parent


def _safe_markdown_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", name).strip().strip(".")
    return f"{cleaned or '需求'}.md"


def _format_optional(value: Any) -> str:
    if value is None or value == "":
        return "无"
    return str(value)


def _requirement_root_path(project_root: Path, item: dict[str, Any]) -> Path:
    requirement_dir = (project_root / item["directory"]).resolve()
    try:
        requirement_dir.relative_to(project_root)
    except ValueError as exc:
        raise ValueError("requirement document path must stay inside the project root") from exc
    return requirement_dir / _safe_markdown_filename(str(item["name"]))


def _requirement_document_rows(project_root: Path, item: dict[str, Any], root_path: Path) -> list[str]:
    requirement_dir = root_path.parent
    if not requirement_dir.exists():
        return ["| 无 | 当前还没有阶段文档 |"]
    rows: list[str] = []
    for path in sorted(requirement_dir.rglob("*.md")):
        if path.resolve() == root_path.resolve():
            continue
        rel = path.relative_to(requirement_dir).as_posix()
        rows.append(f"| `{rel}` | 阶段文档 |")
    return rows or ["| 无 | 当前还没有阶段文档 |"]


def _requirement_event_rows(state: dict[str, Any], item: dict[str, Any]) -> list[str]:
    rows: list[str] = []
    for event in state.get("events", []):
        if event.get("requirement_guid") != item["guid"]:
            continue
        rows.append(
            "| {at} | {phase} | {actor} | {action} | {summary} |".format(
                at=_format_optional(event.get("at")),
                phase=_format_optional(event.get("phase")),
                actor=_format_optional(event.get("actor")),
                action=_format_optional(event.get("action")),
                summary=_format_optional(event.get("summary")),
            )
        )
    return rows or ["| 无 | 无流转记录 | 无 | 无 | 无 |"]


def _requirement_decision_rows(item: dict[str, Any]) -> list[str]:
    pending = item.get("pending")
    if not pending:
        return ["| 无 | 当前没有待确认事项 |"]
    if pending.get("type") == "decision":
        return [
            f"| {pending.get('decision_point', 'decision')} | {pending.get('question', '')} |"
        ]
    return [f"| {pending.get('type', 'pending')} | {pending.get('reason') or pending.get('required_action') or ''} |"]


def _requirement_git_rows(state: dict[str, Any], item: dict[str, Any]) -> list[str]:
    rows: list[str] = []
    for event in state.get("events", []):
        if event.get("requirement_guid") != item["guid"]:
            continue
        if event.get("action") != "git-commit-recorded":
            continue
        details = event.get("details") or {}
        rows.append(
            f"| {_format_optional(event.get('at'))} | `{_format_optional(details.get('commit_hash'))}` | {_format_optional(event.get('summary'))} |"
        )
    return rows or ["| 无 | 无 | 当前没有 Git 提交记录 |"]


def _render_requirement_root_document(
    project_root: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    root_path: Path,
) -> str:
    document_rows = "\n".join(_requirement_document_rows(project_root, item, root_path))
    event_rows = "\n".join(_requirement_event_rows(state, item))
    decision_rows = "\n".join(_requirement_decision_rows(item))
    git_rows = "\n".join(_requirement_git_rows(state, item))
    pending = item.get("pending")
    next_step = (
        pending.get("question")
        if isinstance(pending, dict) and pending.get("question")
        else "根据当前阶段继续推进。"
    )
    return (
        "<!-- concord-root-document: generated -->\n"
        f"# {item['name']}\n\n"
        "## 目录\n\n"
        "- [1. 当前状态](#1-当前状态)\n"
        "- [2. 需求摘要](#2-需求摘要)\n"
        "- [3. 文档索引](#3-文档索引)\n"
        "- [4. 流转日志](#4-流转日志)\n"
        "- [5. 决策记录](#5-决策记录)\n"
        "- [6. Git 记录](#6-git-记录)\n"
        "- [7. 备注](#7-备注)\n\n"
        "## 1. 当前状态\n\n"
        f"- GUID：`{item['guid']}`\n"
        f"- 序号：`{item['seq']}`\n"
        f"- 级别：`{item['tier']}`\n"
        f"- 阶段：`{item['phase']}`\n"
        f"- 工作流类型：`{item.get('workflow_type', 'standard')}`\n"
        f"- 下一步：{next_step}\n\n"
        "## 2. 需求摘要\n\n"
        f"{item['name']}\n\n"
        "## 3. 文档索引\n\n"
        "| 文档 | 说明 |\n"
        "|---|---|\n"
        f"{document_rows}\n\n"
        "## 4. 流转日志\n\n"
        "| 时间 | 阶段 | 角色 | 动作 | 说明 |\n"
        "|---|---|---|---|---|\n"
        f"{event_rows}\n\n"
        "## 5. 决策记录\n\n"
        "| 决策点 | 内容 |\n"
        "|---|---|\n"
        f"{decision_rows}\n\n"
        "## 6. Git 记录\n\n"
        "| 时间 | Commit | 说明 |\n"
        "|---|---|---|\n"
        f"{git_rows}\n\n"
        "## 7. 备注\n\n"
        "本文件是需求目录首页，供人阅读；机器状态仍以 `.concord/state.md` 的 frontmatter 为准。\n"
    )


def _sync_requirement_root_documents(
    state_path: str | os.PathLike[str],
    state: dict[str, Any],
) -> None:
    project_root = _project_root_for_state(state_path).resolve()
    for item in state.get("requirements", []):
        root_path = _requirement_root_path(project_root, item)
        root_path.parent.mkdir(parents=True, exist_ok=True)
        if root_path.exists():
            current = root_path.read_text(encoding="utf-8")
            if not current.startswith("<!-- concord-root-document: generated -->"):
                continue
        root_path.write_text(
            _render_requirement_root_document(project_root, state, item, root_path),
            encoding="utf-8",
            newline="\n",
        )


def _summary_slug(title: str) -> str:
    return title.strip().lower().replace(" ", "-")


def _toc_for_headings(headings: list[str]) -> str:
    lines = ["## 目录", ""]
    lines.extend(f"- [{heading}](#{_summary_slug(heading)})" for heading in headings)
    return "\n".join(lines) + "\n\n"


def _append_commit_to_summary(
    state_path: str | os.PathLike[str],
    item: dict[str, Any],
    commit_hash: str,
    message: str,
) -> None:
    project_root = _project_root_for_state(state_path).resolve()
    summary_path = (project_root / item["directory"] / "04总结" / "00需求总结.md").resolve()
    try:
        summary_path.relative_to(project_root)
    except ValueError as exc:
        raise ValueError("summary path must stay inside the project root") from exc
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    row = f"| {_now()} | `{commit_hash}` | {message} |\n"
    if not summary_path.exists():
        content = (
            "# 需求总结\n\n"
            f"{_toc_for_headings(['Git 记录'])}"
            "## Git 记录\n\n"
            "| 时间 | Commit | 说明 |\n"
            "|---|---|---|\n"
            f"{row}"
        )
        summary_path.write_text(content, encoding="utf-8", newline="\n")
        return
    content = summary_path.read_text(encoding="utf-8")
    if "## 目录" not in content:
        content = content.replace("\n\n", "\n\n" + _toc_for_headings(["Git 记录"]), 1)
    if "## Git 记录" not in content:
        content = content.rstrip() + "\n\n## Git 记录\n\n| 时间 | Commit | 说明 |\n|---|---|---|\n"
    if "| 时间 | Commit | 说明 |" not in content:
        content = content.rstrip() + "\n\n| 时间 | Commit | 说明 |\n|---|---|---|\n"
    content = content.rstrip() + "\n" + row
    summary_path.write_text(content, encoding="utf-8", newline="\n")


def add_requirement(
    path: str | os.PathLike[str],
    name: str,
    tier: str,
    directory: str,
    expected_revision: int,
    guid: str | None = None,
    operation_id: str | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, None, operation_id)
    item = new_requirement(name, tier, directory, guid, language)
    state["requirements"].append(item)
    state["focus_requirement"] = item["guid"]
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": item["guid"],
            "actor": "main-session",
            "phase": item["phase"],
            "action": "requirement-added",
            "summary": f"Registered and focused requirement {item['seq']} {item['name']}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def set_focus(
    path: str | os.PathLike[str], guid: str, expected_revision: int,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _find_requirement(state, guid)
    _require_operation_access(state, guid, operation_id)
    state["focus_requirement"] = guid
    return write_state(path, state, expected_revision)


def set_requirement_tier(
    path: str | os.PathLike[str],
    guid: str,
    tier: str,
    directory: str,
    expected_revision: int,
    operation_id: str | None = None,
    language: str | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    if tier not in TIER_PATHS:
        raise ValueError(f"invalid tier {tier!r}")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    if item["phase"] != "REQUIREMENT_CLARIFICATION":
        raise ValueError("requirement tier can only be set during clarification")
    previous = item["tier"]
    next_name = name if name is not None else item["name"]
    normalized_directory = _normalize_requirement_directory(directory)
    directory_seq, _, directory_tier = _directory_parts(normalized_directory)
    if directory_seq != item["seq"]:
        raise ValueError("requirement directory seq must match requirement seq")
    if directory_tier != tier:
        raise ValueError("requirement directory tier must match requirement tier")
    _validate_requirement_directory_language(next_name, normalized_directory, language)
    item["name"] = next_name
    item["tier"] = tier
    item["directory"] = normalized_directory
    item["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": item["phase"],
            "action": "requirement-classified",
            "summary": f"{previous} -> {tier}",
            "artifacts": [item["directory"]],
        }
    )
    return write_state(path, state, expected_revision)


def append_event(
    path: str | os.PathLike[str],
    guid: str | None,
    expected_revision: int,
    actor: str,
    action: str,
    summary: str,
    artifacts: list[str] | None = None,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if guid is not None:
        _find_requirement(state, guid)
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": actor,
            "phase": _find_requirement(state, guid)["phase"] if guid else None,
            "action": action,
            "summary": summary,
            "artifacts": artifacts or [],
        }
    )
    return write_state(path, state, expected_revision)


def set_pending(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    pending: dict[str, Any],
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    item["pending"] = pending
    item["last_updated"] = _now()
    return write_state(path, state, expected_revision)


def clear_pending(
    path: str | os.PathLike[str], guid: str, expected_revision: int,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    item = _find_requirement(state, guid)
    item["pending"] = None
    item["last_updated"] = _now()
    return write_state(path, state, expected_revision)


def _validate_assurance_payload(assurance: dict[str, Any]) -> None:
    validate_state(
        {
            **initial_state(),
            "requirements": [
                {
                    **new_requirement("校验", "S", "docs/concord/0001_校验_S"),
                    "assurance": assurance,
                }
            ],
        }
    )


def set_assurance(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    mode: str,
    source: str,
    reason: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    assurance = {"mode": mode, "source": source, "reason": reason}
    _validate_assurance_payload(assurance)
    item["assurance"] = assurance
    item["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": item["phase"],
            "action": "assurance-set",
            "summary": f"{mode} via {source}: {reason}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def _context_terms(context: dict[str, Any]) -> str:
    values: list[str] = []
    for key in ("requirement_text",):
        value = context.get(key)
        if value is not None:
            values.append(str(value))
    for key in ("affected_paths", "keywords"):
        value = context.get(key, [])
        if isinstance(value, list):
            values.extend(str(item) for item in value)
        elif value is not None:
            values.append(str(value))
    return "\n".join(values).lower()


def _context_list(context: dict[str, Any], key: str) -> list[str]:
    value = context.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ValueError(f"{key} must be a list of non-empty strings")
    return value


def _light_max_tier_hit(item: dict[str, Any], context: dict[str, Any]) -> str | None:
    light_max_tier = context.get("light_max_tier")
    if light_max_tier is None or light_max_tier == "":
        return None
    if light_max_tier not in {"S", "M", "L"}:
        raise ValueError("light_max_tier must be S, M, or L")
    if TIER_ORDER[item["tier"]] > TIER_ORDER[light_max_tier]:
        return f"light_max_tier {light_max_tier}"
    return None


def _strict_path_hits(context: dict[str, Any]) -> list[str]:
    patterns = _context_list(context, "strict_paths")
    paths = _context_list(context, "affected_paths")
    hits: list[str] = []
    for path in paths:
        normalized = path.replace("\\", "/")
        for pattern in patterns:
            if fnmatchcase(normalized, pattern.replace("\\", "/")):
                hits.append(f"strict_paths {pattern}")
    return hits


def _risk_hits(item: dict[str, Any], context: dict[str, Any]) -> list[str]:
    hits: list[str] = []
    if item["tier"] in {"L", "XL"}:
        hits.append(f"tier {item['tier']}")
    light_max_hit = _light_max_tier_hit(item, context)
    if light_max_hit:
        hits.append(light_max_hit)
    hits.extend(_strict_path_hits(context))
    terms = _context_terms(context)
    strict_keywords = _context_list(context, "strict_keywords")
    risk_terms = set(HARD_RISK_TERMS) | set(strict_keywords)
    for term in sorted(risk_terms, key=len, reverse=True):
        if term.lower() in terms:
            hits.append(term)
    return hits


def _normalize_requested_mode(value: Any, field: str, allowed: set[str]) -> str | None:
    if value is None or value == "":
        return None
    if value not in allowed:
        raise ValueError(f"{field} must be one of {', '.join(sorted(allowed))}")
    return str(value)


def decide_assurance(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    context: dict[str, Any] | None = None,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if context is None:
        context = {}
    if not isinstance(context, dict):
        raise ValueError("assurance context must be a JSON object")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    configured = _normalize_requested_mode(
        context.get("configured_mode", "auto"), "configured_mode", CONFIGURED_ASSURANCE_MODES
    ) or "auto"
    requested = _normalize_requested_mode(
        context.get("requested_mode"), "requested_mode", CONFIGURED_ASSURANCE_MODES
    )
    hits = _risk_hits(item, context)

    if requested == "strict":
        mode = "strict"
        source = "user"
        reason = "用户明确要求高保障"
    elif hits:
        mode = "strict"
        source = "auto"
        hit_summary = "、".join(dict.fromkeys(hits))
        prefix = "用户请求轻量，但命中硬风险" if requested == "light" else "命中高保障风险"
        reason = f"{prefix}: {hit_summary}"
    elif requested == "light":
        mode = "light"
        source = "user"
        reason = "用户明确要求轻量且未命中硬风险"
    elif configured == "strict":
        mode = "strict"
        source = "config"
        reason = "团队配置默认高保障"
    elif configured == "light":
        mode = "light"
        source = "config"
        reason = "团队配置默认轻量且未命中硬风险"
    else:
        mode = "light"
        source = "auto"
        reason = "未命中高保障风险"

    item["assurance"] = {"mode": mode, "source": source, "reason": reason}
    item["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": item["phase"],
            "action": "assurance-decided",
            "summary": f"{mode}: {reason}",
            "artifacts": [],
            "details": {"context": context, "risk_hits": hits},
        }
    )
    return write_state(path, state, expected_revision)


def record_review_gate(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    result: dict[str, Any],
    expected_reviewers: list[str],
    diff_fingerprint: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    item = _find_requirement(state, guid)
    if item["phase"] != "CODE_REVIEW":
        raise ValueError("review gate can only be recorded during code review")
    expected = sorted(expected_reviewers)
    completed = sorted(result.get("completed_reviewers", []))
    if result.get("kind") != "pass":
        raise ValueError("only a passed aggregate review can open the review gate")
    if not expected or len(set(expected)) != len(expected) or completed != expected:
        raise ValueError("every expected reviewer must complete before review passes")
    if any(
        finding.get("severity") in {"blocker", "major"}
        for finding in result.get("findings", [])
    ):
        raise ValueError("blocking review findings cannot open the review gate")
    if not re.fullmatch(r"[0-9a-f]{64}", diff_fingerprint):
        raise ValueError("review diff_fingerprint must be SHA-256")
    item["review_gate"] = {
        "status": "pass",
        "expected_reviewers": expected,
        "completed_reviewers": completed,
        "diff_fingerprint": diff_fingerprint,
        "reviewed_at": _now(),
    }
    item["last_updated"] = _now()
    return write_state(path, state, expected_revision)


def propose_git_commit(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    proposal: dict[str, Any],
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    item = _find_requirement(state, guid)
    if item["phase"] != "CODE_REVIEW":
        raise ValueError("git commit can only be proposed after code review")
    if item.get("pending") is not None:
        raise ValueError("requirement already has a pending action")
    gate = item.get("review_gate")
    if not isinstance(gate, dict) or gate.get("status") != "pass":
        raise ValueError("git commit proposal requires passed code review")
    if proposal.get("diff_fingerprint") != gate.get("diff_fingerprint"):
        raise ValueError("git commit proposal does not match the reviewed diff")
    item["pending"] = {**proposal, "type": "git_commit"}
    item["last_updated"] = _now()
    return write_state(path, state, expected_revision)


def record_git_commit(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    commit_hash: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit_hash):
        raise ValueError("commit hash must be a full SHA-1 or SHA-256")
    target = Path(path)
    with _state_write_lock(target):
        state = load_state(target)
        _require_operation_access(state, guid, operation_id)
        if state["revision"] != expected_revision:
            raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
        item = _find_requirement(state, guid)
        pending = item.get("pending")
        if not isinstance(pending, dict) or pending.get("type") != "git_commit":
            raise ValueError("no git_commit proposal is pending")
        if item["phase"] != "CODE_REVIEW":
            raise ValueError("git commit can only be recorded during code review")
        message = pending["message"]
        state["events"].append(
            {
                "at": _now(),
                "requirement_guid": guid,
                "actor": "main-session",
                "phase": item["phase"],
                "action": "git-commit-recorded",
                "summary": message,
                "artifacts": [file["path"] for file in pending["files"]],
                "details": {
                    "commit_hash": commit_hash,
                    "language": pending["language"],
                    "files": pending["files"],
                },
            }
        )
        item["pending"] = None
        item["phase"] = "COMPLETED"
        item["last_updated"] = _now()
        written = _write_state_locked(target, state, expected_revision)
        _append_commit_to_summary(target, item, commit_hash, message)
        return written


def skip_git_commit(
    path: str | os.PathLike[str],
    guid: str,
    expected_revision: int,
    reason: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("git commit skip reason is required")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    item = _find_requirement(state, guid)
    pending = item.get("pending")
    if not isinstance(pending, dict) or pending.get("type") != "git_commit":
        raise ValueError("no git_commit proposal is pending")
    if item["phase"] != "CODE_REVIEW":
        raise ValueError("git commit can only be skipped during code review")
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": item["phase"],
            "action": "git-commit-skipped",
            "summary": reason,
            "artifacts": [],
            "details": {"message": pending["message"], "files": pending["files"]},
        }
    )
    item["pending"] = None
    item["phase"] = "COMPLETED"
    item["last_updated"] = _now()
    return write_state(path, state, expected_revision)


def _lock_is_expired(lock: dict[str, Any]) -> bool:
    expires = _parse_timestamp(lock["expires_at"], "operation_lock.expires_at")
    now = _now_datetime()
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=now.tzinfo)
    return expires <= now


def _assurance_for_guid(state: dict[str, Any], guid: str | None) -> dict[str, Any] | None:
    if guid is None:
        return None


def _assurance_policy_for_guid(state: dict[str, Any], guid: str | None) -> dict[str, Any] | None:
    if guid is None:
        return None
    try:
        return _assurance_policy(_find_requirement(state, guid))
    except ValueError:
        return None
    try:
        return _find_requirement(state, guid).get("assurance")
    except ValueError:
        return None


def acquire_lock(
    path: str | os.PathLike[str],
    expected_revision: int,
    owner: str,
    role: str,
    guid: str,
    command: str,
    ttl_seconds: int = 900,
) -> dict[str, Any]:
    if ttl_seconds <= 0:
        raise ValueError("lock ttl_seconds must be positive")
    state = load_state(path)
    item = _find_requirement(state, guid)
    existing = state.get("operation_lock")
    if existing:
        if _lock_is_expired(existing):
            raise ValueError(f"operation lock {existing['id']} expired; explicit recovery is required")
        raise ValueError(f"operation lock {existing['id']} is already active")
    created = _now_datetime()
    state["operation_lock"] = {
        "id": str(uuid.uuid4()),
        "owner": owner,
        "role": role,
        "requirement_guid": guid,
        "phase": item["phase"],
        "command": command,
        "created_at": created.isoformat(timespec="seconds"),
        "expires_at": (created + timedelta(seconds=ttl_seconds)).isoformat(timespec="seconds"),
    }
    return write_state(path, state, expected_revision)


def release_lock(
    path: str | os.PathLike[str],
    expected_revision: int,
    operation_id: str,
) -> dict[str, Any]:
    state = load_state(path)
    lock = state.get("operation_lock")
    if lock is None:
        raise ValueError("no operation lock is active")
    if lock["id"] != operation_id:
        raise ValueError(f"operation lock id mismatch: expected {lock['id']}, found {operation_id}")
    state["operation_lock"] = None
    return write_state(path, state, expected_revision)


def recover_lock(
    path: str | os.PathLike[str],
    expected_revision: int,
    operation_id: str,
    reason: str,
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("lock recovery reason is required")
    state = load_state(path)
    lock = state.get("operation_lock")
    if lock is None:
        raise ValueError("no operation lock is active")
    if lock["id"] != operation_id:
        raise ValueError(f"operation lock id mismatch: expected {lock['id']}, found {operation_id}")
    if not _lock_is_expired(lock):
        raise ValueError("active operation lock cannot be recovered before expiry")
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": lock["requirement_guid"],
            "actor": "main-session",
            "phase": lock["phase"],
            "action": "operation-lock-recovered",
            "summary": reason,
            "artifacts": [],
            "details": {"operation_lock": lock},
        }
    )
    state["operation_lock"] = None
    return write_state(path, state, expected_revision)


def next_action(state_or_path: dict[str, Any] | str | os.PathLike[str]) -> dict[str, Any]:
    state = load_state(state_or_path) if not isinstance(state_or_path, dict) else state_or_path
    validate_state(state)
    if state.get("operation_lock"):
        lock = state["operation_lock"]
        return {
            "kind": "blocked",
            "reason": "stale_operation_lock" if _lock_is_expired(lock) else "operation_in_progress",
            "operation_lock": lock,
            "recoverable": _lock_is_expired(lock),
            "assurance": _assurance_for_guid(state, lock.get("requirement_guid")),
            "assurance_policy": _assurance_policy_for_guid(state, lock.get("requirement_guid")),
        }
    if not state["focus_requirement"]:
        return {
            "kind": "wait_user",
            "question": "Describe a requirement to start Concord.",
            "assurance": None,
            "assurance_policy": None,
        }
    item = _find_requirement(state, state["focus_requirement"])
    assurance = item.get("assurance")
    assurance_policy = _assurance_policy(item)
    if item.get("pending"):
        pending = item["pending"]
        if pending["type"] == "blocked":
            return {
                "kind": "blocked", **pending, "requirement_guid": item["guid"],
                "assurance": assurance, "assurance_policy": assurance_policy,
            }
        return {
            "kind": "wait_user", **pending, "requirement_guid": item["guid"],
            "assurance": assurance, "assurance_policy": assurance_policy,
        }
    if item["phase"] == "ARCHIVED":
        return {
            "kind": "complete", "requirement_guid": item["guid"],
            "assurance": assurance, "assurance_policy": assurance_policy,
        }
    if _is_maintenance_package(item):
        maintenance = item["maintenance"]
        active_batch = _active_maintenance_batch(item)
        open_items = _maintenance_open_item_ids(item)
        if item["phase"] == "READY_TO_IMPLEMENT":
            if active_batch:
                return {
                    "kind": "spawn",
                    "role": "implementer",
                    "phase": item["phase"],
                    "requirement_guid": item["guid"],
                    "directory": item["directory"],
                    "workflow_type": "maintenance_package",
                    "batch": active_batch,
                    "assurance": assurance,
                    "assurance_policy": assurance_policy,
                }
            if open_items:
                proposed_batch = propose_maintenance_batch(state, item["guid"])
                return {
                    "kind": "wait_user",
                    "decision_point": "BATCH_FREEZE",
                    "question": "Confirm the next maintenance batch before implementation.",
                    "requirement_guid": item["guid"],
                    "workflow_type": "maintenance_package",
                    "open_items": open_items,
                    "proposed_batch": proposed_batch,
                    "assurance": assurance,
                    "assurance_policy": assurance_policy,
                }
            if maintenance["backlog"]:
                return {
                    "kind": "wait_user",
                    "decision_point": "MAINTENANCE_COMPLETE_OR_CONTINUE",
                    "question": "All current maintenance backlog items are handled. Continue discovery, add items, or summarize?",
                    "requirement_guid": item["guid"],
                    "workflow_type": "maintenance_package",
                    "assurance": assurance,
                    "assurance_policy": assurance_policy,
                }
    if item["phase"] == "READY_TO_IMPLEMENT":
        return {
            "kind": "wait_user",
            "decision_point": "DP3",
            "question": "Confirm that the implementer may modify product code.",
            "requirement_guid": item["guid"],
            "assurance": assurance,
            "assurance_policy": assurance_policy,
        }
    role = SPAWN_ROLES[item["phase"]]
    return {
        "kind": "spawn",
        "role": role,
        "phase": item["phase"],
        "requirement_guid": item["guid"],
        "directory": item["directory"],
        "assurance": assurance,
        "assurance_policy": assurance_policy,
    }


def transition(
    path: str | os.PathLike[str],
    guid: str,
    target_phase: str,
    expected_revision: int,
    operation_id: str | None = None,
) -> dict[str, Any]:
    state = load_state(path)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    _require_operation_access(state, guid, operation_id)
    if item["tier"] == "UNCLASSIFIED":
        raise ValueError("requirement tier must be classified before transition")
    phases = _effective_tier_path(item)
    current_index = phases.index(item["phase"])
    if target_phase not in phases or phases.index(target_phase) != current_index + 1:
        raise ValueError(f"illegal transition from {item['phase']} to {target_phase} for tier {item['tier']}")
    if item["phase"] == "CODE_REVIEW" and target_phase == "COMPLETED":
        raise ValueError("code review completion requires Git commit confirmation or skip")
    previous = item["phase"]
    item["phase"] = target_phase
    if target_phase == "CODE_REVIEW":
        item["review_gate"] = None
    item["pending"] = None
    item["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": target_phase,
            "action": "transition",
            "summary": f"{previous} -> {target_phase}",
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def rollback(
    path: str | os.PathLike[str],
    guid: str,
    target_phase: str,
    expected_revision: int,
    reason: str,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("rollback reason is required")
    state = load_state(path)
    _require_operation_access(state, guid, operation_id)
    item = _find_requirement(state, guid)
    phases = _effective_tier_path(item)
    if target_phase not in phases or phases.index(target_phase) >= phases.index(item["phase"]):
        raise ValueError(f"rollback target {target_phase} is not earlier than {item['phase']}")
    previous = item["phase"]
    item["phase"] = target_phase
    item["review_gate"] = None
    item["pending"] = {"type": "rollback", "from": previous, "to": target_phase, "reason": reason}
    item["last_updated"] = _now()
    state["events"].append(
        {
            "at": _now(),
            "requirement_guid": guid,
            "actor": "main-session",
            "phase": target_phase,
            "action": "rollback",
            "summary": reason,
            "artifacts": [],
        }
    )
    return write_state(path, state, expected_revision)


def _parse_legacy_state_md(path: Path) -> dict[str, Any]:
    focus: str | None = None
    focus_phase: str | None = None
    requirements: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("focus_requirement:"):
            focus = str(_parse_scalar(stripped.split(":", 1)[1].strip()))
            continue
        if stripped.startswith("focus_phase:"):
            focus_phase = str(_parse_scalar(stripped.split(":", 1)[1].strip()))
            continue
        if stripped.startswith("- "):
            current = {}
            requirements.append(current)
            stripped = stripped[2:].strip()
        if current is not None and raw_line.startswith(" ") and ":" in stripped:
            key, value = stripped.split(":", 1)
            current[key.strip()] = _parse_scalar(value.strip())
    if not requirements:
        raise ValueError("legacy state.md contains no documented requirements")
    state = initial_state()
    for item in requirements:
        item["phase"] = CHINESE_PHASES.get(item.get("phase"), item.get("phase"))
        item.setdefault("pending", None)
        item.setdefault("created_at", _now())
        item["last_updated"] = item.get("last_updated") or item.get("started_at") or _now()
        state["requirements"].append(item)
    state["focus_requirement"] = focus or None
    validate_state(state)
    if focus_phase and state["focus_requirement"]:
        expected_phase = CHINESE_PHASES.get(focus_phase, focus_phase)
        if _find_requirement(state, state["focus_requirement"])["phase"] != expected_phase:
            raise ValueError("focus_phase does not match the focused requirement")
    return state


def _backup_name(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return path.with_name(f"{path.name}.migrated-{stamp}")


def _migration_transaction_path(target: Path) -> Path:
    return target.with_name(f".{target.name}.migration-pending.json")


def _atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_name(
        f".{path.name}.tmp-{os.getpid()}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    )
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _state_from_json(source: Path) -> dict[str, Any]:
    raw = json.loads(source.read_text(encoding="utf-8"))
    if raw.get("version") != 1:
        raise ValueError(f"unsupported JSON state version {raw.get('version')!r}")
    migrated = initial_state()
    migrated["revision"] = raw.get("revision", 0)
    migrated["focus_requirement"] = raw.get("focus_requirement")
    migrated["requirements"] = raw.get("requirements", [])
    for item in migrated["requirements"]:
        item.setdefault("pending", None)
    migrated["events"] = []
    for event in raw.get("events", raw.get("log", [])):
        known_keys = {"at", "guid", "requirement_guid", "actor", "phase", "action", "type", "summary", "artifacts", "details"}
        migrated_event = {
            "at": event.get("at", _now()),
            "requirement_guid": event.get("requirement_guid", event.get("guid")),
            "actor": event.get("actor", "main-session"),
            "phase": event.get("phase"),
            "action": event.get("action") or event.get("type", "event"),
            "summary": event.get("summary") or event.get("reason") or "Migrated from state.json",
            "artifacts": event.get("artifacts", []),
        }
        details = dict(event.get("details") or {})
        details.update({key: value for key, value in event.items() if key not in known_keys})
        if details:
            migrated_event["details"] = details
        migrated["events"].append(migrated_event)
    validate_state(migrated)
    return migrated


def _validate_transaction_name(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value or Path(value).name != value:
        raise ValueError(f"invalid state migration {field}")
    return value


def _recover_state_migration_locked(target: Path) -> None:
    transaction_path = _migration_transaction_path(target)
    if not transaction_path.exists():
        return
    transaction = json.loads(transaction_path.read_text(encoding="utf-8"))
    if not isinstance(transaction, dict) or transaction.get("version") != 1:
        raise ValueError(f"invalid state migration transaction in {transaction_path}")
    if set(transaction) != {"version", "kind", "source", "backup"}:
        raise ValueError(f"invalid state migration transaction in {transaction_path}")
    kind = transaction["kind"]
    source = target.parent / _validate_transaction_name(transaction["source"], "source")
    backup = target.parent / _validate_transaction_name(transaction["backup"], "backup")

    if kind == "json":
        if not target.exists():
            migration_source = source if source.exists() else backup
            if not migration_source.exists():
                raise ValueError("JSON migration lost both source and backup")
            migrated = _state_from_json(migration_source)
            _write_state_locked(target, migrated, migrated["revision"])
        else:
            load_state(target)
        if source.exists():
            if backup.exists():
                raise ValueError("conflicting JSON migration source and backup")
            os.replace(source, backup)
        if not backup.exists():
            raise ValueError("JSON migration backup is missing")
    elif kind == "legacy-md":
        if target.exists() and target.read_text(encoding="utf-8").startswith("---\n"):
            load_state(target)
        else:
            if target.exists() and backup.exists():
                raise ValueError("conflicting legacy Markdown migration sources")
            if target.exists():
                os.replace(target, backup)
            if not backup.exists():
                raise ValueError("legacy Markdown migration backup is missing")
            migrated = _parse_legacy_state_md(backup)
            _write_state_locked(target, migrated, 0)
    else:
        raise ValueError(f"unsupported state migration kind {kind!r}")
    transaction_path.unlink()


def _recover_orphaned_state_backup_locked(target: Path) -> dict[str, Any] | None:
    if target.exists() or target.with_name("state.json").exists():
        return None
    json_backups = list(target.parent.glob("state.json.migrated-*"))
    markdown_backups = list(target.parent.glob("state.md.migrated-*"))
    candidates = json_backups + markdown_backups
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError("multiple orphaned state migration backups")
    source = candidates[0]
    if source.name.startswith("state.json"):
        migrated = _state_from_json(source)
        return _write_state_locked(target, migrated, migrated["revision"])
    migrated = _parse_legacy_state_md(source)
    return _write_state_locked(target, migrated, 0)


def migrate_state_json(
    state_json_path: str | os.PathLike[str],
    state_md_path: str | os.PathLike[str],
) -> dict[str, Any]:
    source = Path(state_json_path)
    target = Path(state_md_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with _state_write_lock(target):
        _recover_state_migration_locked(target)
        if target.exists():
            raise ValueError(f"{target} already exists; refusing to overwrite")
        migrated = _state_from_json(source)
        backup = _backup_name(source)
        transaction_path = _migration_transaction_path(target)
        _atomic_write_json(
            transaction_path,
            {"version": 1, "kind": "json", "source": source.name, "backup": backup.name},
        )
        try:
            written = _write_state_locked(target, migrated, migrated["revision"])
            os.replace(source, backup)
            transaction_path.unlink()
            return written
        except Exception:
            target.unlink(missing_ok=True)
            if backup.exists() and not source.exists():
                os.replace(backup, source)
            transaction_path.unlink(missing_ok=True)
            raise


def migrate_legacy_state_md(path: str | os.PathLike[str]) -> dict[str, Any]:
    target = Path(path)
    with _state_write_lock(target):
        _recover_state_migration_locked(target)
        state = _parse_legacy_state_md(target)
        backup = _backup_name(target)
        transaction_path = _migration_transaction_path(target)
        _atomic_write_json(
            transaction_path,
            {"version": 1, "kind": "legacy-md", "source": target.name, "backup": backup.name},
        )
        try:
            os.replace(target, backup)
            written = _write_state_locked(target, state, 0)
            transaction_path.unlink()
            return written
        except Exception:
            target.unlink(missing_ok=True)
            if backup.exists():
                os.replace(backup, target)
            transaction_path.unlink(missing_ok=True)
            raise


def initialize_state(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Load, initialize, or migrate the single active project state."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with _state_write_lock(target):
        _recover_state_migration_locked(target)
        json_source = target.with_name("state.json")
        if target.exists() and json_source.exists():
            raise ValueError("multiple active state sources: state.md and state.json")
        if target.exists():
            text = target.read_text(encoding="utf-8")
            if text.startswith("---\n"):
                return load_state(target)
            state = _parse_legacy_state_md(target)
            backup = _backup_name(target)
            transaction_path = _migration_transaction_path(target)
            _atomic_write_json(
                transaction_path,
                {"version": 1, "kind": "legacy-md", "source": target.name, "backup": backup.name},
            )
            os.replace(target, backup)
            written = _write_state_locked(target, state, 0)
            transaction_path.unlink()
            return written
        if json_source.exists():
            migrated = _state_from_json(json_source)
            backup = _backup_name(json_source)
            transaction_path = _migration_transaction_path(target)
            _atomic_write_json(
                transaction_path,
                {"version": 1, "kind": "json", "source": json_source.name, "backup": backup.name},
            )
            written = _write_state_locked(target, migrated, migrated["revision"])
            os.replace(json_source, backup)
            transaction_path.unlink()
            return written
        recovered = _recover_orphaned_state_backup_locked(target)
        if recovered is not None:
            return recovered
        return _write_state_locked(target, initial_state(), 0)
