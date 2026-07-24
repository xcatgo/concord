import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATE_RUNTIME = ROOT / "runtime" / "concord_runtime" / "state.py"


def load_state_runtime():
    spec = importlib.util.spec_from_file_location("concord_runtime.state", STATE_RUNTIME)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ConcordStateRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".concord").mkdir()
        self.state_path = self.root / ".concord" / "state.json"
        self.runtime = load_state_runtime()

    def tearDown(self):
        self.tmp.cleanup()

    def test_initial_state_is_valid_json_state_source(self):
        state = self.runtime.initial_state()

        self.assertEqual(1, state["version"])
        self.assertEqual(0, state["revision"])
        self.assertIsNone(state["focus_requirement"])
        self.runtime.validate_state(state)

    def test_transition_rejects_revision_conflict(self):
        state = self.runtime.initial_state()
        requirement = self.runtime.new_requirement("Demo", "S", "docs/concord/0001_Demo_S")
        state["requirements"].append(requirement)
        state["focus_requirement"] = requirement["guid"]
        self.runtime.write_state(self.state_path, state, expected_revision=0)

        with self.assertRaisesRegex(ValueError, "revision conflict"):
            self.runtime.transition(
                self.state_path,
                requirement["guid"],
                "READY_TO_IMPLEMENT",
                expected_revision=0,
            )

    def test_transition_rejects_illegal_tier_jump(self):
        state = self.runtime.initial_state()
        requirement = self.runtime.new_requirement("Demo", "S", "docs/concord/0001_Demo_S")
        state["requirements"].append(requirement)
        state["focus_requirement"] = requirement["guid"]
        self.runtime.write_state(self.state_path, state, expected_revision=0)

        with self.assertRaisesRegex(ValueError, "illegal transition"):
            self.runtime.transition(
                self.state_path,
                requirement["guid"],
                "TECHNICAL_PLAN",
                expected_revision=1,
            )

    def test_rollback_requires_reason_and_moves_to_earlier_phase(self):
        state = self.runtime.initial_state()
        requirement = self.runtime.new_requirement("Demo", "L", "docs/concord/0001_Demo_L")
        requirement["phase"] = "PLAN_REVIEW"
        state["requirements"].append(requirement)
        state["focus_requirement"] = requirement["guid"]
        self.runtime.write_state(self.state_path, state, expected_revision=0)

        updated = self.runtime.rollback(
            self.state_path,
            requirement["guid"],
            "TECHNICAL_PLAN",
            expected_revision=1,
            reason="plan needs more detail",
        )

        current = updated["requirements"][0]
        self.assertEqual("TECHNICAL_PLAN", current["phase"])
        self.assertEqual("rollback", current["pending"]["type"])
        self.assertEqual(2, updated["revision"])

    def test_migrate_state_md_writes_state_json_and_preserves_backup(self):
        legacy = self.root / ".concord" / "state.md"
        legacy.write_text(
            "\n".join(
                [
                    'focus_requirement: "550e8400-e29b-41d4-a716-446655440000"',
                    "focus_phase: 需求澄清",
                    "requirements:",
                    '  - guid: "550e8400-e29b-41d4-a716-446655440000"',
                    '    seq: "0001"',
                    "    name: Demo",
                    "    tier: S",
                    "    phase: 需求澄清",
                    "    directory: docs/concord/0001_Demo_S",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        migrated = self.runtime.migrate_state_md(legacy, self.state_path)

        self.assertTrue(self.state_path.exists())
        self.assertEqual("550e8400-e29b-41d4-a716-446655440000", migrated["focus_requirement"])
        self.assertEqual("REQUIREMENT_CLARIFICATION", migrated["requirements"][0]["phase"])
        self.assertFalse(legacy.exists())
        self.assertEqual(1, len(list(legacy.parent.glob("state.md.migrated-*"))))

    def test_migrate_state_md_rejects_focus_phase_mismatch(self):
        legacy = self.root / ".concord" / "state.md"
        legacy.write_text(
            "\n".join(
                [
                    'focus_requirement: "550e8400-e29b-41d4-a716-446655440000"',
                    "focus_phase: 技术方案",
                    "requirements:",
                    '  - guid: "550e8400-e29b-41d4-a716-446655440000"',
                    '    seq: "0001"',
                    "    name: Demo",
                    "    tier: S",
                    "    phase: 需求澄清",
                    "    directory: docs/concord/0001_Demo_S",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "focus_phase"):
            self.runtime.migrate_state_md(legacy, self.state_path)

        self.assertTrue(legacy.exists())
        self.assertFalse(self.state_path.exists())

    def test_validation_rejects_duplicate_guid_and_seq(self):
        state = self.runtime.initial_state()
        first = self.runtime.new_requirement("Demo", "S", "docs/concord/0001_Demo_S")
        second = dict(first)
        state["requirements"].extend([first, second])
        state["focus_requirement"] = first["guid"]

        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.runtime.validate_state(state)


if __name__ == "__main__":
    unittest.main()
