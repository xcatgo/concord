import importlib.util
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-concord.py"


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_concord", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ValidateConcordTests(unittest.TestCase):
    def test_detects_broken_links_but_ignores_template_examples(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "existing.md").write_text("ok\n", encoding="utf-8")
            (root / "README.md").write_text(
                '[ok](existing.md "title")\n[bad](missing.md)\n',
                encoding="utf-8",
            )
            refs = root / "references"
            refs.mkdir()
            (refs / "requirement-doc-template.md").write_text(
                "[example](./00需求/02需求确认.md)\n",
                encoding="utf-8",
            )

            findings = validator.check_markdown_links(root)

        self.assertEqual(1, len(findings))
        self.assertIn("README.md", findings[0])
        self.assertIn("missing.md", findings[0])

    def test_detects_legacy_state_schema_in_runtime_docs(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = root / "references"
            refs.mkdir()
            (refs / "workflow-guide.md").write_text(
                textwrap.dedent(
                    """
                    # Guide
                    ```markdown
                    phase: REQUIREMENT
                    tier: 未判定
                    ```
                    """
                ),
                encoding="utf-8",
            )

            findings = validator.check_legacy_state_schema(root)

        self.assertEqual(1, len(findings))
        self.assertIn("workflow-guide.md", findings[0])

    def test_allows_current_requirement_clarification_phase(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = root / "references"
            refs.mkdir()
            (refs / "state-schema.md").write_text(
                "phase: REQUIREMENT_CLARIFICATION\n",
                encoding="utf-8",
            )

            findings = validator.check_legacy_state_schema(root)

        self.assertEqual([], findings)

    def test_requires_git_log_to_read_commit_body_for_trailers(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            commands = root / "commands"
            commands.mkdir()
            (commands / "concord.md").write_text(
                '扫描 `git log --grep="Requirement-GUID:" --format="%H %s" -30`。\n',
                encoding="utf-8",
            )

            findings = validator.check_git_trailer_scan(root)

        self.assertEqual(1, len(findings))
        self.assertIn("%s", findings[0])

    def test_detects_legacy_requirement_directory_protocol(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "Use docs/concord/0002-batch-compress/ for the requirement.\n",
                encoding="utf-8",
            )

            findings = validator.check_legacy_protocol_text(root)

        self.assertEqual(1, len(findings))
        self.assertIn("0002-batch-compress", findings[0])

    def test_validates_requirement_artifact_structure(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            req = root / "docs" / "concord" / "0000_批量导入用户_S"
            (req / "00需求").mkdir(parents=True)
            (req / "批量导入用户.md").write_text("# 批量导入用户\n", encoding="utf-8")
            (req / "00需求" / "00原始需求.md").write_text("# 原始需求\n", encoding="utf-8")

            findings = validator.check_requirement_artifact_structure(root)

        self.assertEqual([], findings)

    def test_detects_unstructured_requirement_artifacts(self):
        validator = load_validator()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            req = root / "docs" / "concord" / "0000_批量导入用户_S"
            bad_section = req / "需求"
            bad_section.mkdir(parents=True)
            (req / "requirement.md").write_text("# bad\n", encoding="utf-8")
            (bad_section / "original.md").write_text("# bad\n", encoding="utf-8")

            findings = validator.check_requirement_artifact_structure(root)

        self.assertEqual(5, len(findings))
        self.assertTrue(any("missing requirement root document" in item for item in findings))
        self.assertTrue(any("generic English document name" in item for item in findings))
        self.assertTrue(any("top-level requirement document" in item for item in findings))
        self.assertTrue(any("section directory must be two-digit" in item for item in findings))
        self.assertTrue(any("document name must be two-digit" in item for item in findings))


if __name__ == "__main__":
    unittest.main()
