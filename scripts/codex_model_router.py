#!/usr/bin/env python3
"""Compatibility entrypoint for Concord model routing."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

from concord_runtime.model_routing import *  # noqa: F401,F403,E402
from concord_runtime.model_routing import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
