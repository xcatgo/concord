#!/usr/bin/env python3
"""Command line entrypoint for Concord runtime helpers."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from concord_runtime import git_commit, model_routing, project_config, review, state

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def _print(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _document_language_for_state(state_path: Path) -> str:
    if state_path.name == "state.md" and state_path.parent.name == ".concord":
        project_root = state_path.parent.parent
        config = project_config.load_project_config(project_root)
        language = config.get("language", "cn")
    else:
        language = "cn"
    if language not in {"cn", "en"}:
        raise ValueError("language must be cn or en")
    return language


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Concord deterministic runtime.")
    subparsers = parser.add_subparsers(dest="domain")

    model_parser = subparsers.add_parser("model")
    model_parser.add_argument("model_args", nargs=argparse.REMAINDER)

    config_parser = subparsers.add_parser("config")
    config_sub = config_parser.add_subparsers(dest="config_command")
    config_read = config_sub.add_parser("read")
    config_read.add_argument("project_root")
    config_write = config_sub.add_parser("write")
    config_write.add_argument("project_root")
    config_write.add_argument("--input", required=True)

    git_parser = subparsers.add_parser("git")
    git_sub = git_parser.add_subparsers(dest="git_command")
    git_inspect = git_sub.add_parser("inspect")
    git_inspect.add_argument("project_root")
    git_inspect.add_argument("--file", action="append", required=True)
    git_execute = git_sub.add_parser("execute")
    git_execute.add_argument("project_root")
    git_execute.add_argument("--file", action="append", required=True)
    git_execute.add_argument("--message", required=True)
    git_execute.add_argument("--expected-fingerprint", required=True)

    review_parser = subparsers.add_parser("review")
    review_sub = review_parser.add_subparsers(dest="review_command")
    review_aggregate = review_sub.add_parser("aggregate")
    review_aggregate.add_argument("--input", required=True)
    review_aggregate.add_argument("--expected-reviewer", action="append", required=True)

    state_parser = subparsers.add_parser("state")
    state_sub = state_parser.add_subparsers(dest="state_command")

    init_parser = state_sub.add_parser("init")
    init_parser.add_argument("path")

    read_parser = state_sub.add_parser("read")
    read_parser.add_argument("path")

    next_parser = state_sub.add_parser("next-action")
    next_parser.add_argument("path")

    transition_parser = state_sub.add_parser("transition")
    transition_parser.add_argument("path")
    transition_parser.add_argument("guid")
    transition_parser.add_argument("phase")
    transition_parser.add_argument("--expected-revision", type=int, required=True)
    transition_parser.add_argument("--operation-id")

    rollback_parser = state_sub.add_parser("rollback")
    rollback_parser.add_argument("path")
    rollback_parser.add_argument("guid")
    rollback_parser.add_argument("phase")
    rollback_parser.add_argument("--expected-revision", type=int, required=True)
    rollback_parser.add_argument("--reason", required=True)
    rollback_parser.add_argument("--operation-id")

    requirement_parser = state_sub.add_parser("requirement")
    requirement_sub = requirement_parser.add_subparsers(dest="requirement_command")
    requirement_next_seq = requirement_sub.add_parser("next-seq")
    requirement_next_seq.add_argument("path")
    requirement_add = requirement_sub.add_parser("add")
    requirement_add.add_argument("path")
    requirement_add.add_argument("--expected-revision", type=int, required=True)
    requirement_add.add_argument("--name", required=True)
    requirement_add.add_argument(
        "--tier", choices=("UNCLASSIFIED", "S", "M", "L", "XL"), default="UNCLASSIFIED"
    )
    requirement_add.add_argument("--directory", required=True)
    requirement_add.add_argument("--guid")
    requirement_add.add_argument("--operation-id")
    requirement_focus = requirement_sub.add_parser("focus")
    requirement_focus.add_argument("path")
    requirement_focus.add_argument("guid")
    requirement_focus.add_argument("--expected-revision", type=int, required=True)
    requirement_focus.add_argument("--operation-id")
    requirement_tier = requirement_sub.add_parser("tier")
    requirement_tier.add_argument("path")
    requirement_tier.add_argument("guid")
    requirement_tier.add_argument("--expected-revision", type=int, required=True)
    requirement_tier.add_argument("--tier", choices=("S", "M", "L", "XL"), required=True)
    requirement_tier.add_argument("--directory", required=True)
    requirement_tier.add_argument("--name")
    requirement_tier.add_argument("--operation-id")

    assurance_parser = state_sub.add_parser("assurance")
    assurance_sub = assurance_parser.add_subparsers(dest="assurance_command")
    assurance_decide = assurance_sub.add_parser("decide")
    assurance_decide.add_argument("path")
    assurance_decide.add_argument("guid")
    assurance_decide.add_argument("--expected-revision", type=int, required=True)
    assurance_decide.add_argument("--input", required=True)
    assurance_decide.add_argument("--operation-id")
    assurance_set = assurance_sub.add_parser("set")
    assurance_set.add_argument("path")
    assurance_set.add_argument("guid")
    assurance_set.add_argument("--expected-revision", type=int, required=True)
    assurance_set.add_argument("--mode", choices=("light", "strict"), required=True)
    assurance_set.add_argument("--source", choices=("auto", "user", "config"), required=True)
    assurance_set.add_argument("--reason", required=True)
    assurance_set.add_argument("--operation-id")

    maintenance_parser = state_sub.add_parser("maintenance")
    maintenance_sub = maintenance_parser.add_subparsers(dest="maintenance_command")
    maintenance_init = maintenance_sub.add_parser("init")
    maintenance_init.add_argument("path")
    maintenance_init.add_argument("guid")
    maintenance_init.add_argument("--expected-revision", type=int, required=True)
    maintenance_init.add_argument("--input", required=True)
    maintenance_init.add_argument("--operation-id")
    maintenance_item = maintenance_sub.add_parser("item")
    maintenance_item_sub = maintenance_item.add_subparsers(dest="maintenance_item_command")
    maintenance_item_add = maintenance_item_sub.add_parser("add")
    maintenance_item_add.add_argument("path")
    maintenance_item_add.add_argument("guid")
    maintenance_item_add.add_argument("--expected-revision", type=int, required=True)
    maintenance_item_add.add_argument("--input", required=True)
    maintenance_item_add.add_argument("--operation-id")
    maintenance_item_update = maintenance_item_sub.add_parser("update")
    maintenance_item_update.add_argument("path")
    maintenance_item_update.add_argument("guid")
    maintenance_item_update.add_argument("item_id")
    maintenance_item_update.add_argument("--expected-revision", type=int, required=True)
    maintenance_item_update.add_argument("--status", required=True)
    maintenance_item_update.add_argument("--operation-id")
    maintenance_item_split = maintenance_item_sub.add_parser("split")
    maintenance_item_split.add_argument("path")
    maintenance_item_split.add_argument("guid")
    maintenance_item_split.add_argument("item_id")
    maintenance_item_split.add_argument("--expected-revision", type=int, required=True)
    maintenance_item_split.add_argument("--name", required=True)
    maintenance_item_split.add_argument("--tier", choices=("S", "M", "L", "XL"), required=True)
    maintenance_item_split.add_argument("--directory", required=True)
    maintenance_item_split.add_argument("--operation-id")
    maintenance_discover = maintenance_sub.add_parser("discover")
    maintenance_discover.add_argument("path")
    maintenance_discover.add_argument("guid")
    maintenance_discover.add_argument("--expected-revision", type=int, required=True)
    maintenance_discover.add_argument("--project-root", required=True)
    maintenance_discover.add_argument("--max-files", type=int, default=200)
    maintenance_discover.add_argument("--operation-id")
    maintenance_batch = maintenance_sub.add_parser("batch")
    maintenance_batch_sub = maintenance_batch.add_subparsers(dest="maintenance_batch_command")
    maintenance_batch_propose = maintenance_batch_sub.add_parser("propose")
    maintenance_batch_propose.add_argument("path")
    maintenance_batch_propose.add_argument("guid")
    maintenance_batch_propose.add_argument("--max-items", type=int, default=3)
    maintenance_batch_freeze = maintenance_batch_sub.add_parser("freeze")
    maintenance_batch_freeze.add_argument("path")
    maintenance_batch_freeze.add_argument("guid")
    maintenance_batch_freeze.add_argument("--expected-revision", type=int, required=True)
    maintenance_batch_freeze.add_argument("--batch-id", required=True)
    maintenance_batch_freeze.add_argument("--item", action="append", required=True)
    maintenance_batch_freeze.add_argument("--reason", required=True)
    maintenance_batch_freeze.add_argument("--operation-id")
    maintenance_batch_complete = maintenance_batch_sub.add_parser("complete")
    maintenance_batch_complete.add_argument("path")
    maintenance_batch_complete.add_argument("guid")
    maintenance_batch_complete.add_argument("--expected-revision", type=int, required=True)
    maintenance_batch_complete.add_argument("--batch-id", required=True)
    maintenance_batch_complete.add_argument("--summary", required=True)
    maintenance_batch_complete.add_argument("--operation-id")
    maintenance_backlog = maintenance_sub.add_parser("backlog")
    maintenance_backlog_sub = maintenance_backlog.add_subparsers(dest="maintenance_backlog_command")
    maintenance_backlog_list = maintenance_backlog_sub.add_parser("list")
    maintenance_backlog_list.add_argument("path")
    maintenance_backlog_list.add_argument("guid")

    state_review_parser = state_sub.add_parser("review")
    state_review_sub = state_review_parser.add_subparsers(dest="state_review_command")
    state_review_record = state_review_sub.add_parser("record")
    state_review_record.add_argument("path")
    state_review_record.add_argument("guid")
    state_review_record.add_argument("--expected-revision", type=int, required=True)
    state_review_record.add_argument("--input", required=True)
    state_review_record.add_argument("--expected-reviewer", action="append", required=True)
    state_review_record.add_argument("--diff-fingerprint", required=True)
    state_review_record.add_argument("--operation-id")

    commit_parser = state_sub.add_parser("commit")
    commit_sub = commit_parser.add_subparsers(dest="commit_command")
    commit_propose = commit_sub.add_parser("propose")
    commit_propose.add_argument("path")
    commit_propose.add_argument("guid")
    commit_propose.add_argument("--expected-revision", type=int, required=True)
    commit_propose.add_argument("--input", required=True)
    commit_propose.add_argument("--operation-id")
    commit_record = commit_sub.add_parser("record")
    commit_record.add_argument("path")
    commit_record.add_argument("guid")
    commit_record.add_argument("--expected-revision", type=int, required=True)
    commit_record.add_argument("--commit-hash", required=True)
    commit_record.add_argument("--operation-id")
    commit_skip = commit_sub.add_parser("skip")
    commit_skip.add_argument("path")
    commit_skip.add_argument("guid")
    commit_skip.add_argument("--expected-revision", type=int, required=True)
    commit_skip.add_argument("--reason", required=True)
    commit_skip.add_argument("--operation-id")

    lock_parser = state_sub.add_parser("lock")
    lock_sub = lock_parser.add_subparsers(dest="lock_command")
    lock_acquire = lock_sub.add_parser("acquire")
    lock_acquire.add_argument("path")
    lock_acquire.add_argument("guid")
    lock_acquire.add_argument("--expected-revision", type=int, required=True)
    lock_acquire.add_argument("--owner", required=True)
    lock_acquire.add_argument("--role", required=True)
    lock_acquire.add_argument("--command", required=True)
    lock_acquire.add_argument("--ttl-seconds", type=int, default=900)
    lock_release = lock_sub.add_parser("release")
    lock_release.add_argument("path")
    lock_release.add_argument("operation_id")
    lock_release.add_argument("--expected-revision", type=int, required=True)
    lock_recover = lock_sub.add_parser("recover")
    lock_recover.add_argument("path")
    lock_recover.add_argument("operation_id")
    lock_recover.add_argument("--expected-revision", type=int, required=True)
    lock_recover.add_argument("--reason", required=True)

    pending_parser = state_sub.add_parser("pending")
    pending_sub = pending_parser.add_subparsers(dest="pending_command")
    pending_set = pending_sub.add_parser("set")
    pending_set.add_argument("path")
    pending_set.add_argument("guid")
    pending_set.add_argument("--expected-revision", type=int, required=True)
    pending_set.add_argument("--type", choices=("decision", "blocked", "rollback"), required=True)
    pending_set.add_argument("--decision-point")
    pending_set.add_argument("--question")
    pending_set.add_argument("--reason")
    pending_set.add_argument("--required-action")
    pending_set.add_argument("--from-phase", dest="from_phase")
    pending_set.add_argument("--to-phase", dest="to_phase")
    pending_set.add_argument("--operation-id")
    pending_clear = pending_sub.add_parser("clear")
    pending_clear.add_argument("path")
    pending_clear.add_argument("guid")
    pending_clear.add_argument("--expected-revision", type=int, required=True)
    pending_clear.add_argument("--operation-id")

    event_parser = state_sub.add_parser("event")
    event_sub = event_parser.add_subparsers(dest="event_command")
    event_append = event_sub.add_parser("append")
    event_append.add_argument("path")
    event_append.add_argument("guid")
    event_append.add_argument("--expected-revision", type=int, required=True)
    event_append.add_argument("--actor", required=True)
    event_append.add_argument("--action", required=True)
    event_append.add_argument("--summary", required=True)
    event_append.add_argument("--artifact", action="append", default=[])
    event_append.add_argument("--operation-id")

    migrate_parser = state_sub.add_parser("migrate")
    migrate_parser.add_argument("source")
    migrate_parser.add_argument("target", nargs="?")

    args = parser.parse_args(argv[1:])
    if args.domain == "model":
        return model_routing.main([argv[0], *args.model_args])
    if args.domain == "config":
        if args.config_command == "read":
            _print(project_config.load_project_config(Path(args.project_root)))
            return 0
        if args.config_command == "write":
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            _print(project_config.write_project_config(Path(args.project_root), payload))
            return 0
    if args.domain == "git":
        if args.git_command == "inspect":
            _print(git_commit.inspect_commit_candidates(Path(args.project_root), args.file))
            return 0
        if args.git_command == "execute":
            _print(
                git_commit.execute_commit(
                    Path(args.project_root),
                    args.file,
                    args.message,
                    args.expected_fingerprint,
                )
            )
            return 0
    if args.domain == "review" and args.review_command == "aggregate":
        reviews = json.loads(Path(args.input).read_text(encoding="utf-8"))
        _print(review.aggregate_reviews(reviews, args.expected_reviewer))
        return 0
    if args.domain == "state":
        if args.state_command == "init":
            _print(state.initialize_state(Path(args.path)))
            return 0
        if args.state_command == "read":
            _print(state.load_state(Path(args.path)))
            return 0
        if args.state_command == "next-action":
            _print(state.next_action(Path(args.path)))
            return 0
        if args.state_command == "transition":
            _print(state.transition(Path(args.path), args.guid, args.phase, args.expected_revision, args.operation_id))
            return 0
        if args.state_command == "rollback":
            _print(state.rollback(Path(args.path), args.guid, args.phase, args.expected_revision, args.reason, args.operation_id))
            return 0
        if args.state_command == "requirement" and args.requirement_command == "add":
            language = _document_language_for_state(Path(args.path))
            _print(
                state.add_requirement(
                    Path(args.path),
                    args.name,
                    args.tier,
                    args.directory,
                    args.expected_revision,
                    args.guid,
                    args.operation_id,
                    language,
                )
            )
            return 0
        if args.state_command == "requirement" and args.requirement_command == "next-seq":
            _print({"seq": state.next_requirement_seq(Path(args.path))})
            return 0
        if args.state_command == "requirement" and args.requirement_command == "focus":
            _print(state.set_focus(Path(args.path), args.guid, args.expected_revision, args.operation_id))
            return 0
        if args.state_command == "requirement" and args.requirement_command == "tier":
            language = _document_language_for_state(Path(args.path))
            _print(
                state.set_requirement_tier(
                    Path(args.path), args.guid, args.tier, args.directory, args.expected_revision,
                    args.operation_id, language, args.name,
                )
            )
            return 0
        if args.state_command == "assurance" and args.assurance_command == "decide":
            context = json.loads(Path(args.input).read_text(encoding="utf-8"))
            _print(
                state.decide_assurance(
                    Path(args.path), args.guid, args.expected_revision, context,
                    args.operation_id,
                )
            )
            return 0
        if args.state_command == "assurance" and args.assurance_command == "set":
            _print(
                state.set_assurance(
                    Path(args.path), args.guid, args.expected_revision, args.mode,
                    args.source, args.reason, args.operation_id,
                )
            )
            return 0
        if args.state_command == "maintenance" and args.maintenance_command == "init":
            boundary = json.loads(Path(args.input).read_text(encoding="utf-8"))
            _print(
                state.init_maintenance(
                    Path(args.path), args.guid, args.expected_revision, boundary,
                    args.operation_id,
                )
            )
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "item"
            and args.maintenance_item_command == "add"
        ):
            item = json.loads(Path(args.input).read_text(encoding="utf-8"))
            _print(
                state.add_maintenance_item(
                    Path(args.path), args.guid, args.expected_revision, item,
                    args.operation_id,
                )
            )
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "item"
            and args.maintenance_item_command == "update"
        ):
            _print(
                state.update_maintenance_item(
                    Path(args.path), args.guid, args.expected_revision, args.item_id,
                    args.status, args.operation_id,
                )
            )
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "item"
            and args.maintenance_item_command == "split"
        ):
            language = _document_language_for_state(Path(args.path))
            _print(
                state.split_maintenance_item(
                    Path(args.path), args.guid, args.expected_revision, args.item_id,
                    args.name, args.tier, args.directory, args.operation_id, language,
                )
            )
            return 0
        if args.state_command == "maintenance" and args.maintenance_command == "discover":
            _print(
                state.discover_maintenance_items(
                    Path(args.path), args.guid, args.expected_revision,
                    Path(args.project_root), args.max_files, args.operation_id,
                )
            )
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "batch"
            and args.maintenance_batch_command == "propose"
        ):
            _print(state.propose_maintenance_batch(Path(args.path), args.guid, args.max_items))
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "batch"
            and args.maintenance_batch_command == "freeze"
        ):
            _print(
                state.freeze_maintenance_batch(
                    Path(args.path), args.guid, args.expected_revision, args.batch_id,
                    args.item, args.reason, args.operation_id,
                )
            )
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "batch"
            and args.maintenance_batch_command == "complete"
        ):
            _print(
                state.complete_maintenance_batch(
                    Path(args.path), args.guid, args.expected_revision, args.batch_id,
                    args.summary, args.operation_id,
                )
            )
            return 0
        if (
            args.state_command == "maintenance"
            and args.maintenance_command == "backlog"
            and args.maintenance_backlog_command == "list"
        ):
            _print(state.list_maintenance_backlog(Path(args.path), args.guid))
            return 0
        if args.state_command == "review" and args.state_review_command == "record":
            result = json.loads(Path(args.input).read_text(encoding="utf-8"))
            _print(
                state.record_review_gate(
                    Path(args.path), args.guid, args.expected_revision, result,
                    args.expected_reviewer, args.diff_fingerprint, args.operation_id,
                )
            )
            return 0
        if args.state_command == "commit" and args.commit_command == "propose":
            proposal = json.loads(Path(args.input).read_text(encoding="utf-8"))
            _print(
                state.propose_git_commit(
                    Path(args.path), args.guid, args.expected_revision, proposal,
                    args.operation_id,
                )
            )
            return 0
        if args.state_command == "commit" and args.commit_command == "record":
            _print(
                state.record_git_commit(
                    Path(args.path), args.guid, args.expected_revision, args.commit_hash,
                    args.operation_id,
                )
            )
            return 0
        if args.state_command == "commit" and args.commit_command == "skip":
            _print(
                state.skip_git_commit(
                    Path(args.path), args.guid, args.expected_revision, args.reason,
                    args.operation_id,
                )
            )
            return 0
        if args.state_command == "lock" and args.lock_command == "acquire":
            _print(
                state.acquire_lock(
                    Path(args.path),
                    args.expected_revision,
                    args.owner,
                    args.role,
                    args.guid,
                    args.command,
                    args.ttl_seconds,
                )
            )
            return 0
        if args.state_command == "lock" and args.lock_command == "release":
            _print(state.release_lock(Path(args.path), args.expected_revision, args.operation_id))
            return 0
        if args.state_command == "lock" and args.lock_command == "recover":
            _print(
                state.recover_lock(
                    Path(args.path), args.expected_revision, args.operation_id, args.reason
                )
            )
            return 0
        if args.state_command == "pending" and args.pending_command == "set":
            pending = {"type": args.type}
            for key in ("decision_point", "question", "reason", "required_action"):
                value = getattr(args, key)
                if value is not None:
                    pending[key] = value
            if args.from_phase is not None:
                pending["from"] = args.from_phase
            if args.to_phase is not None:
                pending["to"] = args.to_phase
            _print(state.set_pending(Path(args.path), args.guid, args.expected_revision, pending, args.operation_id))
            return 0
        if args.state_command == "pending" and args.pending_command == "clear":
            _print(state.clear_pending(Path(args.path), args.guid, args.expected_revision, args.operation_id))
            return 0
        if args.state_command == "event" and args.event_command == "append":
            _print(
                state.append_event(
                    Path(args.path),
                    args.guid,
                    args.expected_revision,
                    args.actor,
                    args.action,
                    args.summary,
                    args.artifact,
                    args.operation_id,
                )
            )
            return 0
        if args.state_command == "migrate":
            source = Path(args.source)
            if source.suffix.lower() == ".json":
                if not args.target:
                    migrate_parser.error("JSON migration requires a target state.md path")
                _print(state.migrate_state_json(source, Path(args.target)))
            else:
                if args.target and Path(args.target) != source:
                    migrate_parser.error("legacy state.md migration is in-place; omit target")
                _print(state.migrate_legacy_state_md(source))
            return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
