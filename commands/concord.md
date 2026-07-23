Start, continue, or manage the Concord workflow in Codex.

Concord uses one user-facing command shape:

```text
concord <subcommand> [arguments]
```

When no subcommand is provided, continue the focused requirement or start the main workflow.

## Input Modes

For user-facing subcommands, accept:

- Strict subcommand input, such as `concord link add 用户服务 <path>`.
- Structured blocks, such as JSON or a clear table in the user message.
- Natural language, such as "把 planner 改成 sol high，implementer 改成 terra medium".

If the input clearly says to apply/write/update, perform the change after validation. If the user only asks whether a configuration is valid, preview and do not write. If natural language is ambiguous, show the interpreted action and stop for confirmation.

## Subcommands

| Subcommand | Behavior |
|---|---|
| `concord` | Continue the focused requirement or start the main workflow. |
| `concord new "<request>"` | Create a new requirement, classify its size, and enter requirement clarification. |
| `concord continue` | Continue the focused requirement. |
| `concord list` | List requirements from `.concord/state.md` and `docs/concord/CONCORD.md`. |
| `concord focus <seq\|GUID\|name>` | Switch the focused requirement. |
| `concord review` | Spawn or act as `code-reviewer` for the current diff/requirement. |
| `concord summary` | Spawn or act as `summarizer` for the focused requirement. |
| `concord rollback <phase>` | Reopen or roll back the focused requirement to a previous phase. |
| `concord model` | Show current role model routing. |
| `concord model apply` | Extract JSON or clear natural language from the user message, validate it, and write `~/.codex/concord/models.json`. |
| `concord model apply-file <path>` | Validate and apply a JSON model routing file. |
| `concord model role <role>` | Resolve one role model. |
| `concord model spawn <role> <task>` | Preview the `spawn_agent` request. |
| `concord link` | List project-level external projects and local resolution status. |
| `concord link add <name> <path>` | Add a project-level external project; docs get name/key only, local JSON gets path. |
| `concord link scan` | Scan ancestor sibling folders and update `.concord/links.local.json`. |
| `concord link resolve <name\|key>` | Resolve a project-level external project to a local path. |
| `concord standard` | Show review standards precedence and active files. |
| `concord standard edit` | Create or update `.concord/review-standards.md`. |
| `concord resolve` | Maintenance command for requirement index or sequence conflicts. |
| `concord decision-test` | Development command for DP1-DP4 soft-pause behavior. |

## Model Apply Contract

Model routing JSON supports only `model` and optional `reasoning_effort`.

```json
{
  "version": 1,
  "roles": {
    "planner": {
      "model": "gpt-5.6-sol",
      "reasoning_effort": "high"
    }
  }
}
```

Reject unsupported fields such as `service_tier`, `access`, or `permissions`; read-only behavior is role discipline, not hard Codex permission routing.

## Workflow

1. If the project is not initialized, create `.concord/project.md`, `.concord/state.md`, and `docs/concord/CONCORD.md`.
2. Load `.concord/state.md` and identify `focus_requirement`.
3. If this is a new request, classify it as S/M/L/XL and create requirement metadata under `docs/concord/<seq>_<name>_<S/M/L/XL>/`.
4. Resolve role models through `~/.codex/concord/models.json`, with legacy `models.toml` fallback.
5. Use Codex multi-agent support for Concord roles: `planner`, `plan-reviewer`, `implementer`, `code-reviewer`, and `summarizer`.
6. For M/L/XL work, stop at DP1/DP2/DP3/DP4 and wait for explicit user confirmation.
7. After each phase, update `.concord/state.md` and the requirement metadata document named `<name>.md`.

Do not run the full lifecycle in one pass. Stop whenever user confirmation is required.
