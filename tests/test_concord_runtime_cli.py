import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "runtime" / "concord_runtime_cli.py"


class ConcordRuntimeCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state_path = Path(self.tmp.name) / ".concord" / "state.md"

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, check=True):
        return subprocess.run(
            [sys.executable, str(CLI), *map(str, args)],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=check,
        )

    def test_init_and_next_action_use_markdown_state(self):
        initialized = self.run_cli("state", "init", self.state_path)
        payload = json.loads(initialized.stdout)

        self.assertEqual(2, payload["version"])
        self.assertTrue(self.state_path.read_text(encoding="utf-8").startswith("---\n"))

        action = json.loads(self.run_cli("state", "next-action", self.state_path).stdout)
        self.assertEqual("wait_user", action["kind"])
        next_seq = json.loads(
            self.run_cli("state", "requirement", "next-seq", self.state_path).stdout
        )
        self.assertEqual({"seq": "0000"}, next_seq)

        registered = json.loads(
            self.run_cli(
                "state", "requirement", "add", self.state_path,
                "--expected-revision", "1", "--name", "批量导入", "--tier", "M",
                "--directory", "docs/concord/0000_批量导入_M",
            ).stdout
        )
        self.assertIsNotNone(registered["focus_requirement"])
        next_seq = json.loads(
            self.run_cli("state", "requirement", "next-seq", self.state_path).stdout
        )
        self.assertEqual({"seq": "0001"}, next_seq)
        action = json.loads(self.run_cli("state", "next-action", self.state_path).stdout)
        self.assertEqual("spawn", action["kind"])
        self.assertEqual("planner", action["role"])

    def test_requirement_tier_is_set_after_planner_classification(self):
        self.run_cli("state", "init", self.state_path)
        registered = json.loads(
            self.run_cli(
                "state", "requirement", "add", self.state_path,
                "--expected-revision", "1", "--name", "批量导入",
                "--directory", "docs/concord/0001_批量导入_UNCLASSIFIED",
            ).stdout
        )
        item = registered["requirements"][0]
        self.assertEqual("UNCLASSIFIED", item["tier"])

        classified = json.loads(
            self.run_cli(
                "state", "requirement", "tier", self.state_path, item["guid"],
                "--expected-revision", "2", "--tier", "L",
                "--directory", "docs/concord/0001_批量导入_L",
                "--name", "批量导入",
            ).stdout
        )
        self.assertEqual("L", classified["requirements"][0]["tier"])
        self.assertEqual("批量导入", classified["requirements"][0]["name"])

    def test_requirement_directory_uses_configured_language_and_four_digit_seq(self):
        self.run_cli("state", "init", self.state_path)

        bad_seq = self.run_cli(
            "state", "requirement", "add", self.state_path,
            "--expected-revision", "1", "--name", "统一签章Java调用",
            "--tier", "L",
            "--directory", "docs/concord/001_统一签章Java调用_L",
            check=False,
        )
        self.assertNotEqual(0, bad_seq.returncode)
        self.assertIn("four-digit-seq", bad_seq.stderr)

        english_slug = self.run_cli(
            "state", "requirement", "add", self.state_path,
            "--expected-revision", "1", "--name", "Unified signature Java",
            "--tier", "L",
            "--directory", "docs/concord/0001_unified_signature_java_L",
            check=False,
        )
        self.assertNotEqual(0, english_slug.returncode)
        self.assertIn("Chinese display names", english_slug.stderr)

    def test_requirement_tier_can_localize_legacy_unclassified_name(self):
        self.run_cli("state", "init", self.state_path)
        from runtime.concord_runtime import state

        current = state.load_state(self.state_path)
        item = state.new_requirement(
            "Unified signature Java",
            "UNCLASSIFIED",
            "docs/concord/0001_unified_signature_java_UNCLASSIFIED",
            language="en",
        )
        current["requirements"].append(item)
        current["focus_requirement"] = item["guid"]
        state.write_state(self.state_path, current, expected_revision=1)

        classified = json.loads(
            self.run_cli(
                "state", "requirement", "tier", self.state_path, item["guid"],
                "--expected-revision", "2", "--tier", "L",
                "--name", "统一签章Java调用",
                "--directory", "docs/concord/0001_统一签章Java调用_L",
            ).stdout
        )
        self.assertEqual("统一签章Java调用", classified["requirements"][0]["name"])
        self.assertEqual("docs/concord/0001_统一签章Java调用_L", classified["requirements"][0]["directory"])

    def test_english_config_allows_english_requirement_directory(self):
        self.run_cli("state", "init", self.state_path)
        config_path = self.state_path.parent / "config.json"
        config_path.write_text(
            json.dumps({"version": 1, "language": "en"}),
            encoding="utf-8",
        )

        registered = json.loads(
            self.run_cli(
                "state", "requirement", "add", self.state_path,
                "--expected-revision", "1", "--name", "Unified signature Java",
                "--tier", "L",
                "--directory", "docs/concord/0001_unified_signature_java_L",
            ).stdout
        )
        self.assertEqual("0001", registered["requirements"][0]["seq"])

    def test_assurance_commands_decide_and_set_requirement_assurance(self):
        self.run_cli("state", "init", self.state_path)
        registered = json.loads(
            self.run_cli(
                "state", "requirement", "add", self.state_path,
                "--expected-revision", "1", "--name", "批量导入",
                "--tier", "S",
                "--directory", "docs/concord/0001_批量导入_S",
            ).stdout
        )
        item = registered["requirements"][0]
        context_path = Path(self.tmp.name) / "assurance-context.json"
        context_path.write_text(
            json.dumps(
                {
                    "configured_mode": "auto",
                    "requested_mode": "light",
                    "requirement_text": "批量迁移用户数据",
                    "affected_paths": ["migrations/users.py"],
                    "keywords": ["迁移"],
                }
            ),
            encoding="utf-8",
        )

        decided = json.loads(
            self.run_cli(
                "state", "assurance", "decide", self.state_path, item["guid"],
                "--expected-revision", "2", "--input", context_path,
            ).stdout
        )
        self.assertEqual("strict", decided["requirements"][0]["assurance"]["mode"])

        updated = json.loads(
            self.run_cli(
                "state", "assurance", "set", self.state_path, item["guid"],
                "--expected-revision", "3", "--mode", "light",
                "--source", "user", "--reason", "用户确认低风险轻量处理",
            ).stdout
        )
        self.assertEqual("light", updated["requirements"][0]["assurance"]["mode"])

    def test_maintenance_commands_manage_backlog_and_batches(self):
        self.run_cli("state", "init", self.state_path)
        registered = json.loads(
            self.run_cli(
                "state", "requirement", "add", self.state_path,
                "--expected-revision", "1", "--name", "订单清理",
                "--tier", "M",
                "--directory", "docs/concord/0001_订单清理_M",
            ).stdout
        )
        item = registered["requirements"][0]
        boundary_path = Path(self.tmp.name) / "boundary.json"
        boundary_path.write_text(
            json.dumps(
                {
                    "include": ["订单模块低风险清理"],
                    "exclude": ["支付流程"],
                    "stop_condition": "backlog 清空或用户停止",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        backlog_path = Path(self.tmp.name) / "item.json"
        backlog_path.write_text(
            json.dumps(
                {
                    "id": "item-001",
                    "type": "cleanup",
                    "severity": "low",
                    "risk": "low",
                    "source": "planner",
                    "summary": "删除未使用 helper",
                    "affected_files": ["src/orders/helper.ts"],
                    "requires_test": False,
                    "suggested_action": "删除未引用代码",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        initialized = json.loads(
            self.run_cli(
                "state", "maintenance", "init", self.state_path, item["guid"],
                "--expected-revision", "2", "--input", boundary_path,
            ).stdout
        )
        added = json.loads(
            self.run_cli(
                "state", "maintenance", "item", "add", self.state_path, item["guid"],
                "--expected-revision", str(initialized["revision"]), "--input", backlog_path,
            ).stdout
        )
        frozen = json.loads(
            self.run_cli(
                "state", "maintenance", "batch", "freeze", self.state_path, item["guid"],
                "--expected-revision", str(added["revision"]),
                "--batch-id", "B1", "--item", "item-001", "--reason", "第一批",
            ).stdout
        )

        maintenance = frozen["requirements"][0]["maintenance"]
        self.assertEqual("maintenance_package", frozen["requirements"][0]["workflow_type"])
        self.assertEqual("batched", maintenance["backlog"][0]["status"])
        self.assertEqual("B1", maintenance["batches"][0]["id"])

    def test_maintenance_discover_propose_and_split_commands(self):
        project_root = Path(self.tmp.name)
        source_dir = project_root / "src" / "orders"
        source_dir.mkdir(parents=True)
        (source_dir / "service.py").write_text("# TODO: simplify order branch\n", encoding="utf-8")
        self.run_cli("state", "init", self.state_path)
        registered = json.loads(
            self.run_cli(
                "state", "requirement", "add", self.state_path,
                "--expected-revision", "1", "--name", "订单清理",
                "--tier", "M",
                "--directory", "docs/concord/0001_订单清理_M",
            ).stdout
        )
        item = registered["requirements"][0]
        boundary_path = project_root / "boundary.json"
        boundary_path.write_text(
            json.dumps({"include": ["src/orders"], "exclude": [], "stop_condition": "用户停止"}),
            encoding="utf-8",
        )
        initialized = json.loads(
            self.run_cli(
                "state", "maintenance", "init", self.state_path, item["guid"],
                "--expected-revision", "2", "--input", boundary_path,
            ).stdout
        )

        discovered = json.loads(
            self.run_cli(
                "state", "maintenance", "discover", self.state_path, item["guid"],
                "--expected-revision", str(initialized["revision"]),
                "--project-root", project_root,
            ).stdout
        )
        proposal = json.loads(
            self.run_cli(
                "state", "maintenance", "batch", "propose", self.state_path, item["guid"],
                "--max-items", "2",
            ).stdout
        )
        split = json.loads(
            self.run_cli(
                "state", "maintenance", "item", "split", self.state_path, item["guid"], "item-001",
                "--expected-revision", str(discovered["revision"]),
                "--name", "订单清理后续", "--tier", "S",
                "--directory", "docs/concord/0002_订单清理后续_S",
            ).stdout
        )

        self.assertEqual("item-001", discovered["requirements"][0]["maintenance"]["backlog"][0]["id"])
        self.assertEqual(["item-001"], proposal["items"])
        self.assertEqual("split", split["requirements"][0]["maintenance"]["backlog"][0]["status"])

    def test_pending_event_and_lock_commands_round_trip(self):
        self.run_cli("state", "init", self.state_path)
        from runtime.concord_runtime import state

        current = state.load_state(self.state_path)
        item = state.new_requirement("Demo", "S", "docs/concord/0001_Demo_S", language="en")
        current["requirements"].append(item)
        current["focus_requirement"] = item["guid"]
        state.write_state(self.state_path, current, expected_revision=1)

        pending = json.loads(
            self.run_cli(
                "state", "pending", "set", self.state_path, item["guid"],
                "--expected-revision", "2", "--type", "decision",
                "--decision-point", "DP1", "--question", "Continue?",
            ).stdout
        )
        self.assertEqual("DP1", pending["requirements"][0]["pending"]["decision_point"])

        cleared = json.loads(
            self.run_cli(
                "state", "pending", "clear", self.state_path, item["guid"],
                "--expected-revision", "3",
            ).stdout
        )
        self.assertIsNone(cleared["requirements"][0]["pending"])

        event = json.loads(
            self.run_cli(
                "state", "event", "append", self.state_path, item["guid"],
                "--expected-revision", "4", "--actor", "planner",
                "--action", "drafted", "--summary", "Drafted requirement",
                "--artifact", "docs/concord/demo.md",
            ).stdout
        )
        self.assertEqual("drafted", event["events"][-1]["action"])

        locked = json.loads(
            self.run_cli(
                "state", "lock", "acquire", self.state_path, item["guid"],
                "--expected-revision", "5", "--owner", "main", "--role", "planner",
                "--command", "draft",
            ).stdout
        )
        operation_id = locked["operation_lock"]["id"]
        released = json.loads(
            self.run_cli(
                "state", "lock", "release", self.state_path, operation_id,
                "--expected-revision", "6",
            ).stdout
        )
        self.assertIsNone(released["operation_lock"])

        rollback_pending = json.loads(
            self.run_cli(
                "state", "pending", "set", self.state_path, item["guid"],
                "--expected-revision", "7", "--type", "rollback",
                "--from-phase", "IMPLEMENTING", "--to-phase", "READY_TO_IMPLEMENT",
                "--reason", "Plan changed",
            ).stdout
        )
        self.assertEqual("IMPLEMENTING", rollback_pending["requirements"][0]["pending"]["from"])

        recovered_help = self.run_cli("state", "lock", "recover", "--help")
        self.assertIn("--reason", recovered_help.stdout)

    def test_git_commit_proposal_record_and_skip_commands(self):
        self.run_cli("state", "init", self.state_path)
        from runtime.concord_runtime import state

        current = state.load_state(self.state_path)
        item = state.new_requirement("Demo", "M", "docs/concord/0001_Demo_M", language="en")
        item["phase"] = "CODE_REVIEW"
        current["requirements"].append(item)
        current["focus_requirement"] = item["guid"]
        state.write_state(self.state_path, current, expected_revision=1)
        proposal_path = Path(self.tmp.name) / "proposal.json"
        proposal_path.write_text(
            json.dumps(
                {
                    "language": "en",
                    "message": "fix: preserve review state",
                    "files": [{"path": "runtime/state.py", "status": "M"}],
                    "diff_fingerprint": "b" * 64,
                    "generated_at": "2026-07-24T12:00:00+08:00",
                    "question": "Commit these files?",
                }
            ),
            encoding="utf-8",
        )
        review_path = Path(self.tmp.name) / "review-result.json"
        review_path.write_text(
            json.dumps({
                "kind": "pass",
                "completed_reviewers": ["reviewer-1"],
                "findings": [],
            }),
            encoding="utf-8",
        )

        reviewed = json.loads(
            self.run_cli(
                "state", "review", "record", self.state_path, item["guid"],
                "--expected-revision", "2", "--input", review_path,
                "--expected-reviewer", "reviewer-1",
                "--diff-fingerprint", "b" * 64,
            ).stdout
        )
        self.assertEqual("pass", reviewed["requirements"][0]["review_gate"]["status"])

        proposed = json.loads(
            self.run_cli(
                "state", "commit", "propose", self.state_path, item["guid"],
                "--expected-revision", "3", "--input", proposal_path,
            ).stdout
        )
        self.assertEqual("git_commit", proposed["requirements"][0]["pending"]["type"])

        recorded = json.loads(
            self.run_cli(
                "state", "commit", "record", self.state_path, item["guid"],
                "--expected-revision", "4", "--commit-hash", "2" * 40,
            ).stdout
        )
        self.assertEqual("git-commit-recorded", recorded["events"][-1]["action"])
        self.assertEqual("COMPLETED", recorded["requirements"][0]["phase"])

        current = state.load_state(self.state_path)
        skipped_item = state.new_requirement(
            "Skip Demo", "M", "docs/concord/0002_Skip_Demo_M", language="en"
        )
        skipped_item["phase"] = "CODE_REVIEW"
        current["requirements"].append(skipped_item)
        current["focus_requirement"] = skipped_item["guid"]
        state.write_state(self.state_path, current, expected_revision=5)

        self.run_cli(
            "state", "review", "record", self.state_path, skipped_item["guid"],
            "--expected-revision", "6", "--input", review_path,
            "--expected-reviewer", "reviewer-1",
            "--diff-fingerprint", "b" * 64,
        )

        json.loads(
            self.run_cli(
                "state", "commit", "propose", self.state_path, skipped_item["guid"],
                "--expected-revision", "7", "--input", proposal_path,
            ).stdout
        )
        skipped = json.loads(
            self.run_cli(
                "state", "commit", "skip", self.state_path, skipped_item["guid"],
                "--expected-revision", "8", "--reason", "Not now",
            ).stdout
        )
        self.assertIsNone(skipped["requirements"][1]["pending"])
        self.assertEqual("COMPLETED", skipped["requirements"][1]["phase"])

        git_help = self.run_cli("git", "--help")
        self.assertIn("inspect", git_help.stdout)
        self.assertIn("execute", git_help.stdout)

    def test_review_aggregate_command_merges_parallel_results(self):
        input_path = Path(self.tmp.name) / "reviews.json"
        input_path.write_text(
            json.dumps(
                [
                    {
                        "reviewer": "review-a",
                        "status": "completed",
                        "attempt": 1,
                        "findings": [
                            {
                                "severity": "major",
                                "title": "Unsafe fallback",
                                "body": "Fallback loses state",
                                "file": "runtime/state.py",
                                "line": 10,
                            }
                        ],
                    },
                    {
                        "reviewer": "review-b",
                        "status": "completed",
                        "attempt": 1,
                        "findings": [],
                    },
                ]
            ),
            encoding="utf-8",
        )

        payload = json.loads(
            self.run_cli(
                "review", "aggregate", "--input", input_path,
                "--expected-reviewer", "review-a",
                "--expected-reviewer", "review-b",
            ).stdout
        )

        self.assertEqual("blocked", payload["kind"])
        self.assertEqual(["review-a"], payload["findings"][0]["sources"])

    def test_config_read_migrates_legacy_links_and_write_splits_scopes(self):
        root = Path(self.tmp.name)
        concord = root / ".concord"
        concord.mkdir(exist_ok=True)
        (concord / "config.json").write_text(
            json.dumps({"version": 1, "language": "cn"}), encoding="utf-8"
        )
        (concord / "links.local.json").write_text(
            json.dumps({"version": 1, "links": {"api": {"path": "C:/work/api"}}}),
            encoding="utf-8",
        )

        loaded = json.loads(self.run_cli("config", "read", root).stdout)
        self.assertEqual("C:/work/api", loaded["links"]["api"]["path"])

        payload = root / "update.json"
        payload.write_text(
            json.dumps(
                {
                    "version": 1,
                    "language": "en",
                    "assurance": {"mode": "auto"},
                    "workspace_root": "D:/work",
                    "links": loaded["links"],
                }
            ),
            encoding="utf-8",
        )
        self.run_cli("config", "write", root, "--input", payload)
        shared = json.loads((concord / "config.json").read_text(encoding="utf-8"))
        local = json.loads((concord / "config.local.json").read_text(encoding="utf-8"))
        self.assertEqual({"version": 1, "language": "en", "assurance": {"mode": "auto"}}, shared)
        self.assertEqual("D:/work", local["workspace_root"])


if __name__ == "__main__":
    unittest.main()
