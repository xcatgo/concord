# Concord Framework Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Concord install and run with a deterministic Python runtime, JSON state source, safer installer upgrades, and consistent read-only review contracts.

**Architecture:** Add `runtime/concord_runtime/` as the shared implementation package. Keep `scripts/codex_model_router.py` as a compatibility shim, and have installers copy runtime files to `~/.codex/concord/runtime/`.

**Tech Stack:** Python standard library, PowerShell installer, Bash installer, `unittest`.

## Global Constraints

- Do not change default model names or reasoning effort in `references/codex-model-routing.json`.
- Do not add third-party Python dependencies.
- `.concord/state.json` is the only machine-readable state source.
- `commands/concord.md` is a compatibility forwarder; `skills/concord/SKILL.md` is the protocol source.
- `code-reviewer` remains read-only and returns findings only.
- Installer cleanup may only remove Concord-owned files recorded in a manifest or explicit legacy entrypoints.
- Work is in the current checkout because Git branch/worktree creation was not approved.

---

## File Structure

- Create `runtime/concord_runtime/__init__.py`: package exports and version.
- Create `runtime/concord_runtime/model_routing.py`: model routing logic moved from the compatibility script.
- Create `runtime/concord_runtime/state.py`: JSON state validation, transitions, rollback, atomic writes, and legacy migration.
- Create `runtime/concord_runtime_cli.py`: CLI for `model` and `state` subcommands.
- Modify `scripts/codex_model_router.py`: compatibility wrapper that delegates to runtime.
- Modify `scripts/codex_installer_config.py`: exact `multi_agent` key handling, atomic writes, backup collision protection.
- Modify `scripts/install.ps1` and `scripts/install.sh`: copy runtime, stop writing global `config.json`, write/read manifest, cleanup obsolete owned files.
- Modify `skills/concord/SKILL.md`, `commands/concord.md`, `references/state-schema.md`, `references/workflow-guide.md`, `references/model-mapping.md`, `INSTALL.md`, `README.md`, `README.zh-CN.md`, and `skills/install-concord/SKILL.md`: align docs with runtime and state contracts.
- Add tests under `tests/`: runtime model/state tests, installer manifest tests, and protocol tests.

### Task 1: Runtime Model Routing

**Files:**
- Create: `runtime/concord_runtime/__init__.py`
- Create: `runtime/concord_runtime/model_routing.py`
- Create: `runtime/concord_runtime_cli.py`
- Modify: `scripts/codex_model_router.py`
- Modify: `tests/test_codex_model_router.py`

**Interfaces:**
- Consumes: `references/codex-model-routing.json`, optional `~/.codex/concord/models.json`, optional legacy `models.toml`.
- Produces: `load_model_routing()`, `resolve_role_profile()`, `build_spawn_request()`, `apply_model_routing()`, `main(argv)`.

- [ ] **Step 1: Write failing runtime import tests**

```python
def test_runtime_model_routing_loads_defaults_from_explicit_repo_root(self):
    runtime = load_runtime_model_routing()
    routing = runtime.load_model_routing(repo_root=ROOT, user_config_path=Path("missing.json"))
    profile, warnings = runtime.resolve_role_profile("planner", routing)
    self.assertEqual("gpt-5.6-terra", profile.model)
    self.assertEqual([], warnings)
```

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_codex_model_router.CodexModelRouterTests.test_runtime_model_routing_loads_defaults_from_explicit_repo_root -v`
Expected: FAIL because `runtime/concord_runtime/model_routing.py` does not exist.

- [ ] **Step 3: Move model routing implementation into runtime**

Move the current script logic to `runtime/concord_runtime/model_routing.py`, add `repo_root` support to `load_model_routing()`, and keep public function names unchanged.

- [ ] **Step 4: Make compatibility script delegate**

Replace `scripts/codex_model_router.py` with an import shim that prepends `runtime/` to `sys.path` and calls `concord_runtime.model_routing.main(sys.argv)`.

- [ ] **Step 5: Verify GREEN**

Run: `python -m unittest tests.test_codex_model_router -v`
Expected: all model routing tests pass.

### Task 2: JSON State Runtime

**Files:**
- Create: `runtime/concord_runtime/state.py`
- Modify: `runtime/concord_runtime_cli.py`
- Add: `tests/test_concord_state_runtime.py`

**Interfaces:**
- Consumes: `.concord/state.json` and explicit legacy `.concord/state.md`.
- Produces: `initial_state()`, `load_state()`, `write_state()`, `transition()`, `rollback()`, `migrate_state_md()`, CLI `state init/read/transition/rollback/migrate`.

- [ ] **Step 1: Write failing state tests**

```python
def test_transition_rejects_revision_conflict(self):
    state = runtime_state.initial_state()
    requirement = runtime_state.new_requirement("Demo", "S", "docs/concord/0001_Demo_S")
    state["requirements"].append(requirement)
    state["focus_requirement"] = requirement["guid"]
    path = self.root / ".concord" / "state.json"
    runtime_state.write_state(path, state, expected_revision=0)
    with self.assertRaisesRegex(ValueError, "revision conflict"):
        runtime_state.transition(path, requirement["guid"], "READY_TO_IMPLEMENT", expected_revision=0)
```

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_concord_state_runtime -v`
Expected: FAIL because state runtime does not exist.

- [ ] **Step 3: Implement schema and atomic writer**

Implement version, revision, focus, duplicate GUID/seq, tier, phase, and path validation. Write with same-directory temp file, `flush`, `os.fsync`, and `os.replace`.

- [ ] **Step 4: Implement transition, rollback, and migration**

Support S/M/L/XL legal paths, rollback to earlier phase with reason, explicit archived rollback, and documented legacy `state.md` YAML subset migration.

- [ ] **Step 5: Verify GREEN**

Run: `python -m unittest tests.test_concord_state_runtime -v`
Expected: all state runtime tests pass.

### Task 3: Installer Runtime Copy And Manifest Cleanup

**Files:**
- Modify: `scripts/install.ps1`
- Modify: `scripts/install.sh`
- Modify: `scripts/codex_installer_config.py`
- Modify: `tests/test_codex_installer_config.py`
- Modify: `tests/test_installers.py`

**Interfaces:**
- Consumes: previous `~/.codex/concord/manifest.json`.
- Produces: installed runtime at `~/.codex/concord/runtime/`, new manifest, and cleaned obsolete owned files.

- [ ] **Step 1: Write failing installer tests**

```python
def test_multi_agent_preview_is_preserved(self):
    helper = load_config_helper()
    updated = helper.ensure_multi_agent_enabled("[features]\nmulti_agent_preview = false\n")
    self.assertIn("multi_agent_preview = false", updated)
    self.assertIn("multi_agent = true", updated)
```

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_codex_installer_config -v`
Expected: FAIL because `multi_agent_preview` is rewritten.

- [ ] **Step 3: Fix config helper**

Match only `multi_agent` using `stripped.split("=", 1)[0].strip() == "multi_agent"`, add atomic write and backup names with microseconds.

- [ ] **Step 4: Add real temporary install tests**

Run PowerShell installer with a temporary `CODEX_HOME` override and assert runtime files exist, global `config.json` is not created, manifest exists, and obsolete manifest-owned files are removed.

- [ ] **Step 5: Implement installer changes**

Add optional `CODEX_HOME`/`CONCORD_CODEX_HOME` override for tests, copy runtime, write manifest, clean obsolete owned files, preserve user files, and update dry-run text.

- [ ] **Step 6: Verify GREEN**

Run: `python -m unittest tests.test_codex_installer_config tests.test_installers -v`
Expected: all installer tests pass or Bash temporary install skips only when WSL is unavailable.

### Task 4: Protocol And Role Contract Cleanup

**Files:**
- Modify: `agents/code-reviewer.md`
- Modify: `commands/concord.md`
- Modify: `skills/concord/SKILL.md`
- Modify: `references/state-schema.md`
- Modify: `references/workflow-guide.md`
- Modify: `references/model-mapping.md`
- Modify: `skills/install-concord/SKILL.md`
- Modify: `INSTALL.md`
- Modify: `README.md`
- Modify: `README.zh-CN.md`
- Modify: `tests/test_codex_entrypoint_skills.py`
- Modify: `tests/test_validate_concord.py`

**Interfaces:**
- Consumes: runtime CLI contract and state runtime contract.
- Produces: docs that no longer direct agents to write `state.md` or reviewer files.

- [ ] **Step 1: Write failing protocol tests**

```python
def test_code_reviewer_contract_is_read_only(self):
    text = (ROOT / "agents" / "code-reviewer.md").read_text(encoding="utf-8").lower()
    self.assertNotIn("write the structured review", text)
    self.assertIn("return findings", text)
```

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_codex_entrypoint_skills tests.test_validate_concord -v`
Expected: FAIL because docs still mention `state.md` as active state and reviewer writes reports.

- [ ] **Step 3: Update docs**

Make the skill the protocol source, make command a forwarder, update `state.json` docs, and make installer docs say global `config.json` is no longer created.

- [ ] **Step 4: Verify GREEN**

Run: `python -m unittest tests.test_codex_entrypoint_skills tests.test_validate_concord -v`
Expected: all protocol tests pass.

### Task 5: Full Verification

**Files:**
- No new production files unless failures expose a missing covered requirement.

**Interfaces:**
- Consumes: all prior tasks.
- Produces: verified working tree.

- [ ] **Step 1: Run unit tests**

Run: `python -m unittest -v`
Expected: all tests pass, with Bash tests skipped only for missing WSL/Bash.

- [ ] **Step 2: Run static validator**

Run: `python scripts/validate-concord.py`
Expected: `Concord validation passed.`

- [ ] **Step 3: Run Python compile check**

Run: `python -m py_compile scripts/validate-concord.py scripts/codex_model_router.py scripts/codex_installer_config.py runtime/concord_runtime_cli.py runtime/concord_runtime/model_routing.py runtime/concord_runtime/state.py`
Expected: exit code 0.

- [ ] **Step 4: Run installer dry-run and whitespace check**

Run: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun`
Expected: exit code 0 and runtime copy appears in output.

Run: `git diff --check`
Expected: exit code 0.
