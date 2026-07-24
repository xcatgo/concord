import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "codex_installer_config.py"


def load_config_helper():
    spec = importlib.util.spec_from_file_location("codex_installer_config", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CodexInstallerConfigTests(unittest.TestCase):
    def test_empty_config_gets_features_multi_agent(self):
        helper = load_config_helper()

        updated = helper.ensure_multi_agent_enabled("")

        self.assertIn("[features]", updated)
        self.assertIn("multi_agent = true", updated)

    def test_existing_features_section_gets_multi_agent(self):
        helper = load_config_helper()

        updated = helper.ensure_multi_agent_enabled("[features]\nexperimental = true\n")

        self.assertIn("[features]\nexperimental = true\nmulti_agent = true\n", updated)

    def test_existing_false_multi_agent_is_replaced(self):
        helper = load_config_helper()

        updated = helper.ensure_multi_agent_enabled("[features]\nmulti_agent = false\n")

        self.assertIn("multi_agent = true", updated)
        self.assertNotIn("multi_agent = false", updated)

    def test_other_sections_are_preserved(self):
        helper = load_config_helper()

        updated = helper.ensure_multi_agent_enabled("[model]\ndefault = \"gpt-5.6-terra\"\n")

        self.assertIn("[model]\ndefault = \"gpt-5.6-terra\"\n", updated)
        self.assertIn("[features]\nmulti_agent = true\n", updated)

    def test_multi_agent_preview_is_preserved(self):
        helper = load_config_helper()

        updated = helper.ensure_multi_agent_enabled("[features]\nmulti_agent_preview = false\n")

        self.assertIn("multi_agent_preview = false", updated)
        self.assertIn("multi_agent = true", updated)


if __name__ == "__main__":
    unittest.main()
