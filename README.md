# Concord

[English](README.md) | [中文](README.zh-CN.md)

Concord is a Codex multi-agent workflow for turning natural-language requirements into scoped, reviewable, and traceable engineering changes. It coordinates planning, plan review, implementation, code review, and final summaries while a deterministic runtime owns workflow state and concurrency control.

## What Concord Provides

- One natural-language lifecycle entrypoint.
- `S/M/L/XL` scope classification and explicit intent locks.
- A fixed role chain: `planner -> plan-reviewer -> implementer -> code-reviewer -> summarizer`.
- Decision points DP1-DP4 that keep product and engineering choices with the user.
- A machine-authoritative Markdown state file with optimistic revisions and operation locks.
- Project and requirement documentation under `docs/concord/`.
- Shared project configuration separated from machine-local paths.
- Evidence-based parallel review with serial implementation and explicit Git confirmation.

Concord is for staged engineering work inside Codex. `install-concord` remains the separate installation and upgrade entrypoint.

## Natural-Language Workflow

Start by putting the actual requirement after `concord`:

```text
concord, add resumable uploads to the media API, preserve existing clients,
reuse our storage SDK where appropriate, and include migration and rollback tests
```

Concord initializes or migrates project state, registers the focused requirement, asks runtime `state next-action` for the deterministic next step, acquires an operation lock, and immediately spawns the `planner`.

When the planner reaches DP1, continue with ordinary conversation:

```text
The scope is right. Exclude client-side UI changes and keep the old upload endpoint.
```

At DP2:

```text
Use the proposed chunk manifest design. Add a compatibility test for old clients.
```

At DP3:

```text
Approved. Start implementation.
```

For an L/XL DP4 batch checkpoint:

```text
The first batch looks good. Continue with the next three tasks.
```

No later reply needs another Concord invocation. The focused state and structured pending decision determine how plain natural language continues the workflow.

## Maintenance Work Packages

Maintenance work packages describe broad requests such as "clean up the order module and fix small bugs." The runtime supports work-package state, lightweight discovery, backlog items, batch proposals, frozen batches, split follow-up requirements, and batch completion loops. The workflow uses a bounded backlog and batches: Concord clarifies what is in scope, what is out of scope, and when to stop before any code changes.

Example:

```text
concord, clean up the order module and fix small bugs you find along the way
```

Concord records the boundary and risk rules first, then planner/discovery creates backlog items. Runtime discovery can scan evidence-backed `TODO/FIXME/BUG/HACK` markers and propose the next batch. A batch is frozen before implementation. New issues found by the user, implementer, or reviewer are added to the backlog first; they do not silently expand the current batch unless the user explicitly confirms that change.

High-risk items, such as auth, payments, migrations, data integrity, or public API changes, are upgraded to strict assurance or split into separate Concord requirements.

After a reviewed Git commit is recorded, Concord appends the commit hash and message to the current requirement summary document without listing committed files.

## Roles And Decision Points

| Role | Responsibility |
|---|---|
| `planner` | Clarify intent, boundaries, non-goals, tier, and acceptance understanding. |
| `plan-reviewer` | Produce and review the technical plan, hard constraints, tasks, tests, risks, and acceptance criteria. |
| `implementer` | Implement only confirmed tasks and return verification evidence. |
| `code-reviewer` | Perform read-only review and return findings. |
| `summarizer` | Record outcomes, verification, remaining risk, and archive history. |

| Point | Timing | User decision |
|---|---|---|
| DP1 | After requirement clarification | Confirm intent, scope, exclusions, tier, and acceptance understanding. |
| DP2 | After technical planning/review | Confirm design, dependencies, risks, hard constraints, tests, and acceptance criteria. |
| DP3 | Before product-code changes | Explicitly authorize implementation. |
| DP4 | After each L/XL batch | Accept the batch evidence and the next batch scope. |

## Review And Git Protocol

Objective facts and hard constraints outrank agreement. For plan review, a primary reviewer writes the plan first; the other configured models then review it in parallel and read-only. Code reviewers all run in parallel. The main session validates evidence, removes unsupported or duplicate findings, and merges valid findings by set union. Failed reviewer calls retry once, and plan review is limited to three rounds. Implementation stays serial throughout.

Multi-model review is opt-in through `~/.codex/concord/models.json`; the existing object form remains the single-model default:

```json
{
  "version": 1,
  "roles": {
    "plan-reviewer": [
      {"model": "gpt-5.6-sol", "reasoning_effort": "high"},
      {"model": "gpt-5.6-terra", "reasoning_effort": "high"}
    ],
    "code-reviewer": [
      {"model": "gpt-5.6-sol", "reasoning_effort": "high"},
      {"model": "gpt-5.6-terra", "reasoning_effort": "high"}
    ]
  }
}
```

Only review roles accept arrays, with one to four distinct profiles. Every configured reviewer must finish; one failed retry makes the review incomplete and blocks progress.

After review passes, Concord persists the complete reviewer set and reviewed diff fingerprint as a machine-enforced review gate. It then uses the configured document language to show a Conventional Commit suggestion of at most 50 characters and the current requirement files proposed for the commit. It commits only after explicit user confirmation. Confirming or skipping advances directly to the summarizer; Concord never pushes automatically.

## Maintenance Commands

Normal lifecycle progress uses conversation. The only subcommand families are maintenance operations:

| Command | Purpose |
|---|---|
| `concord list` | List requirements. |
| `concord focus <seq\|GUID\|name>` | Switch focused requirement. |
| `concord rollback <phase>` | Reopen an earlier phase with a reason. |
| `concord config ...` | Inspect or change project settings. |
| `concord link ...` | Manage external-project references. |
| `concord model ...` | Inspect or apply role model routing. |
| `concord standard ...` | Inspect or edit review standards. |
| `concord resolve` | Repair requirement index or sequence conflicts. |

## State And Concurrency

`.concord/state.md` is the only active machine state. YAML frontmatter is the machine-readable source; its Markdown body is a runtime-generated human projection. Only the main session may write it through the deterministic runtime. Spawned agents never write state.

Before every `spawn_agent`, the main session acquires an operation lock. After the agent returns, it validates artifacts, records an event, updates pending/transition state, and then releases the exact lock. Every write uses the latest `expected_revision`.

`.concord/state.json` is a legacy migration source only. It is migrated to `state.md` and retained as a timestamped backup.

## Project Configuration

Shared, committed settings live in `.concord/config.json`:

```json
{
  "version": 1,
  "language": "cn"
}
```

Machine-local `workspace_root` and external-project `links` live in uncommitted `.concord/config.local.json`. Local values override shared values. `.concord/links.local.json` is read only for migration into `config.local.json`.

Generated workflow documents use the configured language. Fixed protocol tokens such as `S/M/L/XL`, `GUID`, DP names, role names, paths, commands, and code identifiers remain unchanged.

## Project Documentation

Initialization scans the real repository, including manifests, build files, source and test layouts, scripts, dependencies, conventions, and existing docs. It uses those facts to populate `docs/concord/CONCORD.md`; it must not leave the distributed template empty.

The archive includes project overview, goals and boundaries, technology stack, dependencies, core modules, development commands, coding constraints, requirement statistics, current focus, model routing, external projects, requirement index, and recent activity.

Requirement artifacts use:

```text
docs/concord/<four-digit-seq>_<localized-name>_<tier>/
```

The actual directory name uses a four-digit sequence allocated by `state requirement next-seq` and the configured document language, for example `docs/concord/0000_统一签章Java调用_L/` for the first requirement when `language` is `cn`. Chinese projects must use Chinese requirement display names and directory display segments, while real technical tokens such as `Java`, `API`, `OFD`, and `SDK` may remain English. GUID is the stable identity for state, delegation, events, and commit association. The directory name is display metadata. Concord does not create a second project metadata document.

Each requirement directory must contain a root document named `<requirement-name>.md`. It is the human-facing home page for status, document index, flow log, decisions, and Git records; machine state remains in `.concord/state.md`. Other requirement documents must live under numbered section directories with two-digit filenames, such as `00需求/01需求澄清.md`, `01规划/00技术计划.md`, and `04总结/00需求总结.md`. With `language: cn`, generic English names such as `requirement.md` are invalid.

## External Projects

Shareable external-project names, keys, types, and purposes are recorded in `docs/concord/CONCORD.md`. Absolute paths stay only in `.concord/config.local.json`. Concord resolves and reads external source in place; it does not copy another project into the current repository.

## Install

From this repository:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1
```

```bash
bash scripts/install.sh
```

Restart Codex after installation. Multi-agent support must be enabled in `~/.codex/config.toml`:

```toml
[features]
multi_agent = true
```

## Verification

```bash
python -m unittest -v tests.test_codex_entrypoint_skills
python scripts/validate-concord.py
```

## License

MIT
