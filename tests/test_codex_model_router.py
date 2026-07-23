import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "codex_model_router.py"


def load_router():
    spec = importlib.util.spec_from_file_location("codex_model_router", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CodexModelRouterTests(unittest.TestCase):
    def test_default_roles_resolve_to_expected_profiles(self):
        router = load_router()

        routing = router.load_model_routing()

        planner, planner_warnings = router.resolve_role_profile("planner", routing)
        implementer, implementer_warnings = router.resolve_role_profile("implementer", routing)
        summarizer, summarizer_warnings = router.resolve_role_profile("summarizer", routing)

        self.assertEqual("strong", planner.profile)
        self.assertEqual("gpt-5.6-sol", planner.model)
        self.assertEqual("high", planner.reasoning_effort)
        self.assertEqual([], planner_warnings)
        self.assertEqual("balanced", implementer.profile)
        self.assertEqual("gpt-5.6-terra", implementer.model)
        self.assertEqual([], implementer_warnings)
        self.assertEqual("fast", summarizer.profile)
        self.assertEqual("gpt-5.6-luna", summarizer.model)
        self.assertEqual("low", summarizer.reasoning_effort)
        self.assertEqual([], summarizer_warnings)

    def test_user_models_toml_overrides_default_profile(self):
        router = load_router()
        with tempfile.TemporaryDirectory() as tmp:
            user_config = Path(tmp) / "models.toml"
            user_config.write_text(
                """
[profiles.strong]
model = "gpt-5.5"
reasoning_effort = "xhigh"
service_tier = "priority"
""",
                encoding="utf-8",
            )

            routing = router.load_model_routing(user_config_path=user_config)
            profile, warnings = router.resolve_role_profile("planner", routing)

        self.assertEqual("strong", profile.profile)
        self.assertEqual("gpt-5.5", profile.model)
        self.assertEqual("xhigh", profile.reasoning_effort)
        self.assertEqual("priority", profile.service_tier)
        self.assertEqual([], warnings)

    def test_unknown_role_falls_back_with_warning(self):
        router = load_router()

        routing = router.load_model_routing()
        profile, warnings = router.resolve_role_profile("unknown-role", routing)

        self.assertEqual("balanced", profile.profile)
        self.assertEqual("gpt-5.6-terra", profile.model)
        self.assertTrue(any("unknown-role" in warning for warning in warnings))

    def test_build_spawn_request_uses_role_agent_when_available(self):
        router = load_router()

        request = router.build_spawn_request(
            "planner",
            "Draft the requirement.",
            available_agent_types={"planner", "default"},
        )

        self.assertEqual("planner", request["agent_type"])
        self.assertEqual("gpt-5.6-sol", request["model"])
        self.assertEqual("high", request["reasoning_effort"])
        self.assertNotIn("[Concord role prompt fallback:", request["message"])

    def test_build_spawn_request_falls_back_to_default_with_role_prompt_marker(self):
        router = load_router()

        request = router.build_spawn_request(
            "plan-reviewer",
            "Review the plan.",
            available_agent_types={"default"},
        )

        self.assertEqual("default", request["agent_type"])
        self.assertIn("[Concord role prompt fallback: plan-reviewer]", request["message"])
        self.assertIn("Review the plan.", request["message"])
        self.assertEqual("gpt-5.6-sol", request["model"])

    def test_code_reviewer_spawn_request_does_not_authorize_file_writes(self):
        router = load_router()

        request = router.build_spawn_request(
            "code-reviewer",
            "Review the diff.",
            available_agent_types={"code-reviewer", "default"},
        )

        self.assertEqual("code-reviewer", request["agent_type"])
        self.assertNotIn("write files", request["message"].lower())
        self.assertNotIn("edit files", request["message"].lower())


if __name__ == "__main__":
    unittest.main()
