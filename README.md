# Concord

[English](README.md) | [中文](README.zh-CN.md)

Concord is a Codex-only multi-agent workflow plugin for requirement management, staged planning, implementation discipline, review, and summaries.

The current direction is simple:

- Codex is the only supported host.
- Users remember one daily entrypoint: `concord`.
- Installation uses the separate bootstrap entrypoint: `install-concord`.
- Role prompts live under `agents/` and do not bind models.
- Model routing is JSON and is applied when Concord builds a Codex `spawn_agent` request.

## Architecture

| Layer | Purpose |
|---|---|
| Core workflow | S/M/L/XL triage, lifecycle state, requirement documents, decision points, intent locks, constraints, review rules |
| Role registry | `planner`, `plan-reviewer`, `implementer`, `code-reviewer`, `summarizer` prompts |
| Codex adapter | Resolves per-role JSON model config, builds spawn requests, and runs deterministic runtime operations |

## Daily Command

Use `concord <subcommand> [arguments]`. No subcommand starts or continues the focused requirement.

| Command | Purpose |
|---|---|
| `concord` | Start or continue the focused requirement |
| `concord new "<request>"` | Create a new requirement |
| `concord continue` | Continue current focus |
| `concord list` | List requirements |
| `concord focus <seq\|GUID\|name>` | Switch focus |
| `concord config` | Show project Concord config |
| `concord config language <cn\|en>` | Set generated document language |
| `concord review` | Run read-only code review |
| `concord summary` | Generate a requirement summary |
| `concord rollback <phase>` | Reopen or roll back a phase |
| `concord model` | Show model routing |
| `concord model apply` | Apply JSON model routing from the user message |
| `concord model apply-file <path>` | Apply a JSON model routing file |
| `concord model role <role>` | Resolve one role model |
| `concord model spawn <role> <task>` | Preview a spawn request |
| `concord link` | List project-level external projects |
| `concord link add <name> <path>` | Add an external project |
| `concord link scan` | Scan sibling projects |
| `concord link resolve <name\|key>` | Resolve an external project path |
| `concord standard` | Show review standards |
| `concord standard edit` | Edit project review standards |
| `concord resolve` | Maintenance: fix requirement index conflicts |
| `concord decision-test` | Development: test decision pauses |

User-facing subcommands accept strict commands, structured blocks such as JSON, and natural language when the intent is clear.

## Document Language

Concord writes workflow documents in Chinese by default.

Project language config lives in:

```text
.concord/config.json
```

Default:

```json
{
  "version": 1,
  "language": "cn"
}
```

Use `concord config language cn` for Chinese or `concord config language en` for English. Natural language requests such as "文档都用中文" should be treated as the same setting command when clear.

The language setting applies to generated requirement documents, technical plans, review notes, implementation notes, test plans, acceptance criteria, code review reports, and summaries. Fixed protocol tokens such as `S/M/L/XL`, `GUID`, `DP1`, role names, paths, commands, and code identifiers stay unchanged.

## Install

From the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1
```

or:

```bash
bash scripts/install.sh
```

Dry-run checks:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
```

```bash
bash scripts/install.sh --dry-run
```

The installer copies Concord files and runtime into `~/.codex/`, removes legacy split entrypoints, creates `~/.codex/concord/models.json` if missing, writes `~/.codex/concord/manifest.json`, and ensures `~/.codex/config.toml` contains:

```toml
[features]
multi_agent = true
```

After restart, Codex should show `concord` and `install-concord`.

## Model Routing

Default routing lives in `references/codex-model-routing.json`.

User overrides live at:

```text
~/.codex/concord/models.json
```

The installed runtime lives at:

```text
~/.codex/concord/runtime/concord_runtime_cli.py
```

Each role directly declares `model` and optional `reasoning_effort`:

```json
{
  "version": 1,
  "roles": {
    "planner": {
      "model": "gpt-5.6-terra",
      "reasoning_effort": "medium"
    },
    "implementer": {
      "model": "gpt-5.5",
      "reasoning_effort": "medium"
    }
  }
}
```

Unsupported fields such as `service_tier`, `access`, or `permissions` are rejected. Read-only review is role discipline, not a hard Codex permission field.

Legacy `models.toml` is read only as a migration fallback. New installs write JSON.

## Workflow

| Tier | Typical scope | Flow |
|---|---|---|
| S | One or two files, no design risk | Implement, test, review |
| M | Small local change | DP1, plan, implement, review |
| L | Cross-module or multi-file change | Full lifecycle with DP1-DP4 |
| XL | Large redesign or subsystem work | Full lifecycle plus repeated review loops |

Decision points:

| Point | Timing | Purpose |
|---|---|---|
| DP1 | After requirement confirmation | Confirm interpretation |
| DP2 | After technical plan | Confirm design, boundaries, risks, and acceptance criteria |
| DP3 | Before implementation | Confirm implementation readiness |
| DP4 | During L/XL batches | Confirm batch result and next scope |

## Project Files

Workflow documents are generated under `docs/concord/` in the target project:

```text
docs/concord/
  CONCORD.md
  0001_batch-import-users_L/
    batch-import-users.md
    00需求/
    01技术方案/
    02计划审核/
    03实施/
    04代码审核/
    05总结/
```

The current design documents live under `docs/设计文档/`.

## External Projects

External projects are project-level context:

- `docs/concord/CONCORD.md` stores names, keys, types, and purposes only.
- `.concord/links.local.json` stores local paths and does not enter git.
- `~/.codex/concord/links.json` is an optional personal fallback.
- `concord link scan` walks upward from the current project and inspects each ancestor's direct children.

## Verification

```bash
python -m unittest
python scripts/validate-concord.py
python -m py_compile scripts/validate-concord.py scripts/codex_model_router.py scripts/codex_installer_config.py runtime/concord_runtime_cli.py runtime/concord_runtime/model_routing.py runtime/concord_runtime/state.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
bash -n scripts/install.sh
git diff --check
```

## License

MIT
