# Concord

Concord is a Codex-only multi-agent workflow plugin. It keeps the original Concord discipline: five roles, demand lifecycle documents, intent locks, decision pauses, implementation constraints, and review standards.

The new runtime direction is simple:

- Codex is the only supported host.
- Roles are platform-neutral prompts under `agents/`.
- Model selection happens at spawn time through Codex runtime model routing.
- The installer deploys Concord into `~/.codex/`.
- Multi-agent orchestration uses Codex `spawn_agent` requests.

## Architecture

Concord has three layers.

| Layer | Purpose |
|---|---|
| Core workflow | S/M/L/XL triage, lifecycle state, requirement documents, decision points, intent locks, constraints, review rules |
| Role registry | `planner`, `plan-reviewer`, `implementer`, `code-reviewer`, `summarizer` prompts without model bindings |
| Codex adapter | Resolves role model profiles and builds spawn requests for Codex |

## Roles

| Role | Runtime profile | Responsibility |
|---|---|---|
| `planner` | `strong` | Clarify demand, define scope, create planning artifacts |
| `plan-reviewer` | `strong` | Challenge the plan before implementation |
| `implementer` | `balanced` | Implement with tests and respect the intent lock |
| `code-reviewer` | `strong` | Review changes; read-only by role discipline |
| `summarizer` | `fast` | Produce compact lifecycle summaries |

The role files do not bind concrete models. The Codex adapter resolves the model when a role is spawned.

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

The installer copies `agents/`, `skills/`, `commands/`, `references/`, and `usr/` into `~/.codex/`. It also creates `~/.codex/concord/models.toml` if it does not already exist, and ensures `~/.codex/config.toml` contains:

```toml
[features]
multi_agent = true
```

Existing user model routing is preserved.

## Model Routing

Default routing lives in `references/codex-model-routing.toml`.

User overrides live at:

```text
~/.codex/concord/models.toml
```

Default profiles:

```toml
[roles]
planner = "strong"
plan-reviewer = "strong"
implementer = "balanced"
code-reviewer = "strong"
summarizer = "fast"
default = "balanced"

[profiles.strong]
model = "gpt-5.6-sol"
reasoning_effort = "high"
service_tier = "priority"

[profiles.balanced]
model = "gpt-5.6-terra"
reasoning_effort = "medium"
service_tier = "priority"

[profiles.fast]
model = "gpt-5.6-luna"
reasoning_effort = "low"
service_tier = "priority"
```

The adapter helper is `scripts/codex_model_router.py`.

It exposes:

- `load_model_routing()`
- `resolve_role_profile(role)`
- `build_spawn_request(role, task, available_agent_types)`

Spawn behavior:

- If Codex exposes an `agent_type` matching the role, Concord uses that role directly.
- If the role is not available, Concord falls back to `default` and injects a role prompt marker into the task message.
- Every spawn request explicitly includes `model`, with optional `reasoning_effort` and `service_tier`.

## Commands

| Command | Purpose |
|---|---|
| `/concord` | Start or continue the main workflow |
| `/concord-review` | Run code review |
| `/concord-summary` | Produce a lifecycle summary |
| `/concord-model` | Inspect or explain Codex model routing |
| `/concord-list` | List active requirement records |
| `/concord-link` | Link repository context to Concord state |
| `/concord-rollback` | Roll back a workflow phase document |
| `/concord-resolve` | Resolve requirement sequence conflicts |
| `/concord-decision-test` | Exercise decision-point behavior |

## Workflow

Concord routes demands by size.

| Tier | Typical scope | Flow |
|---|---|---|
| S | One or two files, no design risk | Implement, test, review |
| M | Small local change | DP1, plan, implement, review |
| L | Cross-module or multi-file change | Full lifecycle with DP1-DP4 |
| XL | Large redesign or subsystem work | Full lifecycle plus repeated review loops |

Decision points:

| Point | Timing | Purpose |
|---|---|---|
| DP1 | Before planning | Confirm the interpreted demand |
| DP2 | After final plan | Confirm design direction |
| DP3 | Before implementation | Confirm implementation readiness |
| DP4 | During large implementation | Confirm each batch before continuing |

Concord uses soft pauses in Codex. The workflow prompt requires the agent to stop, present the decision, and wait for the user's explicit approval before crossing a decision point.

## Project Files

Installed plugin files:

```text
~/.codex/
  agents/
  skills/
  commands/
  references/
  usr/
  concord/models.toml
  config.toml
```

Repository structure:

```text
concord/
  .codex-plugin/plugin.json
  agents/
  commands/
  skills/
  references/
  scripts/
  tests/
  usr/
  docs/
```

Project workflow documents are generated under the target project's `docs/concord/` tree.

## Review Standards

The built-in review standard is `references/review-standards.md`.

User-maintained standards live under `~/.codex/usr/review-standards/`. The team-level file is:

```text
~/.codex/usr/review-standards/_team.md
```

Project-specific standards live at:

```text
.concord/review-standards.md
```

Precedence:

```text
team standard + project standard when present
team standard + global/default standard otherwise
```

## Verification

Recommended checks after changes:

```bash
python -m unittest
python scripts/validate-concord.py
python -m py_compile scripts/validate-concord.py scripts/codex_model_router.py scripts/codex_installer_config.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
bash -n scripts/install.sh
git diff --check
```

## License

MIT
