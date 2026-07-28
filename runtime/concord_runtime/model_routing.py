#!/usr/bin/env python3
"""Model routing helpers for Concord roles."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11 fallback.
    tomllib = None


RUNTIME_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = RUNTIME_ROOT / "references" / "codex-model-routing.json"
USER_CONFIG = Path.home() / ".codex" / "concord" / "models.json"
LEGACY_USER_CONFIG = Path.home() / ".codex" / "concord" / "models.toml"

KNOWN_ROLES = {
    "planner",
    "plan-reviewer",
    "implementer",
    "code-reviewer",
    "summarizer",
    "default",
}

ALLOWED_ROLE_FIELDS = {"model", "reasoning_effort"}
REVIEW_POOL_ROLES = {"plan-reviewer", "code-reviewer"}

ROLE_PROMPTS = {
    "planner": "You are Concord planner. Clarify requirements, define scope, capture intent locks, and do not modify product code.",
    "plan-reviewer": "You are Concord plan-reviewer. Review plans for gaps, risks, constraints, and acceptance criteria before implementation.",
    "implementer": "You are Concord implementer. Implement only the accepted plan, follow TDD, and preserve the intent lock.",
    "code-reviewer": "You are Concord code-reviewer. Review changes read-only, return findings, and do not modify files.",
    "summarizer": "You are Concord summarizer. Produce concise incremental summaries of completed work and decisions.",
}

ROLE_DESCRIPTIONS = {
    "planner": "负责澄清需求、限定范围并形成需求记录。",
    "plan-reviewer": "负责审查技术方案、风险、硬约束和验收标准。",
    "implementer": "负责按已确认计划实施变更并完成验证。",
    "code-reviewer": "负责只读审查代码变更并报告有证据的发现。",
    "summarizer": "负责整理已完成工作、验证证据和遗留风险。",
}

DEFAULT_ROLE_DESCRIPTION = "负责执行分配的 Concord 角色任务。"


class ModelProfile:
    def __init__(
        self,
        role: str,
        model: str,
        reasoning_effort: str | None = None,
    ) -> None:
        self.role = role
        self.model = model
        self.reasoning_effort = reasoning_effort

    def to_spawn_options(self) -> dict[str, str]:
        options = {"model": self.model}
        if self.reasoning_effort:
            options["reasoning_effort"] = self.reasoning_effort
        return options


def _default_config_candidates(repo_root: str | os.PathLike[str] | None) -> list[Path]:
    if repo_root is not None:
        return [Path(repo_root) / "references" / "codex-model-routing.json"]
    return [
        DEFAULT_CONFIG,
        RUNTIME_ROOT.parent / "references" / "codex-model-routing.json",
    ]


def _default_config_for_repo(repo_root: str | os.PathLike[str] | None) -> Path:
    candidates = _default_config_candidates(repo_root)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON: {exc}") from exc


def _load_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    if tomllib is None:
        return _load_simple_toml(path)
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _load_simple_toml(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = {}
    current: dict[str, Any] | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().split(".")
            current = data
            for part in section:
                current = current.setdefault(part, {})
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        current[key.strip()] = value
    return data


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _legacy_toml_to_json_routing(path: Path) -> dict[str, Any]:
    legacy = _load_toml(path)
    roles = legacy.get("roles", {})
    profiles = legacy.get("profiles", {})
    converted: dict[str, Any] = {"version": 1, "roles": {}}
    for role, profile_name in roles.items():
        profile_data = profiles.get(profile_name, {})
        if not isinstance(profile_data, dict) or not profile_data.get("model"):
            continue
        converted["roles"][role] = {
            "model": str(profile_data["model"]),
        }
        if profile_data.get("reasoning_effort"):
            converted["roles"][role]["reasoning_effort"] = str(profile_data["reasoning_effort"])
    converted["_warnings"] = [
        f"Legacy {path.name} detected; migrate this configuration to models.json."
    ]
    return converted


def _load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    if path.suffix.lower() == ".toml":
        return _legacy_toml_to_json_routing(path)
    return normalize_json_routing(_load_json(path))


def _normalize_profile(role: str, profile: Any) -> dict[str, str]:
    if not isinstance(profile, dict):
        raise ValueError(f"Role {role!r} profile must be an object.")
    unknown_fields = set(profile) - ALLOWED_ROLE_FIELDS
    if unknown_fields:
        names = ", ".join(sorted(unknown_fields))
        raise ValueError(f"Role {role!r} has unsupported field(s): {names}.")
    model = profile.get("model")
    if not model:
        raise ValueError(f"Role {role!r} must define model.")
    normalized = {"model": str(model)}
    if profile.get("reasoning_effort"):
        normalized["reasoning_effort"] = str(profile["reasoning_effort"])
    return normalized


def normalize_json_routing(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Model routing must be a JSON object.")
    roles = data.get("roles")
    if not isinstance(roles, dict):
        raise ValueError("Model routing must contain a roles object.")

    normalized: dict[str, Any] = {"version": int(data.get("version", 1)), "roles": {}}
    warnings = data.get("_warnings")
    if warnings:
        normalized["_warnings"] = list(warnings)

    for role, role_config in roles.items():
        if role not in KNOWN_ROLES:
            raise ValueError(f"Unknown Concord role {role!r}.")
        if isinstance(role_config, list):
            if role not in REVIEW_POOL_ROLES:
                raise ValueError(f"Role {role!r} does not support a profile array.")
            if not 1 <= len(role_config) <= 4:
                raise ValueError(f"Role {role!r} profile array must contain 1 to 4 profiles.")
            profiles = [_normalize_profile(role, profile) for profile in role_config]
            identities = {(profile["model"], profile.get("reasoning_effort")) for profile in profiles}
            if len(identities) != len(profiles):
                raise ValueError(f"Role {role!r} profile array contains a duplicate profile.")
            normalized["roles"][role] = profiles
        else:
            normalized["roles"][role] = _normalize_profile(role, role_config)
    return normalized


def load_model_routing(
    default_config_path: str | os.PathLike[str] | None = None,
    user_config_path: str | os.PathLike[str] | None = None,
    repo_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    default_path = Path(default_config_path) if default_config_path else _default_config_for_repo(repo_root)
    routing = _load_config(default_path)

    if user_config_path is not None:
        user_path = Path(user_config_path)
    elif USER_CONFIG.exists():
        user_path = USER_CONFIG
    elif LEGACY_USER_CONFIG.exists():
        user_path = LEGACY_USER_CONFIG
    else:
        user_path = None

    if user_path and user_path.exists():
        user_routing = _load_config(user_path)
        warnings = list(routing.get("_warnings", [])) + list(user_routing.get("_warnings", []))
        routing = _deep_merge(routing, user_routing)
        if warnings:
            routing["_warnings"] = warnings
    return normalize_json_routing(routing)


def resolve_role_profiles(role: str, routing: dict[str, Any] | None = None) -> tuple[list[ModelProfile], list[str]]:
    config = routing if routing is not None else load_model_routing()
    roles = config.get("roles", {})
    warnings = list(config.get("_warnings", []))
    role_data = roles.get(role)
    resolved_role = role
    if not role_data:
        role_data = roles.get("default")
        resolved_role = "default"
        warnings.append(f"Role {role!r} is not configured; using 'default' role model.")
    if isinstance(role_data, list) and resolved_role not in REVIEW_POOL_ROLES:
        raise ValueError(f"Role {resolved_role!r} does not support a profile array.")
    profile_data = role_data if isinstance(role_data, list) else [role_data]
    profiles = []
    for item in profile_data:
        if not isinstance(item, dict) or not item.get("model"):
            raise ValueError(f"Role {resolved_role!r} must define a model.")
        profiles.append(ModelProfile(
            role=resolved_role,
            model=str(item["model"]),
            reasoning_effort=item.get("reasoning_effort"),
        ))
    return profiles, warnings


def resolve_role_profile(role: str, routing: dict[str, Any] | None = None) -> tuple[ModelProfile, list[str]]:
    profiles, warnings = resolve_role_profiles(role, routing)
    return profiles[0], warnings


def _build_startup_info_instruction(role: str, profile: ModelProfile) -> str:
    effort = profile.reasoning_effort or "default"
    description = ROLE_DESCRIPTIONS.get(role, DEFAULT_ROLE_DESCRIPTION)
    visible_info = f"[Concord Info] {role} | {profile.model} | {effort}\n{description}"
    return (
        "[Concord startup info]\n"
        "Before any other action or tool call, send the following text unchanged "
        "as your first standalone visible status message. Send it exactly once, "
        "and do not infer or alter the model value:\n"
        f"{visible_info}\n"
        "[/Concord startup info]"
    )


def build_spawn_requests(
    role: str,
    task: str,
    available_agent_types: set[str] | list[str] | tuple[str, ...] | None = None,
    routing: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    profiles, warnings = resolve_role_profiles(role, routing)
    available = set(available_agent_types or ())
    use_role_agent = role in available
    agent_type = role if use_role_agent else "default"
    base_message = task
    if not use_role_agent:
        prompt = ROLE_PROMPTS.get(role, f"You are Concord role {role}. Follow the role contract for this task.")
        base_message = f"[Concord role prompt fallback: {role}]\n{prompt}\n\nTask:\n{task}"
    requests = []
    for profile in profiles:
        startup_info = _build_startup_info_instruction(role, profile)
        request: dict[str, Any] = {
            "agent_type": agent_type,
            "message": f"{startup_info}\n\n{base_message}",
            **profile.to_spawn_options(),
        }
        if warnings:
            request["warnings"] = warnings
        requests.append(request)
    return requests


def build_spawn_requests_for_assurance(
    role: str,
    task: str,
    assurance_mode: str | None,
    available_agent_types: set[str] | list[str] | tuple[str, ...] | None = None,
    routing: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    requests = build_spawn_requests(role, task, available_agent_types, routing)
    if role not in REVIEW_POOL_ROLES:
        return requests[:1]
    if assurance_mode == "strict":
        return requests
    return requests[:1]


def build_spawn_request(
    role: str,
    task: str,
    available_agent_types: set[str] | list[str] | tuple[str, ...] | None = None,
    routing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return build_spawn_requests(role, task, available_agent_types, routing)[0]


def extract_json_payload(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("{"):
        return json.loads(stripped)

    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        return json.loads(fence.group(1))

    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found in input.")
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : index + 1])
    raise ValueError("No complete JSON object found in input.")


def parse_natural_language_routing(text: str) -> dict[str, Any]:
    role_pattern = "|".join(sorted((role for role in KNOWN_ROLES if role != "default"), key=len, reverse=True))
    pattern = re.compile(
        rf"(?P<role>{role_pattern})\s*(?:用|uses?|=|:)\s*(?P<model>[A-Za-z0-9._/-]+)(?:\s+(?P<effort>low|medium|high|xhigh|max|ultra))?",
        flags=re.IGNORECASE,
    )
    roles: dict[str, Any] = {}
    for match in pattern.finditer(text):
        role = match.group("role")
        model = match.group("model")
        effort = match.group("effort")
        profile = {"model": model}
        if effort:
            profile["reasoning_effort"] = effort.lower()
        existing = roles.get(role)
        if existing is None:
            roles[role] = profile
        elif isinstance(existing, list):
            existing.append(profile)
        else:
            roles[role] = [existing, profile]
    if not roles:
        raise ValueError("Could not parse a clear role -> model mapping from natural language.")
    return normalize_json_routing({"version": 1, "roles": roles})


def apply_model_routing(routing: dict[str, Any], target_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    target = Path(target_path) if target_path else USER_CONFIG
    normalized = normalize_json_routing(routing)
    target.parent.mkdir(parents=True, exist_ok=True)
    backup_path = None
    if target.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = target.with_name(f"{target.name}.bak-{stamp}")
        counter = 1
        while backup.exists():
            backup = target.with_name(f"{target.name}.bak-{stamp}-{counter}")
            counter += 1
        shutil.copy2(target, backup)
        backup_path = str(backup)
    target.write_text(
        json.dumps(normalized, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"path": str(target), "backup_path": backup_path, "routing": normalized}


def _role_uses_profile_pool(role: str, routing: dict[str, Any]) -> bool:
    roles = routing.get("roles", {})
    role_data = roles.get(role) or roles.get("default")
    return isinstance(role_data, list)


def _print_profile(role: str) -> None:
    routing = load_model_routing()
    profiles, warnings = resolve_role_profiles(role, routing)
    if not _role_uses_profile_pool(role, routing):
        profile = profiles[0]
        payload = {"role": profile.role, **profile.to_spawn_options(), "warnings": warnings}
    else:
        payload = {
            "role": profiles[0].role,
            "profiles": [profile.to_spawn_options() for profile in profiles],
            "warnings": warnings,
        }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _print_spawn_request(role: str, task: str) -> None:
    routing = load_model_routing()
    requests = build_spawn_requests(role, task, routing=routing)
    payload: Any = (
        {"requests": requests}
        if _role_uses_profile_pool(role, routing)
        else requests[0]
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Resolve Concord Codex model routing.")
    subparsers = parser.add_subparsers(dest="command")

    role_parser = subparsers.add_parser("role", help="Resolve one role model.")
    role_parser.add_argument("role")

    spawn_parser = subparsers.add_parser("spawn", help="Preview a spawn_agent request.")
    spawn_parser.add_argument("role")
    spawn_parser.add_argument("task")

    apply_file_parser = subparsers.add_parser("apply-file", help="Apply a models.json file.")
    apply_file_parser.add_argument("path")
    apply_file_parser.add_argument("--target", default=str(USER_CONFIG))

    args, unknown = parser.parse_known_args(argv[1:])
    if args.command == "role":
        _print_profile(args.role)
        return 0
    if args.command == "spawn":
        _print_spawn_request(args.role, args.task)
        return 0
    if args.command == "apply-file":
        payload = normalize_json_routing(_load_json(Path(args.path)))
        result = apply_model_routing(payload, args.target)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    legacy = argparse.ArgumentParser(description="Resolve Concord Codex model routing.")
    legacy.add_argument("role", nargs="?", default="planner")
    legacy.add_argument("--task", default="")
    legacy_args = legacy.parse_args(argv[1:])
    if legacy_args.task:
        _print_spawn_request(legacy_args.role, legacy_args.task)
    else:
        _print_profile(legacy_args.role)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
