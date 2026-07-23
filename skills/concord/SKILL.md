---
name: concord
description: Use when the user starts, continues, reviews, configures, or manages a Concord workflow in Codex.
---

# Concord

Concord has one daily user entrypoint:

```text
concord <subcommand> [arguments]
```

No subcommand means start or continue the focused requirement.

## Input Modes

For user-facing subcommands, support three input modes:

- Strict subcommand: `concord link add 用户服务 <path>`.
- Structured block: JSON or a clear table in the user message.
- Natural language: "把 planner 改成 sol high，implementer 改成 terra medium".

If the user clearly says apply/write/update, validate and perform the change. If the user asks whether something is valid, preview only. If the interpretation is ambiguous, show the interpreted action and stop for confirmation.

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

## Model Apply

Model routing is JSON at `~/.codex/concord/models.json`. Defaults live in `references/codex-model-routing.json`.

Valid role config fields:

- `model`
- `reasoning_effort`

Reject unsupported fields such as `service_tier`, `access`, or `permissions`. Read-only review behavior is role discipline, not a hard Codex permission field.

Write behavior:

1. Extract JSON from the user message, or convert clear natural language into the same JSON shape.
2. Validate role names and allowed fields.
3. Back up existing `models.json`.
4. Write the new JSON.
5. Show final role -> model mapping.

## Workflow

1. If the project is not initialized, create `.concord/project.md`, `.concord/state.md`, and `docs/concord/CONCORD.md`.
2. Read `.concord/state.md` and identify the focused requirement.
3. For a new request, classify it as S/M/L/XL and create requirement metadata under `docs/concord/<seq>_<name>_<S/M/L/XL>/`.
4. Resolve role models through `~/.codex/concord/models.json`, with legacy `models.toml` fallback.
5. Use Codex multi-agent support for Concord roles:
   - `planner`
   - `plan-reviewer`
   - `implementer`
   - `code-reviewer`
   - `summarizer`
6. For M/L/XL work, stop at DP1/DP2/DP3/DP4 and wait for explicit user confirmation.
7. Update `.concord/state.md` and the focused requirement metadata document named `<name>.md` after each phase.

Do not run the full lifecycle in one pass. Stop whenever user confirmation is required.
