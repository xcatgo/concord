#!/usr/bin/env python3
"""Codex runtime model routing helpers for Concord roles."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11 fallback.
    tomllib = None


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "references" / "codex-model-routing.toml"
USER_CONFIG = Path.home() / ".codex" / "concord" / "models.toml"

ROLE_PROMPTS = {
    "planner": "You are Concord planner. Clarify requirements, define scope, capture intent locks, and do not modify product code.",
    "plan-reviewer": "You are Concord plan-reviewer. Review plans for gaps, risks, constraints, and acceptance criteria before implementation.",
    "implementer": "You are Concord implementer. Implement only the accepted plan, follow TDD, and preserve the intent lock.",
    "code-reviewer": "You are Concord code-reviewer. Review changes read-only, report blockers and risks, and do not modify files.",
    "summarizer": "You are Concord summarizer. Produce concise incremental summaries of completed work and decisions.",
}


class ModelProfile:
    def __init__(
        self,
        profile: str,
        model: str,
        reasoning_effort: str | None = None,
        service_tier: str | None = None,
    ) -> None:
        self.profile = profile
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.service_tier = service_tier

    def to_spawn_options(self) -> dict[str, str]:
        options = {"model": self.model}
        if self.reasoning_effort:
            options["reasoning_effort"] = self.reasoning_effort
        if self.service_tier:
            options["service_tier"] = self.service_tier
        return options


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


def load_model_routing(
    default_config_path: str | os.PathLike[str] | None = None,
    user_config_path: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    default_path = Path(default_config_path) if default_config_path else DEFAULT_CONFIG
    user_path = Path(user_config_path) if user_config_path else USER_CONFIG
    routing = _load_toml(default_path)
    if user_path.exists():
        routing = _deep_merge(routing, _load_toml(user_path))
    return routing


def resolve_role_profile(role: str, routing: dict[str, Any] | None = None) -> tuple[ModelProfile, list[str]]:
    config = routing if routing is not None else load_model_routing()
    roles = config.get("roles", {})
    profiles = config.get("profiles", {})
    warnings: list[str] = []
    profile_name = roles.get(role)
    if not profile_name:
        profile_name = roles.get("default", "balanced")
        warnings.append(f"Role {role!r} is not configured; using {profile_name!r} profile.")
    profile_data = profiles.get(profile_name)
    if not isinstance(profile_data, dict) or not profile_data.get("model"):
        raise ValueError(f"Profile {profile_name!r} must define a model.")
    return (
        ModelProfile(
            profile=profile_name,
            model=str(profile_data["model"]),
            reasoning_effort=profile_data.get("reasoning_effort"),
            service_tier=profile_data.get("service_tier"),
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


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Resolve Concord Codex model routing.")
    parser.add_argument("role", nargs="?", default="planner")
    parser.add_argument("--task", default="")
    args = parser.parse_args(argv[1:])
    if args.task:
        print(json.dumps(build_spawn_request(args.role, args.task), ensure_ascii=False, indent=2))
    else:
        profile, warnings = resolve_role_profile(args.role)
        payload = {"profile": profile.profile, **profile.to_spawn_options(), "warnings": warnings}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
