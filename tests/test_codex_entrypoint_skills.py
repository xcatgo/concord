import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CodexEntrypointSkillTests(unittest.TestCase):
    def test_only_concord_and_installer_are_user_visible_entrypoint_skills(self):
        expected = {
            "concord",
            "install-concord",
        }
        legacy_entrypoints = {
            "concord-review",
            "concord-summary",
            "concord-model",
            "concord-list",
            "concord-link",
            "concord-rollback",
            "concord-resolve",
            "concord-decision-test",
        }

        present = {
            path.name
            for path in (ROOT / "skills").iterdir()
            if path.is_dir() and (path / "SKILL.md").exists()
        }

        self.assertEqual(expected, present)

    def test_concord_dispatcher_documents_required_subcommands(self):
        text = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")

        for subcommand in (
            "concord new",
            "concord list",
            "concord focus",
            "concord config",
            "concord config language",
            "concord review",
            "concord summary",
            "concord rollback",
            "concord model apply",
            "concord link scan",
            "concord standard",
            "concord resolve",
            "concord decision-test",
        ):
            self.assertIn(subcommand, text)

    def test_concord_dispatcher_requires_configured_document_language(self):
        text = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")

        self.assertIn(".concord/config.json", text)
        self.assertIn('"language": "cn"', text)
        self.assertIn("All generated workflow documents must follow", text)

    def test_code_reviewer_contract_is_read_only(self):
        text = (ROOT / "agents" / "code-reviewer.md").read_text(encoding="utf-8").lower()

        self.assertIn("read-only", text)
        self.assertIn("return findings", text)
        self.assertNotIn("write the structured review", text)

    def test_command_entrypoint_is_compatibility_forwarder(self):
        text = (ROOT / "commands" / "concord.md").read_text(encoding="utf-8")

        self.assertIn("skills/concord/SKILL.md", text)
        self.assertNotIn("| `concord new", text)


if __name__ == "__main__":
    unittest.main()
