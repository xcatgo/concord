"""Shared and machine-local Concord project configuration."""

from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping


LOCAL_KEYS = frozenset({"workspace_root", "links"})
LOCAL_SCHEMA_KEYS = LOCAL_KEYS | {"version"}
SHARED_SCHEMA_KEYS = frozenset({"version", "language", "assurance"})


def _read_json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _validate_links(links: Any, source: Path) -> None:
    if not isinstance(links, dict):
        raise ValueError(f"links in {source} must be a JSON object")
    for key, link in links.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"link keys in {source} must be non-empty strings")
        if not isinstance(link, dict):
            raise ValueError(f"link {key!r} in {source} must be a JSON object")
        if not isinstance(link.get("path"), str) or not link["path"]:
            raise ValueError(f"link {key!r} in {source} requires a non-empty path")


def _validate_local_config(config: Mapping[str, Any], source: Path) -> None:
    unknown = set(config) - LOCAL_SCHEMA_KEYS
    if unknown:
        fields = ", ".join(sorted(unknown))
        raise ValueError(f"unsupported local config fields in {source}: {fields}")
    if config.get("version") != 1:
        raise ValueError(f"unsupported local config version in {source}")
    workspace_root = config.get("workspace_root")
    if workspace_root is not None and (
        not isinstance(workspace_root, str) or not workspace_root
    ):
        raise ValueError(f"workspace_root in {source} must be a non-empty string")
    if "links" in config:
        _validate_links(config["links"], source)


def _validate_shared_config(config: Mapping[str, Any], source: Path) -> None:
    unknown = set(config) - SHARED_SCHEMA_KEYS
    if unknown:
        fields = ", ".join(sorted(unknown))
        raise ValueError(f"unsupported shared config fields in {source}: {fields}")
    if config.get("version") != 1:
        raise ValueError(f"unsupported shared config version in {source}")
    if config.get("language") not in {"cn", "en"}:
        raise ValueError(f"language in {source} must be cn or en")
    assurance = config.get("assurance")
    if assurance is not None:
        if not isinstance(assurance, dict):
            raise ValueError(f"assurance in {source} must be an object")
        unknown = set(assurance) - {
            "mode", "strict_paths", "strict_keywords", "light_max_tier",
        }
        if unknown:
            fields = ", ".join(sorted(unknown))
            raise ValueError(f"unsupported assurance fields in {source}: {fields}")
        if assurance.get("mode") not in {"auto", "light", "strict"}:
            raise ValueError(f"assurance.mode in {source} must be auto, light, or strict")
        strict_paths = assurance.get("strict_paths", [])
        if (
            not isinstance(strict_paths, list)
            or any(not isinstance(value, str) or not value for value in strict_paths)
        ):
            raise ValueError(f"assurance.strict_paths in {source} must be a list of non-empty strings")
        strict_keywords = assurance.get("strict_keywords", [])
        if (
            not isinstance(strict_keywords, list)
            or any(not isinstance(value, str) or not value for value in strict_keywords)
        ):
            raise ValueError(f"assurance.strict_keywords in {source} must be a list of non-empty strings")
        light_max_tier = assurance.get("light_max_tier")
        if light_max_tier is not None and light_max_tier not in {"S", "M", "L"}:
            raise ValueError(f"assurance.light_max_tier in {source} must be S, M, or L")


def _atomic_write_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}-{timestamp}")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


@contextmanager
def _config_lock(concord_dir: Path, timeout_seconds: float = 5.0):
    concord_dir.mkdir(parents=True, exist_ok=True)
    lock_path = concord_dir / ".config.write-lock"
    token = str(uuid.uuid4())
    deadline = time.monotonic() + timeout_seconds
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
                    raise ValueError(f"config write lock is busy: {lock_path}")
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


def _replace_or_remove_json(path: Path, value: Mapping[str, Any] | None) -> None:
    if value is None:
        path.unlink(missing_ok=True)
    else:
        _atomic_write_json(path, value)


def _transaction_path(concord_dir: Path) -> Path:
    return concord_dir / ".config.transaction-pending.json"


def _recover_config_transaction(concord_dir: Path) -> None:
    transaction_path = _transaction_path(concord_dir)
    if not transaction_path.exists():
        return
    transaction = _read_json_object(transaction_path)
    if transaction.get("version") != 1 or set(transaction) != {"version", "shared", "local"}:
        raise ValueError(f"invalid config transaction in {transaction_path}")
    shared = transaction["shared"]
    local = transaction["local"]
    if not isinstance(shared, dict) or (local is not None and not isinstance(local, dict)):
        raise ValueError(f"invalid config transaction payload in {transaction_path}")
    _validate_shared_config(shared, concord_dir / "config.json")
    if local is not None:
        _validate_local_config(local, concord_dir / "config.local.json")
    _replace_or_remove_json(concord_dir / "config.local.json", local)
    _atomic_write_json(concord_dir / "config.json", shared)
    transaction_path.unlink()


def _links_transaction_path(concord_dir: Path) -> Path:
    return concord_dir / ".links.migration-pending.json"


def _recover_links_migration(concord_dir: Path, local_path: Path) -> None:
    transaction_path = _links_transaction_path(concord_dir)
    legacy_path = concord_dir / "links.local.json"
    if transaction_path.exists():
        transaction = _read_json_object(transaction_path)
        if transaction.get("version") != 1 or set(transaction) != {
            "version", "backup", "local"
        }:
            raise ValueError(f"invalid links migration transaction in {transaction_path}")
        local = transaction["local"]
        backup_name = transaction["backup"]
        if (
            not isinstance(local, dict)
            or not isinstance(backup_name, str)
            or not backup_name
            or Path(backup_name).name != backup_name
        ):
            raise ValueError(f"invalid links migration payload in {transaction_path}")
        backup_path = concord_dir / backup_name
        _validate_local_config(local, local_path)
        if not local_path.exists():
            _atomic_write_json(local_path, local)
        if legacy_path.exists() and not backup_path.exists():
            os.replace(legacy_path, backup_path)
        elif legacy_path.exists() and backup_path.exists():
            raise ValueError("conflicting legacy links migration sources")
        transaction_path.unlink()
        return

    if local_path.exists() or legacy_path.exists():
        return
    backups = list(concord_dir.glob("links.local.json.migrated-*"))
    if len(backups) == 1:
        legacy = _read_json_object(backups[0])
        if legacy.get("version") != 1 or set(legacy) != {"version", "links"}:
            raise ValueError(f"invalid orphaned links backup in {backups[0]}")
        _validate_links(legacy["links"], backups[0])
        _atomic_write_json(local_path, {"version": 1, "links": legacy["links"]})
    elif len(backups) > 1:
        raise ValueError("multiple orphaned links migration backups")


def _migrate_legacy_links(concord_dir: Path, local_path: Path) -> None:
    legacy_path = concord_dir / "links.local.json"
    if local_path.exists() or not legacy_path.exists():
        return

    legacy = _read_json_object(legacy_path)
    if legacy.get("version") != 1:
        raise ValueError(f"unsupported version in {legacy_path}")
    if set(legacy) - {"version", "links"}:
        raise ValueError(f"unsupported fields in {legacy_path}")
    if "links" not in legacy:
        raise ValueError(f"links are required in {legacy_path}")
    _validate_links(legacy["links"], legacy_path)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    backup_path = legacy_path.with_name(
        f"{legacy_path.name}.migrated-{timestamp}"
    )
    local = {"version": 1, "links": legacy["links"]}
    transaction_path = _links_transaction_path(concord_dir)
    _atomic_write_json(
        transaction_path,
        {"version": 1, "backup": backup_path.name, "local": local},
    )
    try:
        os.replace(legacy_path, backup_path)
        _atomic_write_json(local_path, local)
        transaction_path.unlink()
    except Exception:
        if local_path.exists():
            local_path.unlink()
        if backup_path.exists() and not legacy_path.exists():
            os.replace(backup_path, legacy_path)
        transaction_path.unlink(missing_ok=True)
        raise


def load_project_config(project_root: str | os.PathLike[str]) -> dict[str, Any]:
    """Load shared config with machine-local values taking precedence."""

    concord_dir = Path(project_root) / ".concord"
    shared_path = concord_dir / "config.json"
    local_path = concord_dir / "config.local.json"

    with _config_lock(concord_dir):
        _recover_config_transaction(concord_dir)
        _recover_links_migration(concord_dir, local_path)
        _migrate_legacy_links(concord_dir, local_path)
        shared = _read_json_object(shared_path) if shared_path.exists() else {}
        local = _read_json_object(local_path) if local_path.exists() else {}
        if shared_path.exists():
            _validate_shared_config(shared, shared_path)
        if local_path.exists():
            _validate_local_config(local, local_path)
        return {**shared, **local}


def write_project_config(
    project_root: str | os.PathLike[str],
    config: Mapping[str, Any],
) -> dict[str, Any]:
    """Split and atomically write shared and machine-local configuration."""

    if not isinstance(config, Mapping):
        raise ValueError("project config must be a mapping")

    shared = {key: value for key, value in config.items() if key not in LOCAL_KEYS}
    local_values = {key: value for key, value in config.items() if key in LOCAL_KEYS}
    local = {"version": 1, **local_values} if local_values else None
    concord_dir = Path(project_root) / ".concord"
    _validate_shared_config(shared, concord_dir / "config.json")
    if local is not None:
        _validate_local_config(local, concord_dir / "config.local.json")

    shared_path = concord_dir / "config.json"
    local_path = concord_dir / "config.local.json"
    with _config_lock(concord_dir):
        _recover_config_transaction(concord_dir)
        previous_shared = _read_json_object(shared_path) if shared_path.exists() else None
        previous_local = _read_json_object(local_path) if local_path.exists() else None
        transaction_path = _transaction_path(concord_dir)
        _atomic_write_json(
            transaction_path,
            {"version": 1, "shared": shared, "local": local},
        )
        shared_applied = False
        try:
            _replace_or_remove_json(local_path, local)
            _atomic_write_json(shared_path, shared)
            shared_applied = True
            transaction_path.unlink()
        except Exception:
            restored = False
            try:
                _replace_or_remove_json(local_path, previous_local)
                if shared_applied:
                    _replace_or_remove_json(shared_path, previous_shared)
                restored = True
            finally:
                if restored:
                    transaction_path.unlink(missing_ok=True)
            raise
    return {**shared, **(local or {})}
