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

    def test_concord_dispatcher_keeps_only_maintenance_subcommands(self):
        text = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")

        for subcommand in (
            "concord list",
            "concord focus",
            "concord config",
            "concord config language",
            "concord rollback",
            "concord model apply",
            "concord link scan",
            "concord standard",
            "concord resolve",
        ):
            self.assertIn(subcommand, text)
        for lifecycle_command in (
            "concord new",
            "concord continue",
            "concord review",
            "concord summary",
        ):
            self.assertNotIn(lifecycle_command, text)

    def test_natural_language_workflow_requires_deterministic_agent_handoff(self):
        text = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")

        self.assertIn("state next-action", text)
        self.assertIn("state requirement next-seq", text)
        self.assertIn("state requirement add", text)
        self.assertIn("state lock recover", text)
        self.assertIn("spawn_agent", text)
        self.assertIn("planner", text)
        self.assertIn("plan-reviewer", text)
        self.assertIn("implementer", text)
        self.assertIn("code-reviewer", text)
        self.assertIn("summarizer", text)
        self.assertIn("DP1", text)
        self.assertIn("DP4", text)
        self.assertIn("Do not ask the user to invoke Concord again", text)

    def test_planner_outputs_assurance_signals_for_runtime_decision(self):
        planner = (ROOT / "agents" / "planner.md").read_text(encoding="utf-8")
        skill = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")
        template = (ROOT / "references" / "requirement-doc-template.md").read_text(
            encoding="utf-8"
        )

        for phrase in (
            "requested_assurance",
            "risk_signals",
            "recommended_assurance",
        ):
            self.assertIn(phrase, planner)
            self.assertIn(phrase, template)
        self.assertIn("runtime decision is authoritative", skill)
        self.assertIn("planner recommendation", skill)

    def test_maintenance_work_package_protocol_is_explicit(self):
        skill = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")
        template = (ROOT / "references" / "requirement-doc-template.md").read_text(
            encoding="utf-8"
        )
        schema = (ROOT / "references" / "state-schema.md").read_text(encoding="utf-8")

        for phrase in (
            "maintenance work package",
            "bounded backlog",
            "freeze the batch",
            "must not silently expand",
        ):
            self.assertIn(phrase, skill)
        self.assertIn("workflow_type", template)
        self.assertIn("维护型工作包", template)
        self.assertIn("workflow_type: standard|maintenance_package", schema)
        self.assertIn("state maintenance batch freeze", schema)
        self.assertIn("state maintenance discover", schema)
        self.assertIn("state maintenance item split", schema)

    def test_phase_documents_require_toc_and_summary_records_commits(self):
        for path in (
            ROOT / "agents" / "planner.md",
            ROOT / "agents" / "plan-reviewer.md",
            ROOT / "agents" / "implementer.md",
            ROOT / "agents" / "code-reviewer.md",
            ROOT / "agents" / "summarizer.md",
            ROOT / "references" / "requirement-doc-template.md",
        ):
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertIn("## 目录", text)

        for path in (
            ROOT / "agents" / "planner.md",
            ROOT / "agents" / "plan-reviewer.md",
            ROOT / "agents" / "implementer.md",
            ROOT / "agents" / "code-reviewer.md",
            ROOT / "agents" / "summarizer.md",
            ROOT / "references" / "requirement-doc-template.md",
        ):
            with self.subTest(numbered_content=path):
                text = path.read_text(encoding="utf-8")
                self.assertRegex(text, r"(REQ-001|AC-001|TASK-001|FINDING-001)")

        summarizer = (ROOT / "agents" / "summarizer.md").read_text(encoding="utf-8")
        skill = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("commit hash", summarizer)
        self.assertIn("do not list committed files", summarizer)
        self.assertIn("summary document", skill)

    def test_concord_dispatcher_requires_configured_document_language(self):
        text = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")

        self.assertIn(".concord/config.json", text)
        self.assertIn(".concord/config.local.json", text)
        self.assertIn('"language": "cn"', text)
        self.assertIn("All generated workflow documents must follow", text)
        self.assertIn("config read", text)
        self.assertIn("config write", text)

    def test_code_reviewer_contract_is_read_only(self):
        text = (ROOT / "agents" / "code-reviewer.md").read_text(encoding="utf-8").lower()

        self.assertIn("read-only", text)
        self.assertIn("return findings", text)
        self.assertNotIn("write the structured review", text)

    def test_communication_contract_keeps_facts_and_constraints_authoritative(self):
        text = (ROOT / "references" / "communication-principles.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("Objective facts and hard constraints take precedence", text)
        self.assertIn("must not be overridden by agreement", text)

        for role in ("planner", "plan-reviewer", "implementer", "code-reviewer", "summarizer"):
            with self.subTest(role=role):
                role_text = (ROOT / "agents" / f"{role}.md").read_text(encoding="utf-8")
                self.assertIn("Objective facts and hard constraints", role_text)

    def test_review_protocol_defines_parallel_evidence_based_consensus(self):
        skill = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")
        plan_reviewer = (ROOT / "agents" / "plan-reviewer.md").read_text(encoding="utf-8")
        code_reviewer = (ROOT / "agents" / "code-reviewer.md").read_text(encoding="utf-8")

        for phrase in (
            "primary plan reviewer writes the plan first",
            "parallel read-only secondary reviews",
            "All code reviews run in parallel",
            "validate cited evidence",
            "set-union merge",
            "retry once",
            "maximum of three plan-review rounds",
            "Implementation remains serial",
            "after the retry fails, block",
            "review aggregate",
        ):
            self.assertIn(phrase, skill)

        self.assertIn("primary plan reviewer", plan_reviewer)
        self.assertIn("read-only secondary reviewer", plan_reviewer)
        self.assertIn("maximum of three plan-review rounds", plan_reviewer)
        self.assertIn("run in parallel", code_reviewer)
        self.assertIn("evidence", code_reviewer)

    def test_approved_review_requires_commit_confirmation_and_never_pushes(self):
        skill = (ROOT / "skills" / "concord" / "SKILL.md").read_text(encoding="utf-8")

        for phrase in (
            "configured document language",
            "Conventional Commit",
            "50 characters or fewer",
            "current requirement files",
            "explicit user confirmation",
            "Never push automatically",
            "state commit propose",
            "git inspect",
            "git execute",
        ):
            self.assertIn(phrase, skill)

    def test_public_docs_explain_review_and_git_protocol(self):
        english = (ROOT / "README.md").read_text(encoding="utf-8")
        chinese = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
        workflow = (ROOT / "references" / "workflow-guide.md").read_text(encoding="utf-8")

        self.assertIn("primary reviewer", english)
        self.assertIn("never pushes automatically", english.lower())
        self.assertIn("主审", chinese)
        self.assertIn("绝不自动 push", chinese)
        self.assertIn("证据", workflow)
        self.assertIn("最多三轮", workflow)

    def test_all_agent_contracts_leave_state_to_main_session(self):
        for role in ("planner", "plan-reviewer", "implementer", "code-reviewer", "summarizer"):
            with self.subTest(role=role):
                text = (ROOT / "agents" / f"{role}.md").read_text(encoding="utf-8")
                self.assertNotIn(".concord/state.json", text)
                self.assertNotIn(".concord/project.md", text)
                self.assertIn("Do not edit `.concord/state.md`", text)
                self.assertIn("docs/concord/CONCORD.md", text)

    def test_all_agents_emit_injected_startup_info_first_and_once(self):
        for role in ("planner", "plan-reviewer", "implementer", "code-reviewer", "summarizer"):
            with self.subTest(role=role):
                text = (ROOT / "agents" / f"{role}.md").read_text(encoding="utf-8")
                self.assertIn("## Startup Info", text)
                self.assertIn("first standalone visible status message", text)
                self.assertIn("exactly once", text)
                self.assertIn("do not infer or alter the model", text)
                self.assertIn(f"[Concord Info] {role} | unknown | default", text)

    def test_spawn_protocol_preserves_router_startup_info_message(self):
        for path in (
            ROOT / "skills" / "concord" / "SKILL.md",
            ROOT / "references" / "workflow-guide.md",
        ):
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertIn("[Concord startup info]", text)
                self.assertIn("model spawn", text)
                self.assertIn("pass the returned `message` unchanged", text)

    def test_command_entrypoint_explains_natural_language_usage(self):
        text = (ROOT / "commands" / "concord.md").read_text(encoding="utf-8")

        self.assertIn("skills/concord/SKILL.md", text)
        self.assertIn("concord, add", text.lower())
        self.assertIn("plain natural language", text.lower())
        self.assertIn("maintenance", text.lower())
        self.assertNotIn("concord new", text)

    def test_project_archive_template_is_detailed_and_project_md_is_obsolete(self):
        archive = (ROOT / "docs" / "concord" / "CONCORD.md").read_text(encoding="utf-8")
        for heading in (
            "项目简介",
            "目标与边界",
            "技术栈",
            "依赖库",
            "核心模块",
            "开发命令",
            "需求统计",
            "当前焦点",
            "外部项目",
            "需求索引",
            "近期活动",
        ):
            self.assertIn(heading, archive)

        protocol_files = [
            ROOT / "skills" / "concord" / "SKILL.md",
            ROOT / "commands" / "concord.md",
            ROOT / "references" / "workflow-guide.md",
        ]
        for path in protocol_files:
            self.assertNotIn(".concord/project.md", path.read_text(encoding="utf-8"))

    def test_gitignore_tracks_shared_config_only(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")

        self.assertIn("!.concord/config.json", text)
        self.assertNotIn("!.concord/config.local.json", text)


if __name__ == "__main__":
    unittest.main()
