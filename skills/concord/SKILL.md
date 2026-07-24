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
| `concord list` | List requirements from `.concord/state.json` and `docs/concord/CONCORD.md`. |
| `concord focus <seq\|GUID\|name>` | Switch the focused requirement. |
| `concord config` | Show project Concord configuration from `.concord/config.json`. |
| `concord config language <cn\|en>` | Set generated workflow document language; `cn` is the default. |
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
The deterministic runtime is installed at `~/.codex/concord/runtime/concord_runtime_cli.py`.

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

## Project Config

Project configuration lives at `.concord/config.json` and enters git. If it is missing, create it with:

```json
{
  "version": 1,
  "language": "cn"
}
```

Supported language values:

- `cn`: Chinese. This is the default.
- `en`: English.

`concord config` prints the active project config. `concord config language <cn|en>` updates `.concord/config.json`. Clear natural language such as "把 Concord 文档语言改成中文" or "Concord use English documents" should be interpreted as the same command; ambiguous wording must preview and wait for confirmation.

All generated workflow documents must follow `.concord/config.json`. This includes requirement documents, technical plans, review notes, implementation notes, test plans, acceptance criteria, code review reports, and summaries. With the default `language: cn`, generated document names, headings, and body text must be Chinese except fixed protocol tokens such as `S/M/L/XL`, `GUID`, `DP1`, role names, file paths, commands, and code identifiers.

## Workflow

1. If the project is not initialized, create `.concord/project.md`, `.concord/state.json`, `.concord/config.json`, and `docs/concord/CONCORD.md`.
2. Read `.concord/state.json` and identify the focused requirement.
3. Read `.concord/config.json`; if missing, create the default Chinese config.
4. For a new request, classify it as S/M/L/XL and create requirement metadata under `docs/concord/<seq>_<name>_<S/M/L/XL>/` using the configured document language.
5. Resolve role models through `~/.codex/concord/models.json`, with legacy `models.toml` fallback.
6. Use Codex multi-agent support for Concord roles:
   - `planner`
   - `plan-reviewer`
   - `implementer`
   - `code-reviewer`
   - `summarizer`
7. For M/L/XL work, stop at DP1/DP2/DP3/DP4 and wait for explicit user confirmation.
8. Update `.concord/state.json` through the runtime and update the focused requirement metadata document named `<name>.md` after each phase.

Do not run the full lifecycle in one pass. Stop whenever user confirmation is required.

## State Runtime

`.concord/state.json` is the only machine-readable state source. Human-facing documents are projections and must not be parsed as state.

Use the installed runtime for deterministic operations:

```text
python ~/.codex/concord/runtime/concord_runtime_cli.py state read .concord/state.json
python ~/.codex/concord/runtime/concord_runtime_cli.py state transition .concord/state.json <GUID> <PHASE> --expected-revision <REVISION>
python ~/.codex/concord/runtime/concord_runtime_cli.py state rollback .concord/state.json <GUID> <PHASE> --expected-revision <REVISION> --reason "<reason>"
```

If a legacy `.concord/state.md` exists and `.concord/state.json` is missing, ask the user before running explicit migration:

```text
python ~/.codex/concord/runtime/concord_runtime_cli.py state migrate .concord/state.md .concord/state.json
```

Only the main session may call runtime write operations. Agents must not edit `.concord/state.json` directly.

## Review Reports

`code-reviewer` is read-only and returns findings only. The main session writes those findings to `04代码审核/00代码审核报告.md` when a requirement path exists.
