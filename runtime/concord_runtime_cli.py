#!/usr/bin/env python3
"""Command line entrypoint for Concord runtime helpers."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from concord_runtime import model_routing, state


def _print(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Concord deterministic runtime.")
    subparsers = parser.add_subparsers(dest="domain")

    model_parser = subparsers.add_parser("model")
    model_parser.add_argument("model_args", nargs=argparse.REMAINDER)

    state_parser = subparsers.add_parser("state")
    state_sub = state_parser.add_subparsers(dest="state_command")

    init_parser = state_sub.add_parser("init")
    init_parser.add_argument("path")

    read_parser = state_sub.add_parser("read")
    read_parser.add_argument("path")

    transition_parser = state_sub.add_parser("transition")
    transition_parser.add_argument("path")
    transition_parser.add_argument("guid")
    transition_parser.add_argument("phase")
    transition_parser.add_argument("--expected-revision", type=int, required=True)

    rollback_parser = state_sub.add_parser("rollback")
    rollback_parser.add_argument("path")
    rollback_parser.add_argument("guid")
    rollback_parser.add_argument("phase")
    rollback_parser.add_argument("--expected-revision", type=int, required=True)
    rollback_parser.add_argument("--reason", required=True)

    migrate_parser = state_sub.add_parser("migrate")
    migrate_parser.add_argument("state_md")
    migrate_parser.add_argument("state_json")

    args = parser.parse_args(argv[1:])
    if args.domain == "model":
        return model_routing.main([argv[0], *args.model_args])
    if args.domain == "state":
        if args.state_command == "init":
            _print(state.write_state(Path(args.path), state.initial_state(), expected_revision=0))
            return 0
        if args.state_command == "read":
            _print(state.load_state(Path(args.path)))
            return 0
        if args.state_command == "transition":
            _print(state.transition(Path(args.path), args.guid, args.phase, args.expected_revision))
            return 0
        if args.state_command == "rollback":
            _print(state.rollback(Path(args.path), args.guid, args.phase, args.expected_revision, args.reason))
            return 0
        if args.state_command == "migrate":
            _print(state.migrate_state_md(Path(args.state_md), Path(args.state_json)))
            return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
