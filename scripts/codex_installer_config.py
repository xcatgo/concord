#!/usr/bin/env python3
"""Small config helpers shared by Concord Codex installers and tests."""

from __future__ import annotations

import sys
import os
from datetime import datetime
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
        if in_features and "=" in stripped and stripped.split("=", 1)[0].strip() == "multi_agent":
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


def backup_path_for(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    candidate = path.with_name(f"{path.name}.bak-{stamp}")
    counter = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
        counter += 1
    return candidate


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: codex_installer_config.py <config.toml>", file=sys.stderr)
        return 2
    path = Path(argv[1])
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    updated = ensure_multi_agent_enabled(current)
    if path.exists():
        backup = backup_path_for(path)
        backup.write_text(current, encoding="utf-8", newline="\n")
    atomic_write_text(path, updated)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
