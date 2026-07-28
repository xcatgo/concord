import importlib.util
import json
import multiprocessing
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
STATE_RUNTIME = ROOT / "runtime" / "concord_runtime" / "state.py"


def load_state_runtime():
    spec = importlib.util.spec_from_file_location("concord_runtime.state", STATE_RUNTIME)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cas_writer(state_path, ready_path, go_path, result_path):
    runtime = load_state_runtime()
    loaded = runtime.load_state(state_path)
    Path(ready_path).write_text("ready", encoding="utf-8")
    deadline = time.time() + 10
    while not Path(go_path).exists() and time.time() < deadline:
        time.sleep(0.01)
    try:
        runtime.write_state(state_path, loaded, expected_revision=loaded["revision"])
        outcome = "ok"
    except ValueError as exc:
        outcome = str(exc)
    Path(result_path).write_text(outcome, encoding="utf-8")


class ConcordStateRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".concord").mkdir()
        self.state_path = self.root / ".concord" / "state.md"
        self.runtime = load_state_runtime()

    def tearDown(self):
        self.tmp.cleanup()

    def _write_requirement(self, tier="L"):
        state = self.runtime.initial_state()
        requirement = self.runtime.new_requirement(
            "Demo", tier, f"docs/concord/0001_Demo_{tier}", language="en"
        )
        state["requirements"].append(requirement)
        state["focus_requirement"] = requirement["guid"]
        written = self.runtime.write_state(self.state_path, state, expected_revision=0)
        return requirement["guid"], written

    def test_state_md_round_trip_has_yaml_frontmatter_and_readable_body(self):
        state = self.runtime.initial_state()

        written = self.runtime.write_state(self.state_path, state, expected_revision=0)
        text = self.state_path.read_text(encoding="utf-8")

        self.assertTrue(text.startswith("---\nversion: 2\nrevision: 1\n"))
        self.assertIn("# Concord State", text)
        self.assertIn("## Current Focus", text)
        self.assertEqual(written, self.runtime.load_state(self.state_path))

    def test_requirement_yaml_uses_conventional_inline_list_mapping(self):
        self._write_requirement("L")
        text = self.state_path.read_text(encoding="utf-8")

        self.assertIn("requirements:\n  - guid:", text)
        self.assertEqual("Demo", self.runtime.load_state(self.state_path)["requirements"][0]["name"])
        self.assertIsNone(self.runtime.load_state(self.state_path)["requirements"][0]["assurance"])

    def test_write_state_creates_requirement_root_document(self):
        guid, written = self._write_requirement("S")
        requirement = written["requirements"][0]

        root_doc = self.root / requirement["directory"] / "Demo.md"
        text = root_doc.read_text(encoding="utf-8")

        self.assertEqual(guid, requirement["guid"])
        self.assertIn("<!-- concord-root-document: generated -->", text)
        self.assertIn("# Demo", text)
        self.assertIn("## 目录", text)
        self.assertIn("## 3. 文档索引", text)
        self.assertIn("## 4. 流转日志", text)

    def test_next_requirement_seq_starts_at_zero_and_increments(self):
        state = self.runtime.initial_state()

        self.assertEqual("0000", self.runtime.next_requirement_seq(state))

        first = self.runtime.new_requirement(
            "Demo", "S", "docs/concord/0000_Demo_S", language="en"
        )
        second = self.runtime.new_requirement(
            "Demo 2", "S", "docs/concord/0003_Demo_2_S", language="en"
        )
        state["requirements"].extend([first, second])

        self.assertEqual("0004", self.runtime.next_requirement_seq(state))

    def test_assurance_round_trip_and_next_action_projection(self):
        guid, written = self._write_requirement("S")
        written["requirements"][0]["assurance"] = {
            "mode": "strict",
            "source": "auto",
            "reason": "涉及权限",
        }
        saved = self.runtime.write_state(self.state_path, written, expected_revision=1)

        loaded = self.runtime.load_state(self.state_path)
        action = self.runtime.next_action(loaded)
        text = self.state_path.read_text(encoding="utf-8")

        self.assertEqual(saved["requirements"][0]["assurance"], loaded["requirements"][0]["assurance"])
        self.assertEqual(loaded["requirements"][0]["assurance"], action["assurance"])
        self.assertIn("Assurance", text)
        self.assertIn("strict", text)

    def test_maintenance_work_package_round_trip_and_rendering(self):
        guid, written = self._write_requirement("M")

        updated = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=1,
            boundary={
                "include": ["订单模块低风险清理"],
                "exclude": ["支付流程", "数据迁移"],
                "stop_condition": "backlog 清空或用户决定停止",
            },
        )
        item = updated["requirements"][0]

        self.assertEqual("maintenance_package", item["workflow_type"])
        self.assertEqual([], item["maintenance"]["backlog"])
        self.assertEqual([], item["maintenance"]["batches"])

        loaded = self.runtime.load_state(self.state_path)
        text = self.state_path.read_text(encoding="utf-8")
        self.assertEqual("maintenance_package", loaded["requirements"][0]["workflow_type"])
        self.assertIn("Workflow Type", text)
        self.assertIn("maintenance_package", text)

    def test_maintenance_items_and_batches_are_structured(self):
        guid, _ = self._write_requirement("M")
        current = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=1,
            boundary={
                "include": ["订单模块"],
                "exclude": ["支付流程"],
                "stop_condition": "用户停止",
            },
        )
        added = self.runtime.add_maintenance_item(
            self.state_path,
            guid,
            expected_revision=current["revision"],
            item={
                "id": "item-001",
                "type": "bug",
                "severity": "low",
                "risk": "low",
                "source": "planner",
                "summary": "订单列表空状态文案不一致",
                "affected_files": ["src/orders/list.ts"],
                "requires_test": True,
                "suggested_action": "修正文案并补测试",
            },
        )
        frozen = self.runtime.freeze_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=added["revision"],
            batch_id="B1",
            items=["item-001"],
            reason="同属订单列表低风险修复",
        )

        maintenance = frozen["requirements"][0]["maintenance"]
        self.assertEqual("batched", maintenance["backlog"][0]["status"])
        self.assertEqual("B1", maintenance["batches"][0]["id"])
        self.assertTrue(maintenance["batches"][0]["frozen"])

        with self.assertRaisesRegex(ValueError, "frozen batch"):
            self.runtime.freeze_maintenance_batch(
                self.state_path,
                guid,
                expected_revision=frozen["revision"],
                batch_id="B1",
                items=["item-001"],
                reason="try to rewrite",
            )

    def test_maintenance_pending_decision_points_are_valid(self):
        guid, _ = self._write_requirement("M")

        pending = self.runtime.set_pending(
            self.state_path,
            guid,
            expected_revision=1,
            pending={
                "type": "decision",
                "decision_point": "BATCH_FREEZE",
                "question": "确认冻结第一批？",
            },
        )
        self.assertEqual("BATCH_FREEZE", pending["requirements"][0]["pending"]["decision_point"])

        cleared = self.runtime.clear_pending(
            self.state_path,
            guid,
            expected_revision=pending["revision"],
        )
        completed = self.runtime.set_pending(
            self.state_path,
            guid,
            expected_revision=cleared["revision"],
            pending={
                "type": "decision",
                "decision_point": "MAINTENANCE_COMPLETE_OR_CONTINUE",
                "question": "继续下一批还是总结？",
            },
        )
        self.assertEqual(
            "MAINTENANCE_COMPLETE_OR_CONTINUE",
            completed["requirements"][0]["pending"]["decision_point"],
        )

    def test_maintenance_validation_rejects_batch_item_status_drift(self):
        guid, _ = self._write_requirement("M")
        initialized = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=1,
            boundary={"include": ["订单模块"], "exclude": [], "stop_condition": "用户停止"},
        )
        added = self.runtime.add_maintenance_item(
            self.state_path,
            guid,
            expected_revision=initialized["revision"],
            item={
                "id": "item-001",
                "type": "bug",
                "severity": "low",
                "risk": "low",
                "source": "planner",
                "summary": "空状态文案不一致",
                "affected_files": [],
                "requires_test": True,
                "suggested_action": "修复并验证",
            },
        )
        frozen = self.runtime.freeze_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=added["revision"],
            batch_id="B1",
            items=["item-001"],
            reason="第一批",
        )

        with self.assertRaisesRegex(ValueError, "active frozen batch"):
            self.runtime.update_maintenance_item(
                self.state_path,
                guid,
                expected_revision=frozen["revision"],
                item_id="item-001",
                status="open",
            )

        broken = self.runtime.load_state(self.state_path)
        broken["requirements"][0]["maintenance"]["batches"][0]["items"].append("item-001")
        with self.assertRaisesRegex(ValueError, "duplicate maintenance batch item"):
            self.runtime.validate_state(broken)

    def test_maintenance_next_action_waits_for_batch_freeze_then_spawns_implementer(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "READY_TO_IMPLEMENT"
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        initialized = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=2,
            boundary={"include": ["订单模块"], "exclude": ["支付流程"], "stop_condition": "用户停止"},
        )
        added = self.runtime.add_maintenance_item(
            self.state_path,
            guid,
            expected_revision=initialized["revision"],
            item={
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
        )

        action = self.runtime.next_action(added)
        self.assertEqual("wait_user", action["kind"])
        self.assertEqual("BATCH_FREEZE", action["decision_point"])
        self.assertEqual(["item-001"], action["open_items"])

        frozen = self.runtime.freeze_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=added["revision"],
            batch_id="B1",
            items=["item-001"],
            reason="第一批低风险清理",
        )
        action = self.runtime.next_action(frozen)

        self.assertEqual("spawn", action["kind"])
        self.assertEqual("implementer", action["role"])
        self.assertEqual("B1", action["batch"]["id"])

    def test_maintenance_batch_completion_moves_items_done_and_waits_for_next_batch(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "CODE_REVIEW"
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        initialized = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=2,
            boundary={"include": ["订单模块"], "exclude": [], "stop_condition": "用户停止"},
        )
        added = self.runtime.add_maintenance_item(
            self.state_path,
            guid,
            expected_revision=initialized["revision"],
            item={
                "id": "item-001",
                "type": "bug",
                "severity": "low",
                "risk": "low",
                "source": "planner",
                "summary": "空状态文案不一致",
                "affected_files": [],
                "requires_test": True,
                "suggested_action": "修复并验证",
            },
        )
        frozen = self.runtime.freeze_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=added["revision"],
            batch_id="B1",
            items=["item-001"],
            reason="第一批",
        )
        completed = self.runtime.complete_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=frozen["revision"],
            batch_id="B1",
            summary="B1 已验证并审核",
        )

        requirement = completed["requirements"][0]
        self.assertEqual("done", requirement["maintenance"]["backlog"][0]["status"])
        self.assertEqual("done", requirement["maintenance"]["batches"][0]["status"])
        self.assertEqual("READY_TO_IMPLEMENT", requirement["phase"])
        action = self.runtime.next_action(completed)
        self.assertEqual("wait_user", action["kind"])
        self.assertEqual("MAINTENANCE_COMPLETE_OR_CONTINUE", action["decision_point"])

    def test_maintenance_completion_prompts_next_batch_when_open_items_remain(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "CODE_REVIEW"
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        current = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=2,
            boundary={"include": ["订单模块"], "exclude": [], "stop_condition": "用户停止"},
        )
        for index in (1, 2):
            current = self.runtime.add_maintenance_item(
                self.state_path,
                guid,
                expected_revision=current["revision"],
                item={
                    "id": f"item-{index:03d}",
                    "type": "cleanup",
                    "severity": "low",
                    "risk": "low",
                    "source": "planner",
                    "summary": f"清理项 {index}",
                    "affected_files": [f"src/orders/file{index}.py"],
                    "requires_test": False,
                    "suggested_action": "清理并验证",
                },
            )
        frozen = self.runtime.freeze_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=current["revision"],
            batch_id="B1",
            items=["item-001"],
            reason="第一批",
        )
        completed = self.runtime.complete_maintenance_batch(
            self.state_path,
            guid,
            expected_revision=frozen["revision"],
            batch_id="B1",
            summary="B1 完成",
        )

        action = self.runtime.next_action(completed)
        self.assertEqual("BATCH_FREEZE", action["decision_point"])
        self.assertEqual(["item-002"], action["proposed_batch"]["items"])

    def test_maintenance_discovery_scans_markers_into_backlog(self):
        source_dir = self.root / "src" / "orders"
        source_dir.mkdir(parents=True)
        (source_dir / "service.py").write_text(
            "# TODO: remove duplicated order total branch\n"
            "def calculate():\n"
            "    pass  # FIXME: empty orders skip currency validation\n",
            encoding="utf-8",
        )
        guid, _ = self._write_requirement("M")
        initialized = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=1,
            boundary={"include": ["src/orders"], "exclude": [], "stop_condition": "用户停止"},
        )

        discovered = self.runtime.discover_maintenance_items(
            self.state_path,
            guid,
            expected_revision=initialized["revision"],
            project_root=self.root,
        )

        backlog = discovered["requirements"][0]["maintenance"]["backlog"]
        self.assertEqual(["item-001", "item-002"], [item["id"] for item in backlog])
        self.assertEqual(["src/orders/service.py"], backlog[0]["affected_files"])
        self.assertIn("TODO", backlog[0]["summary"])
        self.assertTrue(backlog[1]["requires_test"])

        repeated = self.runtime.discover_maintenance_items(
            self.state_path,
            guid,
            expected_revision=discovered["revision"],
            project_root=self.root,
        )
        self.assertEqual(2, len(repeated["requirements"][0]["maintenance"]["backlog"]))

        (source_dir / "service.py").write_text(
            "\n# TODO: remove duplicated order total branch\n"
            "def calculate():\n"
            "    pass  # FIXME: empty orders skip currency validation\n",
            encoding="utf-8",
        )
        shifted = self.runtime.discover_maintenance_items(
            self.state_path,
            guid,
            expected_revision=repeated["revision"],
            project_root=self.root,
        )
        self.assertEqual(2, len(shifted["requirements"][0]["maintenance"]["backlog"]))

    def test_maintenance_batch_proposal_groups_open_low_risk_items(self):
        guid, _ = self._write_requirement("M")
        current = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=1,
            boundary={"include": ["src/orders"], "exclude": [], "stop_condition": "用户停止"},
        )
        for index, risk in enumerate(("low", "medium", "high"), start=1):
            current = self.runtime.add_maintenance_item(
                self.state_path,
                guid,
                expected_revision=current["revision"],
                item={
                    "id": f"item-{index:03d}",
                    "type": "bug",
                    "severity": "medium",
                    "risk": risk,
                    "source": "planner",
                    "summary": f"问题 {index}",
                    "affected_files": [f"src/orders/file{index}.py"],
                    "requires_test": True,
                    "suggested_action": "修复并验证",
                },
            )

        proposal = self.runtime.propose_maintenance_batch(current, guid, max_items=2)
        self.assertEqual("B1", proposal["batch_id"])
        self.assertEqual(["item-001", "item-002"], proposal["items"])
        self.assertEqual(["item-003"], proposal["excluded_items"])

        current["requirements"][0]["phase"] = "READY_TO_IMPLEMENT"
        action = self.runtime.next_action(current)
        self.assertEqual(proposal["items"], action["proposed_batch"]["items"])

    def test_maintenance_split_item_creates_linked_requirement(self):
        guid, _ = self._write_requirement("M")
        current = self.runtime.init_maintenance(
            self.state_path,
            guid,
            expected_revision=1,
            boundary={"include": ["src/orders"], "exclude": [], "stop_condition": "用户停止"},
        )
        added = self.runtime.add_maintenance_item(
            self.state_path,
            guid,
            expected_revision=current["revision"],
            item={
                "id": "item-001",
                "type": "bug",
                "severity": "high",
                "risk": "high",
                "source": "planner",
                "summary": "订单权限校验错误",
                "affected_files": ["src/orders/auth.py"],
                "requires_test": True,
                "suggested_action": "拆成独立高保障需求",
            },
        )

        split = self.runtime.split_maintenance_item(
            self.state_path,
            guid,
            expected_revision=added["revision"],
            item_id="item-001",
            name="订单权限校验修复",
            tier="M",
            directory="docs/concord/0002_订单权限校验修复_M",
        )

        original, created = split["requirements"]
        self.assertEqual("split", original["maintenance"]["backlog"][0]["status"])
        self.assertEqual(created["guid"], original["maintenance"]["backlog"][0]["linked_requirement"])
        self.assertEqual("订单权限校验修复", created["name"])
        self.assertEqual(created["guid"], split["focus_requirement"])

    def test_requirement_directory_rejects_absolute_and_parent_escape(self):
        state = self.runtime.initial_state()
        for directory in ("../outside", "C:/tmp/outside", "docs/other/0001_Demo_S"):
            with self.subTest(directory=directory):
                with self.assertRaisesRegex(ValueError, "requirement directory"):
                    self.runtime.new_requirement("Demo", "S", directory, language="en")

    def test_requirement_directory_requires_four_digit_seq_and_matching_tier(self):
        with self.assertRaisesRegex(ValueError, "four-digit-seq"):
            self.runtime.new_requirement("统一签章Java调用", "L", "docs/concord/001_统一签章Java调用_L")
        with self.assertRaisesRegex(ValueError, "directory tier"):
            self.runtime.new_requirement("统一签章Java调用", "L", "docs/concord/0001_统一签章Java调用_M")

    def test_cn_requirement_directory_rejects_plain_english_slug(self):
        with self.assertRaisesRegex(ValueError, "Chinese display names"):
            self.runtime.new_requirement(
                "Unified signature Java",
                "L",
                "docs/concord/0001_unified_signature_java_L",
            )
        item = self.runtime.new_requirement(
            "统一签章Java调用",
            "L",
            "docs/concord/0001_统一签章Java调用_L",
            language="cn",
        )
        self.assertEqual("0001", item["seq"])

    def test_validation_rejects_directory_seq_or_tier_drift(self):
        item = self.runtime.new_requirement("统一签章Java调用", "L", "docs/concord/0001_统一签章Java调用_L")
        state = self.runtime.initial_state()
        state["requirements"].append({**item, "directory": "docs/concord/9999_统一签章Java调用_L"})
        state["focus_requirement"] = item["guid"]
        with self.assertRaisesRegex(ValueError, "directory seq"):
            self.runtime.validate_state(state)

        state["requirements"][0]["directory"] = "docs/concord/0001_统一签章Java调用_M"
        with self.assertRaisesRegex(ValueError, "directory tier"):
            self.runtime.validate_state(state)

    def test_record_git_commit_appends_summary_commit_without_file_list(self):
        guid, written = self._write_requirement("M")
        requirement = written["requirements"][0]
        requirement["phase"] = "CODE_REVIEW"
        requirement["review_gate"] = {
            "status": "pass",
            "expected_reviewers": ["reviewer-a"],
            "completed_reviewers": ["reviewer-a"],
            "diff_fingerprint": "a" * 64,
            "reviewed_at": "2026-07-24T10:00:00+08:00",
        }
        requirement["pending"] = {
            "type": "git_commit",
            "language": "cn",
            "message": "fix: 修复订单空状态",
            "files": [{"path": "src/orders/service.py", "status": "M"}],
            "diff_fingerprint": "a" * 64,
            "generated_at": "2026-07-24T10:01:00+08:00",
            "question": "确认提交？",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)

        recorded = self.runtime.record_git_commit(
            self.state_path,
            guid,
            expected_revision=2,
            commit_hash="b" * 40,
        )

        summary_path = self.root / requirement["directory"] / "04总结" / "00需求总结.md"
        summary = summary_path.read_text(encoding="utf-8")
        self.assertEqual("COMPLETED", recorded["requirements"][0]["phase"])
        self.assertIn("## 目录", summary)
        self.assertIn("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", summary)
        self.assertIn("fix: 修复订单空状态", summary)
        self.assertNotIn("src/orders/service.py", summary)

    def test_record_git_commit_revision_conflict_does_not_write_summary(self):
        guid, written = self._write_requirement("M")
        requirement = written["requirements"][0]
        requirement["phase"] = "CODE_REVIEW"
        requirement["review_gate"] = {
            "status": "pass",
            "expected_reviewers": ["reviewer-a"],
            "completed_reviewers": ["reviewer-a"],
            "diff_fingerprint": "a" * 64,
            "reviewed_at": "2026-07-24T10:00:00+08:00",
        }
        requirement["pending"] = {
            "type": "git_commit",
            "language": "cn",
            "message": "fix: 修复订单空状态",
            "files": [{"path": "src/orders/service.py", "status": "M"}],
            "diff_fingerprint": "a" * 64,
            "generated_at": "2026-07-24T10:01:00+08:00",
            "question": "确认提交？",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        summary_path = self.root / requirement["directory"] / "04总结" / "00需求总结.md"

        with self.assertRaisesRegex(ValueError, "revision conflict"):
            self.runtime.record_git_commit(
                self.state_path,
                guid,
                expected_revision=1,
                commit_hash="b" * 40,
            )
        self.assertFalse(summary_path.exists())

    def test_validation_rejects_invalid_assurance(self):
        invalid_values = [
            {"mode": "auto", "source": "auto", "reason": "not concrete"},
            {"mode": "strict", "source": "planner", "reason": "bad source"},
            {"mode": "light", "source": "user", "reason": ""},
            {"mode": "light", "source": "user", "reason": "ok", "extra": True},
            "strict",
        ]
        for assurance in invalid_values:
            with self.subTest(assurance=assurance):
                state = self.runtime.initial_state()
                item = self.runtime.new_requirement("Demo", "S", "docs/concord/0001_Demo_S", language="en")
                item["assurance"] = assurance
                state["requirements"].append(item)
                state["focus_requirement"] = item["guid"]
                with self.assertRaises(ValueError):
                    self.runtime.validate_state(state)

    def test_transition_rejects_revision_conflict(self):
        guid, _ = self._write_requirement("S")

        with self.assertRaisesRegex(ValueError, "revision conflict"):
            self.runtime.transition(self.state_path, guid, "READY_TO_IMPLEMENT", expected_revision=0)

    def test_cross_process_writers_use_atomic_revision_compare_and_swap(self):
        self.runtime.write_state(self.state_path, self.runtime.initial_state(), expected_revision=0)
        go = self.root / "go"
        processes = []
        results = []
        for index in range(2):
            ready = self.root / f"ready-{index}"
            result = self.root / f"result-{index}"
            process = multiprocessing.Process(
                target=cas_writer,
                args=(self.state_path, ready, go, result),
            )
            process.start()
            processes.append((process, ready))
            results.append(result)
        deadline = time.time() + 10
        while not all(ready.exists() for _, ready in processes) and time.time() < deadline:
            time.sleep(0.01)
        self.assertTrue(all(ready.exists() for _, ready in processes))
        go.write_text("go", encoding="utf-8")
        for process, _ in processes:
            process.join(10)
            self.assertFalse(process.is_alive())

        outcomes = [path.read_text(encoding="utf-8") for path in results]
        self.assertEqual(1, outcomes.count("ok"))
        self.assertEqual(1, sum("revision conflict" in outcome for outcome in outcomes))

    def test_transition_rejects_illegal_tier_jump(self):
        guid, _ = self._write_requirement("S")

        with self.assertRaisesRegex(ValueError, "illegal transition"):
            self.runtime.transition(self.state_path, guid, "TECHNICAL_PLAN", expected_revision=1)

    def test_lock_prevents_duplicate_operation_and_can_be_released(self):
        guid, _ = self._write_requirement("L")
        locked = self.runtime.acquire_lock(
            self.state_path,
            expected_revision=1,
            owner="main-session",
            role="planner",
            guid=guid,
            command="initial requirement",
            ttl_seconds=300,
        )

        self.assertEqual("planner", locked["operation_lock"]["role"])
        with self.assertRaisesRegex(ValueError, "operation lock"):
            self.runtime.acquire_lock(
                self.state_path,
                expected_revision=2,
                owner="other-session",
                role="planner",
                guid=guid,
                command="duplicate",
            )

        released = self.runtime.release_lock(
            self.state_path,
            expected_revision=2,
            operation_id=locked["operation_lock"]["id"],
        )
        self.assertIsNone(released["operation_lock"])

    def test_active_operation_lock_rejects_unrelated_state_writes(self):
        guid, _ = self._write_requirement("L")
        locked = self.runtime.acquire_lock(
            self.state_path, 1, "main-session", "planner", guid, "draft"
        )
        operation_id = locked["operation_lock"]["id"]

        with self.assertRaisesRegex(ValueError, "operation id"):
            self.runtime.transition(
                self.state_path, guid, "REQUIREMENT_CONFIRMED", 2
            )

        advanced = self.runtime.transition(
            self.state_path, guid, "REQUIREMENT_CONFIRMED", 2,
            operation_id=operation_id,
        )
        self.assertEqual("REQUIREMENT_CONFIRMED", advanced["requirements"][0]["phase"])

    def test_expired_lock_requires_explicit_recovery_with_reason(self):
        guid, written = self._write_requirement("L")
        written["operation_lock"] = {
            "id": "expired-op",
            "owner": "old-session",
            "role": "planner",
            "requirement_guid": guid,
            "phase": "REQUIREMENT_CLARIFICATION",
            "command": "draft",
            "created_at": "2020-01-01T00:00:00+00:00",
            "expires_at": "2020-01-01T00:01:00+00:00",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)

        with self.assertRaisesRegex(ValueError, "explicit recovery"):
            self.runtime.acquire_lock(
                self.state_path, 2, "new-session", "planner", guid, "retry"
            )

        recovered = self.runtime.recover_lock(
            self.state_path,
            expected_revision=2,
            operation_id="expired-op",
            reason="previous session terminated",
        )
        self.assertIsNone(recovered["operation_lock"])
        self.assertEqual("operation-lock-recovered", recovered["events"][-1]["action"])

    def test_pending_and_event_are_structured_and_rendered(self):
        guid, _ = self._write_requirement("L")
        pending = self.runtime.set_pending(
            self.state_path,
            guid,
            expected_revision=1,
            pending={"type": "decision", "decision_point": "DP1", "question": "需求理解是否正确？"},
        )
        updated = self.runtime.append_event(
            self.state_path,
            guid,
            expected_revision=2,
            actor="planner",
            action="requirement-drafted",
            summary="需求文档已生成",
            artifacts=["docs/concord/0001_Demo_L/00需求/00_需求确认.md"],
        )

        self.assertEqual("DP1", pending["requirements"][0]["pending"]["decision_point"])
        self.assertEqual("planner", updated["events"][-1]["actor"])
        text = self.state_path.read_text(encoding="utf-8")
        self.assertIn("DP1", text)
        self.assertIn("requirement-drafted", text)

    def test_next_action_returns_spawn_wait_blocked_and_complete(self):
        guid, written = self._write_requirement("L")
        self.assertEqual("planner", self.runtime.next_action(written)["role"])
        self.assertIn("assurance", self.runtime.next_action(written))

        waiting = self.runtime.set_pending(
            self.state_path,
            guid,
            expected_revision=1,
            pending={"type": "decision", "decision_point": "DP1", "question": "继续？"},
        )
        self.assertEqual("wait_user", self.runtime.next_action(waiting)["kind"])
        self.assertIn("assurance", self.runtime.next_action(waiting))

        waiting["requirements"][0]["pending"] = None
        waiting["operation_lock"] = {
            "id": "op-1",
            "owner": "main",
            "role": "planner",
            "requirement_guid": guid,
            "phase": "REQUIREMENT_CLARIFICATION",
            "command": "draft",
            "created_at": "2099-01-01T00:00:00+00:00",
            "expires_at": "2099-01-01T00:05:00+00:00",
        }
        self.assertEqual("blocked", self.runtime.next_action(waiting)["kind"])
        self.assertIn("assurance", self.runtime.next_action(waiting))

        waiting["operation_lock"] = None
        waiting["requirements"][0]["phase"] = "ARCHIVED"
        self.assertEqual("complete", self.runtime.next_action(waiting)["kind"])
        self.assertIn("assurance", self.runtime.next_action(waiting))

    def test_assurance_decide_sets_light_or_strict_with_hard_risk_upgrade(self):
        guid, _ = self._write_requirement("S")

        decided = self.runtime.decide_assurance(
            self.state_path,
            guid,
            expected_revision=1,
            context={
                "configured_mode": "auto",
                "requirement_text": "调整按钮文案",
                "affected_paths": ["ui/button.tsx"],
                "keywords": [],
            },
        )
        self.assertEqual("light", decided["requirements"][0]["assurance"]["mode"])

        strict = self.runtime.decide_assurance(
            self.state_path,
            guid,
            expected_revision=2,
            context={
                "configured_mode": "auto",
                "requested_mode": "light",
                "requirement_text": "批量迁移用户数据并保持兼容旧版本",
                "affected_paths": ["migrations/users.py"],
                "keywords": ["迁移", "用户数据"],
            },
        )
        assurance = strict["requirements"][0]["assurance"]
        self.assertEqual("strict", assurance["mode"])
        self.assertEqual("auto", assurance["source"])
        self.assertIn("用户请求轻量", assurance["reason"])

    def test_assurance_decide_applies_team_policy(self):
        guid, _ = self._write_requirement("M")

        strict_path = self.runtime.decide_assurance(
            self.state_path,
            guid,
            expected_revision=1,
            context={
                "configured_mode": "auto",
                "strict_paths": ["auth/**"],
                "requirement_text": "调整登录提示",
                "affected_paths": ["auth/login.py"],
                "keywords": [],
            },
        )
        assurance = strict_path["requirements"][0]["assurance"]
        self.assertEqual("strict", assurance["mode"])
        self.assertIn("strict_paths", assurance["reason"])

        light_max = self.runtime.decide_assurance(
            self.state_path,
            guid,
            expected_revision=2,
            context={
                "configured_mode": "auto",
                "light_max_tier": "S",
                "requirement_text": "低风险 M 级功能",
                "affected_paths": ["ui/form.tsx"],
                "keywords": [],
            },
        )
        assurance = light_max["requirements"][0]["assurance"]
        self.assertEqual("strict", assurance["mode"])
        self.assertIn("light_max_tier", assurance["reason"])

        custom_keyword = self.runtime.decide_assurance(
            self.state_path,
            guid,
            expected_revision=3,
            context={
                "configured_mode": "auto",
                "strict_keywords": ["风控"],
                "requirement_text": "新增风控提示",
                "affected_paths": ["ui/risk.tsx"],
                "keywords": [],
            },
        )
        assurance = custom_keyword["requirements"][0]["assurance"]
        self.assertEqual("strict", assurance["mode"])
        self.assertIn("风控", assurance["reason"])

    def test_assurance_set_requires_operation_access(self):
        guid, _ = self._write_requirement("M")
        locked = self.runtime.acquire_lock(
            self.state_path, 1, "main-session", "planner", guid, "classify"
        )
        operation_id = locked["operation_lock"]["id"]

        with self.assertRaisesRegex(ValueError, "operation id"):
            self.runtime.set_assurance(
                self.state_path,
                guid,
                expected_revision=2,
                mode="strict",
                source="user",
                reason="用户明确要求高保障",
            )

        updated = self.runtime.set_assurance(
            self.state_path,
            guid,
            expected_revision=2,
            mode="strict",
            source="user",
            reason="用户明确要求高保障",
            operation_id=operation_id,
        )
        self.assertEqual("strict", updated["requirements"][0]["assurance"]["mode"])

    def test_tier_paths_route_to_expected_agents_and_dp3(self):
        expectations = {
            "REQUIREMENT_CLARIFICATION": ("spawn", "planner"),
            "REQUIREMENT_CONFIRMED": ("spawn", "plan-reviewer"),
            "TECHNICAL_PLAN": ("spawn", "plan-reviewer"),
            "PLAN_REVIEW": ("spawn", "plan-reviewer"),
            "READY_TO_IMPLEMENT": ("wait_user", None),
            "IMPLEMENTING": ("spawn", "implementer"),
            "CODE_REVIEW": ("spawn", "code-reviewer"),
            "COMPLETED": ("spawn", "summarizer"),
        }
        for phase, (kind, role) in expectations.items():
            with self.subTest(phase=phase):
                state = self.runtime.initial_state()
                item = self.runtime.new_requirement("Demo", "L", "docs/concord/0001_Demo_L", language="en")
                item["phase"] = phase
                state["requirements"].append(item)
                state["focus_requirement"] = item["guid"]
                action = self.runtime.next_action(state)
                self.assertEqual(kind, action["kind"])
                self.assertEqual(role, action.get("role"))
                if phase == "READY_TO_IMPLEMENT":
                    self.assertEqual("DP3", action["decision_point"])

    def test_assurance_changes_m_tier_plan_review_path(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "TECHNICAL_PLAN"
        written["requirements"][0]["assurance"] = {
            "mode": "light",
            "source": "auto",
            "reason": "低风险",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)

        ready = self.runtime.transition(
            self.state_path, guid, "READY_TO_IMPLEMENT", expected_revision=2
        )
        self.assertEqual("READY_TO_IMPLEMENT", ready["requirements"][0]["phase"])

        strict_state = self.runtime.initial_state()
        strict_item = self.runtime.new_requirement("Strict M", "M", "docs/concord/0002_Strict_M_M", language="en")
        strict_item["phase"] = "TECHNICAL_PLAN"
        strict_item["assurance"] = {
            "mode": "strict",
            "source": "auto",
            "reason": "涉及公共 API",
        }
        strict_state["requirements"].append(strict_item)
        strict_state["focus_requirement"] = strict_item["guid"]
        strict_written = self.runtime.write_state(self.state_path, strict_state, expected_revision=3)

        with self.assertRaisesRegex(ValueError, "illegal transition"):
            self.runtime.transition(
                self.state_path,
                strict_item["guid"],
                "READY_TO_IMPLEMENT",
                expected_revision=strict_written["revision"],
            )

        reviewed = self.runtime.transition(
            self.state_path,
            strict_item["guid"],
            "PLAN_REVIEW",
            expected_revision=strict_written["revision"],
        )
        self.assertEqual("PLAN_REVIEW", reviewed["requirements"][0]["phase"])
        self.assertEqual("plan-reviewer", self.runtime.next_action(reviewed)["role"])

    def test_next_action_reports_assurance_policy(self):
        _, written = self._write_requirement("M")
        written["requirements"][0]["assurance"] = {
            "mode": "light",
            "source": "auto",
            "reason": "低风险",
        }
        light_action = self.runtime.next_action(written)
        self.assertEqual("brief", light_action["assurance_policy"]["report_style"])
        self.assertEqual("single", light_action["assurance_policy"]["reviewer_pool"])
        self.assertFalse(light_action["assurance_policy"]["plan_review_required"])

        written["requirements"][0]["assurance"] = {
            "mode": "strict",
            "source": "auto",
            "reason": "涉及公共 API",
        }
        strict_action = self.runtime.next_action(written)
        self.assertEqual("evidence", strict_action["assurance_policy"]["report_style"])
        self.assertEqual("configured_pool", strict_action["assurance_policy"]["reviewer_pool"])
        self.assertTrue(strict_action["assurance_policy"]["plan_review_required"])

    def test_migrate_json_to_state_md_and_preserve_backup(self):
        json_path = self.root / ".concord" / "state.json"
        legacy = {
            "version": 1,
            "revision": 4,
            "focus_requirement": None,
            "requirements": [],
            "log": [{"at": "2026-07-24T10:00:00+08:00", "type": "init", "guid": None}],
        }
        json_path.write_text(json.dumps(legacy), encoding="utf-8")

        migrated = self.runtime.migrate_state_json(json_path, self.state_path)

        self.assertEqual(5, migrated["revision"])
        self.assertEqual("init", migrated["events"][0]["action"])
        self.assertFalse(json_path.exists())
        self.assertEqual(1, len(list(json_path.parent.glob("state.json.migrated-*"))))

    def test_json_migration_preserves_legacy_event_details(self):
        json_path = self.root / ".concord" / "state.json"
        json_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "revision": 0,
                    "focus_requirement": None,
                    "requirements": [],
                    "log": [
                        {
                            "at": "2026-07-24T10:00:00+08:00",
                            "type": "rollback",
                            "guid": None,
                            "from_phase": "IMPLEMENTING",
                            "to": "TECHNICAL_PLAN",
                            "reason": "design changed",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        migrated = self.runtime.migrate_state_json(json_path, self.state_path)

        self.assertEqual("IMPLEMENTING", migrated["events"][0]["details"]["from_phase"])
        self.assertEqual("design changed", migrated["events"][0]["details"]["reason"])

    def test_json_migration_merges_existing_details_without_nesting(self):
        guid = "123e4567-e89b-42d3-a456-426614174000"
        json_path = self.state_path.with_name("state.json")
        json_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "revision": 1,
                    "focus_requirement": guid,
                    "requirements": [
                        {
                            **self.runtime.new_requirement(
                                "Demo", "M", "docs/concord/0001_Demo_M", language="en"
                            ),
                            "guid": guid,
                        }
                    ],
                    "events": [
                        {
                            "at": "2026-07-24T00:00:00+00:00",
                            "guid": guid,
                            "type": "transition",
                            "details": {"from_phase": "PLAN_REVIEW"},
                            "reason": "approved",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        migrated = self.runtime.migrate_state_json(json_path, self.state_path)

        self.assertEqual("PLAN_REVIEW", migrated["events"][0]["details"]["from_phase"])
        self.assertEqual("approved", migrated["events"][0]["details"]["reason"])
        self.assertNotIn("details", migrated["events"][0]["details"])

    def test_state_write_lock_rejects_a_concurrent_holder(self):
        with self.runtime._state_write_lock(self.state_path):
            with self.assertRaisesRegex(ValueError, "busy"):
                with self.runtime._state_write_lock(self.state_path, timeout_seconds=0.02):
                    self.fail("a second holder acquired the state write lock")

    def test_planner_can_classify_an_unclassified_requirement(self):
        state = self.runtime.initial_state()
        item = self.runtime.new_requirement(
            "Demo", "UNCLASSIFIED", "docs/concord/0001_Demo_UNCLASSIFIED", language="en"
        )
        state["requirements"].append(item)
        state["focus_requirement"] = item["guid"]
        written = self.runtime.write_state(self.state_path, state, expected_revision=0)

        action = self.runtime.next_action(written)
        self.assertEqual("planner", action["role"])

        classified = self.runtime.set_requirement_tier(
            self.state_path,
            item["guid"],
            "M",
            "docs/concord/0001_Demo_M",
            expected_revision=1,
            language="en",
        )
        self.assertEqual("M", classified["requirements"][0]["tier"])
        self.assertEqual(
            "docs/concord/0001_Demo_M",
            classified["requirements"][0]["directory"],
        )

    def test_json_migration_backup_failure_does_not_create_state_md(self):
        json_path = self.root / ".concord" / "state.json"
        json_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "revision": 0,
                    "focus_requirement": None,
                    "requirements": [],
                    "log": [],
                }
            ),
            encoding="utf-8",
        )
        original_replace = self.runtime.os.replace

        def fail_backup(source, target):
            if Path(source) == json_path:
                raise OSError("backup failed")
            return original_replace(source, target)

        with mock.patch.object(self.runtime.os, "replace", side_effect=fail_backup):
            with self.assertRaisesRegex(OSError, "backup failed"):
                self.runtime.migrate_state_json(json_path, self.state_path)

        self.assertTrue(json_path.exists())
        self.assertFalse(self.state_path.exists())

    def test_initialize_recovers_interrupted_json_migration(self):
        json_path = self.state_path.with_name("state.json")
        json_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "revision": 4,
                    "focus_requirement": None,
                    "requirements": [],
                    "events": [{"type": "init", "summary": "legacy event"}],
                }
            ),
            encoding="utf-8",
        )
        original_replace = self.runtime.os.replace

        def interrupt_backup(source, target):
            if Path(source) == json_path and ".migrated-" in Path(target).name:
                original_replace(source, target)
                raise KeyboardInterrupt("simulated process interruption")
            return original_replace(source, target)

        with mock.patch.object(self.runtime.os, "replace", side_effect=interrupt_backup):
            with self.assertRaises(KeyboardInterrupt):
                self.runtime.migrate_state_json(json_path, self.state_path)

        recovered = self.runtime.initialize_state(self.state_path)

        self.assertEqual(5, recovered["revision"])
        self.assertEqual("legacy event", recovered["events"][0]["summary"])
        self.assertFalse(json_path.exists())
        self.assertEqual(1, len(list(json_path.parent.glob("state.json.migrated-*"))))

    def test_initialize_migrates_json_but_rejects_two_active_sources(self):
        json_path = self.root / ".concord" / "state.json"
        json_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "revision": 0,
                    "focus_requirement": None,
                    "requirements": [],
                    "log": [],
                }
            ),
            encoding="utf-8",
        )

        migrated = self.runtime.initialize_state(self.state_path)
        self.assertEqual(2, migrated["version"])
        self.assertFalse(json_path.exists())

        json_path.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "multiple active state sources"):
            self.runtime.initialize_state(self.state_path)

    def test_pending_validation_requires_decision_fields(self):
        guid, written = self._write_requirement("L")
        written["requirements"][0]["pending"] = {"type": "decision"}

        with self.assertRaisesRegex(ValueError, "decision_point"):
            self.runtime.validate_state(written)

    def test_git_commit_pending_can_be_recorded(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "CODE_REVIEW"
        written["requirements"][0]["review_gate"] = {
            "status": "pass", "expected_reviewers": ["reviewer-1"],
            "completed_reviewers": ["reviewer-1"], "diff_fingerprint": "a" * 64,
            "reviewed_at": "2026-07-24T11:00:00+08:00",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        proposal = {
            "type": "git_commit",
            "language": "cn",
            "message": "fix: 修复并发状态写入",
            "files": [{"path": "runtime/state.py", "status": "M"}],
            "diff_fingerprint": "a" * 64,
            "generated_at": "2026-07-24T12:00:00+08:00",
            "question": "是否使用以上信息提交？",
        }
        pending = self.runtime.propose_git_commit(
            self.state_path, guid, expected_revision=2, proposal=proposal
        )
        self.assertEqual("wait_user", self.runtime.next_action(pending)["kind"])
        self.assertEqual("git_commit", pending["requirements"][0]["pending"]["type"])

        recorded = self.runtime.record_git_commit(
            self.state_path,
            guid,
            expected_revision=3,
            commit_hash="1" * 40,
        )
        self.assertIsNone(recorded["requirements"][0]["pending"])
        self.assertEqual("COMPLETED", recorded["requirements"][0]["phase"])
        self.assertEqual("summarizer", self.runtime.next_action(recorded)["role"])
        self.assertEqual("git-commit-recorded", recorded["events"][-1]["action"])
        self.assertEqual("1" * 40, recorded["events"][-1]["details"]["commit_hash"])

    def test_git_commit_pending_can_be_skipped(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "CODE_REVIEW"
        written["requirements"][0]["review_gate"] = {
            "status": "pass", "expected_reviewers": ["reviewer-1"],
            "completed_reviewers": ["reviewer-1"], "diff_fingerprint": "b" * 64,
            "reviewed_at": "2026-07-24T11:00:00+08:00",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        proposal = {
            "type": "git_commit",
            "language": "en",
            "message": "fix: preserve reviewed changes",
            "files": [{"path": "runtime/state.py", "status": "M"}],
            "diff_fingerprint": "b" * 64,
            "generated_at": "2026-07-24T12:00:00+08:00",
            "question": "Commit these reviewed files?",
        }
        self.runtime.propose_git_commit(
            self.state_path, guid, expected_revision=2, proposal=proposal
        )
        skipped = self.runtime.skip_git_commit(
            self.state_path, guid, expected_revision=3, reason="user skipped"
        )
        self.assertIsNone(skipped["requirements"][0]["pending"])
        self.assertEqual("COMPLETED", skipped["requirements"][0]["phase"])
        self.assertEqual("summarizer", self.runtime.next_action(skipped)["role"])
        self.assertEqual("git-commit-skipped", skipped["events"][-1]["action"])

    def test_git_commit_pending_rejects_invalid_commit_message(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "CODE_REVIEW"
        written["requirements"][0]["review_gate"] = {
            "status": "pass", "expected_reviewers": ["reviewer-1"],
            "completed_reviewers": ["reviewer-1"], "diff_fingerprint": "a" * 64,
            "reviewed_at": "2026-07-24T11:00:00+08:00",
        }
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        proposal = {
            "language": "cn",
            "message": "fix: 无效句号。",
            "files": [{"path": "runtime/state.py", "status": "M"}],
            "diff_fingerprint": "a" * 64,
            "generated_at": "2026-07-24T12:00:00+08:00",
            "question": "是否提交？",
        }

        with self.assertRaisesRegex(ValueError, "Conventional Commit"):
            self.runtime.propose_git_commit(
                self.state_path, guid, expected_revision=2, proposal=proposal
            )

    def test_code_review_gate_is_required_and_accepts_rename_proposal(self):
        guid, written = self._write_requirement("M")
        written["requirements"][0]["phase"] = "CODE_REVIEW"
        self.runtime.write_state(self.state_path, written, expected_revision=1)
        proposal = {
            "language": "en",
            "message": "refactor: rename runtime module",
            "files": [{"path": "runtime/new.py", "source": "runtime/old.py", "status": "R"}],
            "diff_fingerprint": "c" * 64,
            "generated_at": "2026-07-24T12:00:00+08:00",
            "question": "Commit this rename?",
        }

        with self.assertRaisesRegex(ValueError, "passed code review"):
            self.runtime.propose_git_commit(self.state_path, guid, 2, proposal)

        reviewed = self.runtime.record_review_gate(
            self.state_path,
            guid,
            2,
            {"kind": "pass", "completed_reviewers": ["reviewer-1"], "findings": []},
            ["reviewer-1"],
            "c" * 64,
        )
        proposed = self.runtime.propose_git_commit(
            self.state_path, guid, reviewed["revision"], proposal
        )
        self.assertEqual("runtime/old.py", proposed["requirements"][0]["pending"]["files"][0]["source"])

        with self.assertRaisesRegex(ValueError, "commit confirmation"):
            self.runtime.transition(
                self.state_path, guid, "COMPLETED", proposed["revision"]
            )

    def test_atomic_replace_failure_preserves_state_and_cleans_temp_file(self):
        _, written = self._write_requirement("S")
        original = self.state_path.read_text(encoding="utf-8")

        with mock.patch.object(self.runtime.os, "replace", side_effect=OSError("replace failed")):
            with self.assertRaisesRegex(OSError, "replace failed"):
                self.runtime.write_state(self.state_path, written, expected_revision=1)

        self.assertEqual(original, self.state_path.read_text(encoding="utf-8"))
        self.assertEqual([], list(self.state_path.parent.glob(".state.md.tmp-*")))

    def test_migrate_legacy_state_md_in_place(self):
        guid = "550e8400-e29b-41d4-a716-446655440000"
        self.state_path.write_text(
            "\n".join(
                [
                    f'focus_requirement: "{guid}"',
                    "focus_phase: REQUIREMENT_CLARIFICATION",
                    "requirements:",
                    f'  - guid: "{guid}"',
                    '    seq: "0001"',
                    "    name: Demo",
                    "    tier: S",
                    "    phase: REQUIREMENT_CLARIFICATION",
                    "    directory: docs/concord/0001_Demo_S",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        migrated = self.runtime.migrate_legacy_state_md(self.state_path)

        self.assertEqual(guid, migrated["focus_requirement"])
        self.assertTrue(self.state_path.read_text(encoding="utf-8").startswith("---\nversion: 2"))
        self.assertEqual(1, len(list(self.state_path.parent.glob("state.md.migrated-*"))))

    def test_initialize_recovers_interrupted_legacy_markdown_migration(self):
        guid = "123e4567-e89b-42d3-a456-426614174000"
        self.state_path.write_text(
            "\n".join(
                [
                    f'focus_requirement: "{guid}"',
                    "focus_phase: REQUIREMENT_CLARIFICATION",
                    "requirements:",
                    f'  - guid: "{guid}"',
                    '    seq: "0001"',
                    "    name: Demo",
                    "    tier: M",
                    "    phase: REQUIREMENT_CLARIFICATION",
                    "    directory: docs/concord/0001_Demo_M",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        original_replace = self.runtime.os.replace
        interrupted = False

        def interrupt_target_write(source, target):
            nonlocal interrupted
            if (
                Path(target) == self.state_path
                and Path(source).name.startswith(".state.md.tmp-")
                and not interrupted
            ):
                interrupted = True
                raise KeyboardInterrupt("simulated process interruption")
            return original_replace(source, target)

        with mock.patch.object(self.runtime.os, "replace", side_effect=interrupt_target_write):
            with self.assertRaises(KeyboardInterrupt):
                self.runtime.migrate_legacy_state_md(self.state_path)

        recovered = self.runtime.initialize_state(self.state_path)

        self.assertEqual(guid, recovered["focus_requirement"])
        self.assertEqual("REQUIREMENT_CLARIFICATION", recovered["requirements"][0]["phase"])

    def test_rollback_records_reason(self):
        guid, written = self._write_requirement("L")
        written["requirements"][0]["phase"] = "PLAN_REVIEW"
        self.runtime.write_state(self.state_path, written, expected_revision=1)

        updated = self.runtime.rollback(
            self.state_path,
            guid,
            "TECHNICAL_PLAN",
            expected_revision=2,
            reason="plan needs more detail",
        )

        current = updated["requirements"][0]
        self.assertEqual("TECHNICAL_PLAN", current["phase"])
        self.assertEqual("rollback", current["pending"]["type"])

    def test_validation_rejects_duplicate_guid_and_seq(self):
        state = self.runtime.initial_state()
        first = self.runtime.new_requirement("Demo", "S", "docs/concord/0001_Demo_S", language="en")
        state["requirements"].extend([first, dict(first)])
        state["focus_requirement"] = first["guid"]

        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.runtime.validate_state(state)

    def test_validation_requires_canonical_uuid_v4(self):
        state = self.runtime.initial_state()
        item = self.runtime.new_requirement(
            "Demo",
            "S",
            "docs/concord/0001_Demo_S",
            language="en",
            guid="6ba7b810-9dad-11d1-80b4-00c04fd430c8",
        )
        state["requirements"].append(item)
        state["focus_requirement"] = item["guid"]

        with self.assertRaisesRegex(ValueError, "UUID v4"):
            self.runtime.validate_state(state)


if __name__ == "__main__":
    unittest.main()
