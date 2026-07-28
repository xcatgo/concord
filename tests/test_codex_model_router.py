import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "codex_model_router.py"
RUNTIME_SCRIPT = ROOT / "runtime" / "concord_runtime" / "model_routing.py"


def load_router():
    spec = importlib.util.spec_from_file_location("codex_model_router", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_runtime_model_routing():
    spec = importlib.util.spec_from_file_location("concord_runtime.model_routing", RUNTIME_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CodexModelRouterTests(unittest.TestCase):
    def reviewer_pool_routing(self):
        return {
            "version": 1,
            "roles": {
                "plan-reviewer": [
                    {"model": "review-a", "reasoning_effort": "high"},
                    {"model": "review-b", "reasoning_effort": "medium"},
                ],
                "code-reviewer": [
                    {"model": "code-a", "reasoning_effort": "high"},
                    {"model": "code-b", "reasoning_effort": "xhigh"},
                ],
                "default": {"model": "fallback", "reasoning_effort": "medium"},
            },
        }

    def test_runtime_model_routing_loads_defaults_from_explicit_repo_root(self):
        runtime = load_runtime_model_routing()

        with tempfile.TemporaryDirectory() as tmp:
            routing = runtime.load_model_routing(
                repo_root=ROOT,
                user_config_path=Path(tmp) / "missing.json",
            )
            profile, warnings = runtime.resolve_role_profile("planner", routing)

        self.assertEqual("planner", profile.role)
        self.assertEqual("gpt-5.6-terra", profile.model)
        self.assertEqual("medium", profile.reasoning_effort)
        self.assertEqual([], warnings)

    def test_installed_runtime_finds_defaults_in_codex_home_references(self):
        runtime = load_runtime_model_routing()

        with tempfile.TemporaryDirectory() as tmp:
            codex_home = Path(tmp) / ".codex"
            references = codex_home / "references"
            references.mkdir(parents=True)
            (references / "codex-model-routing.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "roles": {
                            "planner": {"model": "installed-default"},
                            "default": {"model": "installed-fallback"},
                        },
                    }
                ),
                encoding="utf-8",
            )
            original_runtime_root = runtime.RUNTIME_ROOT
            original_default_config = runtime.DEFAULT_CONFIG
            try:
                runtime.RUNTIME_ROOT = codex_home / "concord"
                runtime.DEFAULT_CONFIG = runtime.RUNTIME_ROOT / "references" / "codex-model-routing.json"
                routing = runtime.load_model_routing(user_config_path=codex_home / "concord" / "missing.json")
                profile, warnings = runtime.resolve_role_profile("planner", routing)
            finally:
                runtime.RUNTIME_ROOT = original_runtime_root
                runtime.DEFAULT_CONFIG = original_default_config

        self.assertEqual("installed-default", profile.model)
        self.assertEqual([], warnings)

    def test_default_json_roles_resolve_to_expected_models(self):
        router = load_router()

        with tempfile.TemporaryDirectory() as tmp:
            routing = router.load_model_routing(user_config_path=Path(tmp) / "missing.json")

        planner, planner_warnings = router.resolve_role_profile("planner", routing)
        implementer, implementer_warnings = router.resolve_role_profile("implementer", routing)
        summarizer, summarizer_warnings = router.resolve_role_profile("summarizer", routing)

        self.assertEqual("planner", planner.role)
        self.assertEqual("gpt-5.6-terra", planner.model)
        self.assertEqual("medium", planner.reasoning_effort)
        self.assertEqual([], planner_warnings)
        self.assertEqual("implementer", implementer.role)
        self.assertEqual("gpt-5.5", implementer.model)
        self.assertEqual("medium", implementer.reasoning_effort)
        self.assertEqual([], implementer_warnings)
        self.assertEqual("summarizer", summarizer.role)
        self.assertEqual("gpt-5.4-mini", summarizer.model)
        self.assertEqual("low", summarizer.reasoning_effort)
        self.assertEqual([], summarizer_warnings)

    def test_user_models_json_overrides_default_role(self):
        router = load_router()
        with tempfile.TemporaryDirectory() as tmp:
            user_config = Path(tmp) / "models.json"
            user_config.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "roles": {
                            "planner": {
                                "model": "custom-planner",
                                "reasoning_effort": "xhigh",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )

            routing = router.load_model_routing(user_config_path=user_config)
            profile, warnings = router.resolve_role_profile("planner", routing)

        self.assertEqual("planner", profile.role)
        self.assertEqual("custom-planner", profile.model)
        self.assertEqual("xhigh", profile.reasoning_effort)
        self.assertEqual([], warnings)

    def test_old_models_toml_falls_back_with_migration_warning(self):
        router = load_router()
        with tempfile.TemporaryDirectory() as tmp:
            user_config = Path(tmp) / "models.toml"
            user_config.write_text(
                """
[roles]
planner = "strong"

[profiles.strong]
model = "legacy-planner"
reasoning_effort = "high"
service_tier = "priority"
""",
                encoding="utf-8",
            )

            routing = router.load_model_routing(user_config_path=user_config)
            profile, warnings = router.resolve_role_profile("planner", routing)

        self.assertEqual("legacy-planner", profile.model)
        self.assertEqual("high", profile.reasoning_effort)
        self.assertTrue(any("models.json" in warning for warning in warnings))

    def test_unknown_role_falls_back_with_warning(self):
        router = load_router()

        with tempfile.TemporaryDirectory() as tmp:
            routing = router.load_model_routing(user_config_path=Path(tmp) / "missing.json")
        profile, warnings = router.resolve_role_profile("unknown-role", routing)

        self.assertEqual("default", profile.role)
        self.assertEqual("gpt-5.5", profile.model)
        self.assertTrue(any("unknown-role" in warning for warning in warnings))

    def test_build_spawn_request_uses_role_agent_when_available(self):
        router = load_router()
        with tempfile.TemporaryDirectory() as tmp:
            routing = router.load_model_routing(user_config_path=Path(tmp) / "missing.json")

            request = router.build_spawn_request(
                "planner",
                "Draft the requirement.",
                available_agent_types={"planner", "default"},
                routing=routing,
            )

        self.assertEqual("planner", request["agent_type"])
        self.assertEqual("gpt-5.6-terra", request["model"])
        self.assertEqual("medium", request["reasoning_effort"])
        self.assertNotIn("service_tier", request)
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

    def test_build_spawn_request_injects_resolved_startup_info(self):
        router = load_router()
        routing = router.normalize_json_routing(
            {
                "version": 1,
                "roles": {
                    "planner": {
                        "model": "planner-model",
                        "reasoning_effort": "high",
                    }
                },
            }
        )

        request = router.build_spawn_request(
            "planner",
            "Draft the requirement.",
            available_agent_types={"planner", "default"},
            routing=routing,
        )

        message = request["message"]
        self.assertIn("[Concord startup info]", message)
        self.assertIn("[Concord Info] planner | planner-model | high", message)
        self.assertIn("负责澄清需求、限定范围并形成需求记录。", message)
        self.assertIn("first standalone visible status message", message)
        self.assertIn("exactly once", message)
        self.assertLess(message.index("[Concord startup info]"), message.index("Draft the requirement."))

    def test_build_spawn_request_uses_default_for_missing_reasoning_effort(self):
        router = load_router()
        routing = router.normalize_json_routing(
            {"version": 1, "roles": {"planner": {"model": "planner-model"}}}
        )

        request = router.build_spawn_request(
            "planner",
            "Draft the requirement.",
            available_agent_types={"planner", "default"},
            routing=routing,
        )

        self.assertIn(
            "[Concord Info] planner | planner-model | default",
            request["message"],
        )

    def test_validate_model_routing_rejects_unknown_fields(self):
        router = load_router()

        with self.assertRaisesRegex(ValueError, "service_tier"):
            router.normalize_json_routing(
                {
                    "version": 1,
                    "roles": {
                        "planner": {
                            "model": "gpt-5.6-sol",
                            "service_tier": "priority",
                        }
                    },
                }
            )

    def test_normalize_accepts_one_to_four_profiles_for_reviewer_roles(self):
        router = load_router()
        routing = {
            "version": 1,
            "roles": {
                "plan-reviewer": [{"model": f"plan-{index}"} for index in range(1, 5)],
                "code-reviewer": [{"model": "code-only", "reasoning_effort": "high"}],
            },
        }

        normalized = router.normalize_json_routing(routing)

        self.assertEqual(4, len(normalized["roles"]["plan-reviewer"]))
        self.assertEqual("code-only", normalized["roles"]["code-reviewer"][0]["model"])

    def test_normalize_rejects_profile_arrays_for_non_reviewer_roles(self):
        router = load_router()

        with self.assertRaisesRegex(ValueError, "planner.*array"):
            router.normalize_json_routing(
                {"version": 1, "roles": {"planner": [{"model": "planner-a"}]}}
            )

    def test_normalize_rejects_invalid_reviewer_pool_sizes(self):
        router = load_router()

        for profiles in ([], [{"model": f"review-{index}"} for index in range(5)]):
            with self.subTest(size=len(profiles)):
                with self.assertRaisesRegex(ValueError, "1 to 4"):
                    router.normalize_json_routing(
                        {"version": 1, "roles": {"plan-reviewer": profiles}}
                    )

    def test_normalize_rejects_duplicate_reviewer_profiles(self):
        router = load_router()

        with self.assertRaisesRegex(ValueError, "duplicate"):
            router.normalize_json_routing(
                {
                    "version": 1,
                    "roles": {
                        "code-reviewer": [
                            {"model": "same", "reasoning_effort": "high"},
                            {"model": "same", "reasoning_effort": "high"},
                        ]
                    },
                }
            )

    def test_resolve_role_profiles_expands_pool_and_singular_api_uses_first(self):
        router = load_router()
        routing = router.normalize_json_routing(self.reviewer_pool_routing())

        profiles, warnings = router.resolve_role_profiles("plan-reviewer", routing)
        profile, singular_warnings = router.resolve_role_profile("plan-reviewer", routing)

        self.assertEqual(["review-a", "review-b"], [item.model for item in profiles])
        self.assertEqual(["plan-reviewer", "plan-reviewer"], [item.role for item in profiles])
        self.assertEqual([], warnings)
        self.assertEqual("review-a", profile.model)
        self.assertEqual(warnings, singular_warnings)

    def test_resolve_role_profiles_rejects_raw_pool_for_non_review_role(self):
        router = load_runtime_model_routing()
        with self.assertRaisesRegex(ValueError, "does not support"):
            router.resolve_role_profiles(
                "implementer",
                {"version": 1, "roles": {"implementer": [{"model": "writer"}]}},
            )
    def test_build_spawn_requests_expands_pool_and_singular_api_uses_first(self):
        router = load_router()
        routing = router.normalize_json_routing(self.reviewer_pool_routing())

        requests = router.build_spawn_requests(
            "code-reviewer",
            "Review the diff.",
            available_agent_types={"code-reviewer", "default"},
            routing=routing,
        )
        request = router.build_spawn_request(
            "code-reviewer",
            "Review the diff.",
            available_agent_types={"code-reviewer", "default"},
            routing=routing,
        )

        self.assertEqual(["code-a", "code-b"], [item["model"] for item in requests])
        self.assertTrue(all(item["agent_type"] == "code-reviewer" for item in requests))
        self.assertEqual("code-a", request["model"])

    def test_reviewer_pool_injects_each_profile_into_its_own_startup_info(self):
        router = load_router()
        routing = router.normalize_json_routing(self.reviewer_pool_routing())

        requests = router.build_spawn_requests(
            "code-reviewer",
            "Review the diff.",
            available_agent_types={"code-reviewer", "default"},
            routing=routing,
        )

        self.assertIn("[Concord Info] code-reviewer | code-a | high", requests[0]["message"])
        self.assertIn("[Concord Info] code-reviewer | code-b | xhigh", requests[1]["message"])
        self.assertNotIn("code-b | xhigh", requests[0]["message"])
        self.assertNotIn("code-a | high", requests[1]["message"])

    def test_fallback_spawn_keeps_role_prompt_after_startup_info(self):
        router = load_router()

        request = router.build_spawn_request(
            "plan-reviewer",
            "Review the plan.",
            available_agent_types={"default"},
        )

        message = request["message"]
        self.assertIn("[Concord Info] plan-reviewer | gpt-5.6-sol | high", message)
        self.assertIn("[Concord role prompt fallback: plan-reviewer]", message)
        self.assertLess(
            message.index("[Concord startup info]"),
            message.index("[Concord role prompt fallback: plan-reviewer]"),
        )

    def test_unknown_role_uses_actual_fallback_model_and_generic_description(self):
        router = load_router()
        routing = router.normalize_json_routing(
            {
                "version": 1,
                "roles": {
                    "default": {
                        "model": "fallback-model",
                        "reasoning_effort": "medium",
                    }
                },
            }
        )

        request = router.build_spawn_request(
            "unknown-role",
            "Run the assigned task.",
            available_agent_types={"default"},
            routing=routing,
        )

        self.assertIn(
            "[Concord Info] unknown-role | fallback-model | medium",
            request["message"],
        )
        self.assertIn("负责执行分配的 Concord 角色任务。", request["message"])

    def test_build_spawn_requests_for_assurance_trims_reviewer_pool_in_light_mode(self):
        router = load_router()
        routing = router.normalize_json_routing(self.reviewer_pool_routing())

        light = router.build_spawn_requests_for_assurance(
            "code-reviewer",
            "Review the diff.",
            "light",
            available_agent_types={"code-reviewer", "default"},
            routing=routing,
        )
        strict = router.build_spawn_requests_for_assurance(
            "code-reviewer",
            "Review the diff.",
            "strict",
            available_agent_types={"code-reviewer", "default"},
            routing=routing,
        )
        implementer = router.build_spawn_requests_for_assurance(
            "implementer",
            "Implement it.",
            "strict",
            available_agent_types={"implementer", "default"},
            routing=routing,
        )

        self.assertEqual(["code-a"], [item["model"] for item in light])
        self.assertEqual(["code-a", "code-b"], [item["model"] for item in strict])
        self.assertEqual(1, len(implementer))

    def test_model_cli_outputs_plural_keys_for_reviewer_pools(self):
        router = load_runtime_model_routing()
        routing = router.normalize_json_routing(self.reviewer_pool_routing())
        original_loader = router.load_model_routing
        router.load_model_routing = lambda: routing
        try:
            role_output = io.StringIO()
            with redirect_stdout(role_output):
                self.assertEqual(0, router.main(["model_routing.py", "role", "plan-reviewer"]))
            spawn_output = io.StringIO()
            with redirect_stdout(spawn_output):
                self.assertEqual(
                    0,
                    router.main(["model_routing.py", "spawn", "code-reviewer", "Review it."]),
                )
        finally:
            router.load_model_routing = original_loader

        role_payload = json.loads(role_output.getvalue())
        spawn_payload = json.loads(spawn_output.getvalue())
        self.assertEqual(["review-a", "review-b"], [item["model"] for item in role_payload["profiles"]])
        self.assertEqual(["code-a", "code-b"], [item["model"] for item in spawn_payload["requests"]])

    def test_model_cli_preserves_plural_shape_for_one_profile_array(self):
        router = load_runtime_model_routing()
        routing = router.normalize_json_routing(
            {
                "version": 1,
                "roles": {
                    "code-reviewer": [{"model": "only-reviewer"}],
                    "default": {"model": "fallback"},
                },
            }
        )
        original_loader = router.load_model_routing
        router.load_model_routing = lambda: routing
        try:
            role_output = io.StringIO()
            with redirect_stdout(role_output):
                router.main(["model_routing.py", "role", "code-reviewer"])
            spawn_output = io.StringIO()
            with redirect_stdout(spawn_output):
                router.main(
                    ["model_routing.py", "spawn", "code-reviewer", "Review it."]
                )
        finally:
            router.load_model_routing = original_loader

        self.assertIn("profiles", json.loads(role_output.getvalue()))
        self.assertIn("requests", json.loads(spawn_output.getvalue()))

    def test_parse_repeated_reviewer_role_builds_profile_array(self):
        router = load_router()

        payload = router.parse_natural_language_routing(
            "plan-reviewer uses review-a high, plan-reviewer uses review-b medium"
        )

        self.assertEqual(
            ["review-a", "review-b"],
            [item["model"] for item in payload["roles"]["plan-reviewer"]],
        )

    def test_extract_json_block_from_natural_language_apply_request(self):
        router = load_router()

        payload = router.extract_json_payload(
            """
            帮我把 Concord 模型配置改成这样：
            ```json
            {"version": 1, "roles": {"planner": {"model": "custom", "reasoning_effort": "high"}}}
            ```
            """
        )

        self.assertEqual("custom", payload["roles"]["planner"]["model"])

    def test_parse_clear_natural_language_routing_preview(self):
        router = load_router()

        payload = router.parse_natural_language_routing(
            "planner 用 gpt-5.6-sol high，implementer 用 gpt-5.6-terra medium，summarizer 用 gpt-5.6-luna low"
        )

        self.assertEqual("gpt-5.6-sol", payload["roles"]["planner"]["model"])
        self.assertEqual("high", payload["roles"]["planner"]["reasoning_effort"])
        self.assertEqual("gpt-5.6-terra", payload["roles"]["implementer"]["model"])
        self.assertEqual("medium", payload["roles"]["implementer"]["reasoning_effort"])
        self.assertEqual("gpt-5.6-luna", payload["roles"]["summarizer"]["model"])

    def test_apply_model_routing_writes_backup_when_existing_file_present(self):
        router = load_router()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "models.json"
            target.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "roles": {
                            "planner": {"model": "old", "reasoning_effort": "low"}
                        },
                    }
                ),
                encoding="utf-8",
            )
            new_routing = {
                "version": 1,
                "roles": {
                    "planner": {"model": "new", "reasoning_effort": "high"}
                },
            }

            result = router.apply_model_routing(new_routing, target)

            self.assertEqual("new", json.loads(target.read_text(encoding="utf-8"))["roles"]["planner"]["model"])
            self.assertTrue(result["backup_path"])
            self.assertTrue(Path(result["backup_path"]).exists())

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
