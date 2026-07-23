#!/usr/bin/env python3
"""Small config helpers shared by Concord Codex installers and tests."""

from __future__ import annotations

import sys
from pathlib import Path


def ensure_multi_agent_enabled(text: str) -> str:
    lines = text.splitlines()
    output: list[str] = []
    in_features = False
    saw_features = False
    saw_multi_agent = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_features and not saw_multi_agent:
                output.append("multi_agent = true")
                saw_multi_agent = True
            in_features = stripped == "[features]"
            saw_features = saw_features or in_features
            output.append(line)
            continue
        if in_features and stripped.startswith("multi_agent"):
            output.append("multi_agent = true")
            saw_multi_agent = True
            continue
        output.append(line)

    if in_features and not saw_multi_agent:
        output.append("multi_agent = true")
        saw_multi_agent = True
    if not saw_features:
        if output and output[-1] != "":
            output.append("")
        output.extend(["[features]", "multi_agent = true"])
    if output and output[-1] != "":
        return "\n".join(output) + "\n"
    return "\n".join(output)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: codex_installer_config.py <config.toml>", file=sys.stderr)
        return 2
    path = Path(argv[1])
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    updated = ensure_multi_agent_enabled(current)
    path.write_text(updated, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
