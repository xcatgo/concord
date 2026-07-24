"""Deterministic JSON state runtime for Concord workflows."""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STATE_VERSION = 1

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


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def initial_state() -> dict[str, Any]:
    return {
        "version": STATE_VERSION,
        "revision": 0,
        "focus_requirement": None,
        "requirements": [],
        "log": [],
    }


def _seq_from_directory(directory: str) -> str:
    match = re.search(r"(?:^|/)(\d{4})[_-]", directory.replace("\\", "/"))
    return match.group(1) if match else "0001"


def new_requirement(name: str, tier: str, directory: str, guid: str | None = None) -> dict[str, Any]:
    now = _now()
    return {
        "guid": guid or str(uuid.uuid4()),
        "seq": _seq_from_directory(directory),
        "name": name,
        "tier": tier,
        "phase": "REQUIREMENT_CLARIFICATION",
        "directory": directory.replace("\\", "/"),
        "pending": None,
        "created_at": now,
        "last_updated": now,
    }


def validate_state(state: dict[str, Any]) -> None:
    if not isinstance(state, dict):
        raise ValueError("state must be a JSON object")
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
            raise ValueError("requirement entries must be objects")
        guid = str(item.get("guid", ""))
        seq = str(item.get("seq", ""))
        tier = item.get("tier")
        phase = item.get("phase")
        if not guid:
            raise ValueError("requirement guid is required")
        try:
            uuid.UUID(guid)
        except ValueError as exc:
            raise ValueError(f"invalid requirement guid {guid!r}") from exc
        if guid in seen_guids:
            raise ValueError(f"duplicate requirement guid {guid}")
        if seq in seen_seqs:
            raise ValueError(f"duplicate requirement seq {seq}")
        seen_guids.add(guid)
        seen_seqs.add(seq)
        if tier not in TIER_PATHS:
            raise ValueError(f"invalid tier {tier!r}")
        if phase not in PHASES:
            raise ValueError(f"invalid phase {phase!r}")
        if phase not in TIER_PATHS[tier]:
            raise ValueError(f"phase {phase!r} is not valid for tier {tier!r}")
        if not item.get("directory"):
            raise ValueError("requirement directory is required")
    focus = state.get("focus_requirement")
    if focus is not None and focus not in seen_guids:
        raise ValueError(f"focus requirement {focus!r} does not exist")


def load_state(path: str | os.PathLike[str]) -> dict[str, Any]:
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_state(state)
    return state


def _replace_json(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def write_state(
    path: str | os.PathLike[str],
    state: dict[str, Any],
    expected_revision: int | None = None,
) -> dict[str, Any]:
    target = Path(path)
    current_revision = load_state(target)["revision"] if target.exists() else state.get("revision", 0)
    if expected_revision is not None and current_revision != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {current_revision}")
    next_state = json.loads(json.dumps(state))
    next_state["revision"] = current_revision + 1
    validate_state(next_state)
    _replace_json(target, next_state)
    return next_state


def _find_requirement(state: dict[str, Any], guid: str) -> dict[str, Any]:
    for item in state["requirements"]:
        if item["guid"] == guid:
            return item
    raise ValueError(f"requirement {guid!r} does not exist")


def _event(kind: str, guid: str, **details: Any) -> dict[str, Any]:
    return {"at": _now(), "type": kind, "guid": guid, **details}


def transition(
    path: str | os.PathLike[str],
    guid: str,
    target_phase: str,
    expected_revision: int,
) -> dict[str, Any]:
    state = load_state(path)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    phases = TIER_PATHS[item["tier"]]
    current_index = phases.index(item["phase"])
    if target_phase not in phases or phases.index(target_phase) != current_index + 1:
        raise ValueError(f"illegal transition from {item['phase']} to {target_phase} for tier {item['tier']}")
    item["phase"] = target_phase
    item["pending"] = None
    item["last_updated"] = _now()
    state["log"].append(_event("transition", guid, to=target_phase))
    return write_state(path, state, expected_revision=expected_revision)


def rollback(
    path: str | os.PathLike[str],
    guid: str,
    target_phase: str,
    expected_revision: int,
    reason: str,
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("rollback reason is required")
    state = load_state(path)
    if state["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, found {state['revision']}")
    item = _find_requirement(state, guid)
    phases = TIER_PATHS[item["tier"]]
    if target_phase not in phases:
        raise ValueError(f"invalid rollback target {target_phase!r}")
    if phases.index(target_phase) >= phases.index(item["phase"]):
        raise ValueError(f"rollback target {target_phase} is not earlier than {item['phase']}")
    previous = item["phase"]
    item["phase"] = target_phase
    item["pending"] = {
        "type": "rollback",
        "from": previous,
        "to": target_phase,
        "reason": reason,
    }
    item["last_updated"] = _now()
    state["log"].append(_event("rollback", guid, from_phase=previous, to=target_phase, reason=reason))
    return write_state(path, state, expected_revision=expected_revision)


def _parse_legacy_scalar(value: str) -> str:
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    return value


def _parse_legacy_state_md(path: Path) -> dict[str, Any]:
    focus: str | None = None
    focus_phase: str | None = None
    requirements: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.strip().startswith("#"):
            continue
        stripped = raw_line.strip()
        if stripped.startswith("focus_requirement:"):
            focus = _parse_legacy_scalar(stripped.split(":", 1)[1])
            continue
        if stripped.startswith("focus_phase:"):
            focus_phase = _parse_legacy_scalar(stripped.split(":", 1)[1])
            continue
        if stripped.startswith("- "):
            current = {}
            requirements.append(current)
            stripped = stripped[2:].strip()
            if ":" not in stripped:
                continue
        if current is not None and raw_line.startswith(" ") and ":" in stripped:
            key, value = stripped.split(":", 1)
            current[key.strip()] = _parse_legacy_scalar(value)
    if not requirements:
        raise ValueError("legacy state.md contains no documented requirements")
    state = initial_state()
    for item in requirements:
        phase = item.get("phase")
        if phase in CHINESE_PHASES:
            item["phase"] = CHINESE_PHASES[phase]
        item.setdefault("pending", None)
        item.setdefault("created_at", _now())
        item["last_updated"] = item.get("last_updated") or item.get("started_at") or _now()
        state["requirements"].append(item)
    state["focus_requirement"] = focus or None
    validate_state(state)
    if focus_phase:
        expected_phase = CHINESE_PHASES.get(focus_phase, focus_phase)
        focused = _find_requirement(state, state["focus_requirement"]) if state["focus_requirement"] else None
        if focused and focused["phase"] != expected_phase:
            raise ValueError(
                f"focus_phase mismatch: top-level {expected_phase}, focused requirement {focused['phase']}"
            )
    return state


def migrate_state_md(
    legacy_path: str | os.PathLike[str],
    state_json_path: str | os.PathLike[str],
) -> dict[str, Any]:
    legacy = Path(legacy_path)
    target = Path(state_json_path)
    if target.exists():
        raise ValueError(f"{target} already exists; refusing to overwrite")
    state = _parse_legacy_state_md(legacy)
    migrated = write_state(target, state, expected_revision=0)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = legacy.with_name(f"{legacy.name}.migrated-{stamp}")
    os.replace(legacy, backup)
    return migrated
