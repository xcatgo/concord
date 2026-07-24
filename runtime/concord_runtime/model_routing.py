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

ROLE_PROMPTS = {
    "planner": "You are Concord planner. Clarify requirements, define scope, capture intent locks, and do not modify product code.",
    "plan-reviewer": "You are Concord plan-reviewer. Review plans for gaps, risks, constraints, and acceptance criteria before implementation.",
    "implementer": "You are Concord implementer. Implement only the accepted plan, follow TDD, and preserve the intent lock.",
    "code-reviewer": "You are Concord code-reviewer. Review changes read-only, return findings, and do not modify files.",
    "summarizer": "You are Concord summarizer. Produce concise incremental summaries of completed work and decisions.",
}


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
        if not isinstance(role_config, dict):
            raise ValueError(f"Role {role!r} must be an object.")
        unknown_fields = set(role_config) - ALLOWED_ROLE_FIELDS
        if unknown_fields:
            names = ", ".join(sorted(unknown_fields))
            raise ValueError(f"Role {role!r} has unsupported field(s): {names}.")
        model = role_config.get("model")
        if not model:
            raise ValueError(f"Role {role!r} must define model.")
        normalized["roles"][role] = {"model": str(model)}
        if role_config.get("reasoning_effort"):
            normalized["roles"][role]["reasoning_effort"] = str(role_config["reasoning_effort"])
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


def resolve_role_profile(role: str, routing: dict[str, Any] | None = None) -> tuple[ModelProfile, list[str]]:
    config = routing if routing is not None else load_model_routing()
    roles = config.get("roles", {})
    warnings = list(config.get("_warnings", []))
    role_data = roles.get(role)
    resolved_role = role
    if not role_data:
        role_data = roles.get("default")
        resolved_role = "default"
        warnings.append(f"Role {role!r} is not configured; using 'default' role model.")
    if not isinstance(role_data, dict) or not role_data.get("model"):
        raise ValueError(f"Role {resolved_role!r} must define a model.")
    return (
        ModelProfile(
            role=resolved_role,
            model=str(role_data["model"]),
            reasoning_effort=role_data.get("reasoning_effort"),
        ),
        warnings,
    )


def build_spawn_request(
    role: str,
    task: str,
    available_agent_types: set[str] | list[str] | tuple[str, ...] | None = None,
    routing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    profile, warnings = resolve_role_profile(role, routing)
    available = set(available_agent_types or ())
    use_role_agent = role in available
    agent_type = role if use_role_agent else "default"
    message = task
    if not use_role_agent:
        prompt = ROLE_PROMPTS.get(role, f"You are Concord role {role}. Follow the role contract for this task.")
        message = f"[Concord role prompt fallback: {role}]\n{prompt}\n\nTask:\n{task}"
    request: dict[str, Any] = {
        "agent_type": agent_type,
        "message": message,
        **profile.to_spawn_options(),
    }
    if warnings:
        request["warnings"] = warnings
    return request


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
    roles: dict[str, dict[str, str]] = {}
    for match in pattern.finditer(text):
        role = match.group("role")
        model = match.group("model")
        effort = match.group("effort")
        roles[role] = {"model": model}
        if effort:
            roles[role]["reasoning_effort"] = effort.lower()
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


def _print_profile(role: str) -> None:
    profile, warnings = resolve_role_profile(role)
    payload = {"role": profile.role, **profile.to_spawn_options(), "warnings": warnings}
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
        print(json.dumps(build_spawn_request(args.role, args.task), ensure_ascii=False, indent=2))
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
        print(json.dumps(build_spawn_request(legacy_args.role, legacy_args.task), ensure_ascii=False, indent=2))
    else:
        _print_profile(legacy_args.role)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
