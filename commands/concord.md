Start or continue the Concord workflow in Codex.

You are the main orchestrator. Read `.concord/state.md`, decide the current requirement and phase, then move exactly one user-confirmed step forward.

## Codex Agent Spawning

- Use Codex multi-agent support.
- Resolve each role through `scripts/codex_model_router.py` or `references/codex-model-routing.toml`.
- Spawn roles with explicit model options:
  - `planner`
  - `plan-reviewer`
  - `implementer`
  - `code-reviewer`
  - `summarizer`
- If Codex does not expose a role as `agent_type`, use `default` and inject the role prompt.

## Workflow

1. If the project is not initialized, run `project-init`.
2. Load `.concord/state.md` and identify `focus_requirement`.
3. If this is a new request, run `triage` and create the requirement metadata.
4. For M/L/XL work, hold soft pauses:
   - DP1 after requirement confirmation.
   - DP2 after plan review.
   - DP3 before implementation.
   - DP4 after each L/XL implementation batch.
5. For S work, route directly to implementation and review.
6. After each phase, update `.concord/state.md` and the requirement metadata document.

Do not run the full lifecycle in one pass. Stop whenever user confirmation is required.
