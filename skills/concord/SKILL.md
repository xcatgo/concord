---
name: concord
description: Use when the user starts or manages a Concord workflow in Codex, including a natural-language requirement or maintenance request.
---

# Concord

Concord turns a natural-language requirement into a deterministic, documented multi-agent workflow. The main session owns orchestration and all state writes. Spawned agents produce artifacts or findings and must never edit `.concord/state.md`.

## User Entry

The lifecycle entry is explicit natural language:

```text
concord <natural-language requirement>
```

For example: `concord, add resumable uploads and preserve the existing API`.

Users may include assurance preference in natural language, for example `concord, 用高保障模式改登录权限校验` or `concord, 轻量处理这个按钮文案`. Treat this as requirement context, not as a lifecycle subcommand.

Broad maintenance requests such as `concord, clean up the order module and fix small bugs` are a maintenance work package, not a command mode. Treat them as one focused requirement with a bounded backlog and batches. The planner must establish the boundary, stop condition, upgrade rules, and initial backlog before implementation. New issues from the user, implementer, or reviewer enter the backlog first; they must not silently expand the current batch.

On the first explicit requirement, initialize or migrate `.concord/state.md`, call `state requirement next-seq` to allocate the display sequence, register and focus it as `UNCLASSIFIED`, then immediately run the runtime `state next-action`. The first allocated sequence in an empty project is `0000`; existing requirements keep their current sequence and new requirements use the next unused four-digit value. Its first lifecycle action must be `kind: spawn` with role `planner`; acquire the operation lock and call `spawn_agent` in the same turn. Main-session preflight is limited to bootstrapping state, configuration, project archive availability, and raw context needed for the handoff. Do not replace this handoff with main-session planning, feasibility conclusions, architecture conclusions, or a full code analysis, and do not pause merely to ask whether planning may begin. After the planner classifies it as S/M/L/XL, rename the provisional requirement directory and persist both final tier and directory with `state requirement tier` before DP1 or any transition.

After a decision point or agent result, the user confirms, corrects, or continues in plain natural language, for example `The scope is correct, start implementation`. Interpret that message against the focused requirement, update state through the runtime, run `state next-action`, and continue. **Do not ask the user to invoke Concord again.**

If the natural-language request is materially ambiguous, the planner asks focused questions as its result. The explicit entry still performs the planner handoff immediately.

## Maintenance Commands

Only these subcommand families are supported. They manage an existing workflow; they are not lifecycle entrypoints.

| Subcommand | Behavior |
|---|---|
| `concord list` | List requirements from `.concord/state.md` and its human-readable projection. |
| `concord focus <seq\|GUID\|name>` | Change `focus_requirement`; GUID is authoritative. |
| `concord rollback <phase>` | Roll the focused requirement back with a recorded reason. |
| `concord config` | Show merged shared and local project configuration. |
| `concord config language <cn\|en>` | Change the shared generated-document language. |
| `concord config assurance <auto\|light\|strict>` | Change the shared default assurance mode. |
| `concord link` | List project-level external references and local resolution status. |
| `concord link add <name> <path>` | Add shareable metadata to `CONCORD.md` and the local path to `config.local.json`. |
| `concord link scan` | Discover nearby projects and update local link resolution. |
| `concord link resolve <name\|key>` | Resolve one external project locally. |
| `concord model` | Show role model routing. |
| `concord model apply` | Validate and apply role model JSON or unambiguous natural language. |
| `concord model apply-file <path>` | Validate and apply a routing file. |
| `concord model role <role>` | Resolve one role model. |
| `concord model spawn <role> <task>` | Preview a spawn request without running it. |
| `concord standard` | Show review-standard precedence and active files. |
| `concord standard edit` | Create or update project review standards. |
| `concord resolve` | Repair requirement index or sequence conflicts. |

For an ambiguous maintenance request, show the interpreted operation and wait for confirmation. A clear request to apply or update may proceed after validation.

## Initialization

Initialization creates only:

- `.concord/state.md`
- `.concord/config.json`
- `.concord/config.local.json` when machine-local values exist
- `docs/concord/CONCORD.md`
- the focused requirement directory under `docs/concord/<four-digit-seq>_<localized-name>_<tier>/`
- the requirement root document `<requirement-name>.md` inside the focused requirement directory

Before filling `docs/concord/CONCORD.md`, scan the real repository: manifests and build files, source layout, test layout, developer scripts, dependency declarations, existing conventions, and relevant documentation. Populate every applicable section with observed facts. Never leave the distributed template unchanged or retain empty placeholder rows as project documentation.

Do not create or require any additional project metadata file. `docs/concord/CONCORD.md` is the project archive and index.

## Configuration

`.concord/config.json` is shared and committed. Its default is:

```json
{
  "version": 1,
  "language": "cn",
  "assurance": {
    "mode": "auto",
    "strict_paths": [],
    "strict_keywords": [],
    "light_max_tier": "M"
  }
}
```

`.concord/config.local.json` is machine-local and uncommitted. It stores `workspace_root` and external-project `links`; local values override shared values when configurations are merged. `.concord/links.local.json` is a migration source only: migrate valid links into `config.local.json`, preserve a timestamped backup, and never use it as the active store.

Read and write merged project configuration through the installed runtime so scope splitting and legacy-link migration are deterministic:

```text
python <runtime> config read <project-root>
python <runtime> config write <project-root> --input <merged-config.json>
```

All generated workflow documents must follow the merged language setting. Requirement display names and requirement directory display names must follow it too. When `language` is `cn`, use a Chinese requirement name and Chinese directory display segment; technical tokens such as `Java`, `API`, `OFD`, `SDK`, and file or code identifiers may remain English. Keep fixed protocol tokens such as `S/M/L/XL`, `GUID`, `DP1`, role names, paths, commands, and code identifiers unchanged.

`assurance.mode` controls the default workflow assurance strength. `auto` is the normal setting. `light` keeps review and reporting lean for low-risk work. `strict` increases review and evidence gates for high-risk work. This setting is shared team configuration and must not be written to `config.local.json`.

Team assurance policy may also define `strict_paths`, `strict_keywords`, and `light_max_tier`. These are shared hard constraints: local config must not override them. If `state assurance decide` receives matching paths, custom keywords, or a tier above `light_max_tier`, it must upgrade to `strict` even when the user requested `light`.

## State Authority

`.concord/state.md` is the only active machine state. Its YAML frontmatter is the machine-readable source; the Markdown body is a runtime-generated human projection of that same frontmatter. Never parse the body to make workflow decisions and never hand-edit either section.

`.concord/state.json` is only a legacy migration source. If it exists without active `state.md`, migrate it to `.concord/state.md` and retain a timestamped backup. If both active sources exist, stop and resolve the conflict. Do not continue using JSON after migration.

Use the installed deterministic runtime, normally `~/.codex/concord/runtime/concord_runtime_cli.py`:

```text
python <runtime> state init .concord/state.md
python <runtime> state requirement next-seq .concord/state.md
python <runtime> state requirement add .concord/state.md --expected-revision <REV> --name "<name>" --directory "docs/concord/<four-digit-seq>_<localized-name>_UNCLASSIFIED"
python <runtime> state requirement tier .concord/state.md <GUID> --expected-revision <REV> --tier <S|M|L|XL> --directory "docs/concord/<same-four-digit-seq>_<localized-name>_<tier>" --operation-id <OPERATION_ID>
python <runtime> state assurance decide .concord/state.md <GUID> --expected-revision <REV> --input <context.json> --operation-id <OPERATION_ID>
python <runtime> state assurance set .concord/state.md <GUID> --expected-revision <REV> --mode light|strict --source auto|user|config --reason "<reason>" --operation-id <OPERATION_ID>
python <runtime> state maintenance init .concord/state.md <GUID> --expected-revision <REV> --input <boundary.json> --operation-id <OPERATION_ID>
python <runtime> state maintenance discover .concord/state.md <GUID> --expected-revision <REV> --project-root <PROJECT_ROOT> --operation-id <OPERATION_ID>
python <runtime> state maintenance item add .concord/state.md <GUID> --expected-revision <REV> --input <item.json> --operation-id <OPERATION_ID>
python <runtime> state maintenance item split .concord/state.md <GUID> item-001 --expected-revision <REV> --name "<name>" --tier <S|M|L|XL> --directory "docs/concord/<four-digit-seq>_<localized-name>_<tier>" --operation-id <OPERATION_ID>
python <runtime> state maintenance batch propose .concord/state.md <GUID> --max-items 3
python <runtime> state maintenance batch freeze .concord/state.md <GUID> --expected-revision <REV> --batch-id B1 --item item-001 --reason "<reason>" --operation-id <OPERATION_ID>
python <runtime> state maintenance batch complete .concord/state.md <GUID> --expected-revision <REV> --batch-id B1 --summary "<summary>" --operation-id <OPERATION_ID>
python <runtime> state read .concord/state.md
python <runtime> state next-action .concord/state.md
```

Every write uses the revision returned by the immediately preceding runtime read/write as `--expected-revision`. On a conflict, reread and recompute; never overwrite concurrent state.

Only the main session may run state write operations. Agent messages must include the requirement GUID and directory, but agents return results to the main session instead of writing state.

After planner classification and before DP1, the main session must decide and persist assurance for the focused requirement. The planner must return `requested_assurance`, `risk_signals`, and `recommended_assurance`; treat these as planner recommendation fields, not state. Prefer `state assurance decide` with merged config, any user-stated preference, requirement text, affected paths, and planner risk signals. Use `state assurance set` only when the mode and reason are already explicit. A user request for `light` cannot override hard risks such as security, data integrity, permissions, payment, migrations, concurrency, deployment, or public API compatibility; the runtime decision is authoritative when it upgrades to `strict`.

## Spawn Transaction

For every `state next-action` result with `kind: spawn`, the main session must:

1. Read current state and verify the focused GUID, phase, revision, and absence of an active lock.
2. Resolve the complete spawn request by calling `model spawn` with the current role and the complete delegated task, not only the role profile. For `plan-reviewer` and `code-reviewer`, use the assurance-aware request list and preserve every configured reviewer request. The returned request `message` contains the `[Concord startup info]` block for that request's resolved model.
3. Acquire an operation lock before `spawn_agent`:

   ```text
   python <runtime> state lock acquire .concord/state.md <GUID> --expected-revision <REV> --owner main-session --role <ROLE> --command "<summary>"
   ```

4. Call `spawn_agent` only after lock acquisition succeeds; pass the returned `message` unchanged together with its resolved model and reasoning effort. Do not reconstruct the task message or drop the startup info block. The delegated message must include the GUID, `docs/concord/<four-digit-seq>_<localized-name>_<tier>` directory, role scope, expected artifacts, intent lock, and hard constraints.
5. When the agent returns, validate its result and artifacts. Append a structured event. Then apply the appropriate pending operation and/or legal phase transition through the runtime. Every write while the lock is active must pass the exact `--operation-id`; a missing or different ID is rejected. A decision point must be represented by structured `pending`; an accepted continuation clears pending before advancing. Use the fresh revision after every operation.
6. Release the exact operation ID only after result processing is durable:

   ```text
   python <runtime> state lock release .concord/state.md <OPERATION_ID> --expected-revision <REV>
   ```

7. Run `state next-action` again. Spawn the returned role, ask the pending question, report a block, or finish according to `kind`.

If spawning fails, append a failure or blocked event, set structured blocked pending when user action is required, and release the lock. Never leave an unexplained lock behind. Do not release another operation's lock. Recover an expired lock only with its exact ID and a recorded reason:

```text
python <runtime> state lock recover .concord/state.md <OPERATION_ID> --expected-revision <REV> --reason "<reason>"
```

## Roles And Lifecycle

The complete role chain is:

```text
planner -> plan-reviewer -> implementer -> code-reviewer -> summarizer
```

- `planner` clarifies the request, classifies `S/M/L/XL`, records boundaries, and establishes the intent lock.
- `plan-reviewer` produces/reviews the technical plan, hard constraints, tasks, tests, risks, dependencies, and acceptance criteria.
- `implementer` reads the intent lock and confirmed tasks, changes only the delegated scope, verifies each task, and returns results without state writes.
- `code-reviewer` is read-only and returns findings; it does not modify files or state.
- `summarizer` records achieved outcomes, verification evidence, remaining risks, and archive-ready history.

The deterministic phase route is:

```text
REQUIREMENT_CLARIFICATION -> REQUIREMENT_CONFIRMED -> TECHNICAL_PLAN
-> PLAN_REVIEW -> READY_TO_IMPLEMENT -> IMPLEMENTING -> CODE_REVIEW
-> COMPLETED -> ARCHIVED
```

Tier paths may skip phases as defined by the runtime, but role ownership and `state next-action` remain authoritative. Never improvise a role based only on prose.

Assurance may change the effective route returned and enforced by the runtime. In first strict workflow differentiation, `M + strict` must pass through `PLAN_REVIEW`; `M + light` keeps the shorter `TECHNICAL_PLAN -> READY_TO_IMPLEMENT` route. L/XL already require plan review, and S remains short. Follow `state next-action.assurance_policy` for report style, reviewer pool shape, plan-review requirement, and DP4 batch expectations.

## Maintenance Work Packages

A maintenance work package is a bounded backlog plus a batch workflow. It is for abstract maintenance intent such as cleanup, small bug repair, test catch-up, and local refactoring within an agreed boundary.

Planner duties:

- classify `workflow_type: maintenance_package` in the requirement document when the request is broad or rolling;
- define what is in scope, what is excluded, and the stop condition;
- record risk upgrade rules, especially security, permissions, payments, migrations, data integrity, public APIs, and cross-project changes;
- produce structured backlog items with `id`, `type`, `severity`, `risk`, `source`, `summary`, `affected_files`, `requires_test`, `suggested_action`, and `status`;
- recommend the first batch, but wait for user confirmation before implementation.

Main-session runtime duties:

- call `state maintenance init` after planner establishes the boundary;
- call `state maintenance discover` for lightweight marker-based discovery when a bounded project root and include/exclude boundary are known;
- call `state maintenance item add` for user, planner, implementer, or reviewer discoveries;
- call `state maintenance item split` when a backlog item is high risk or outside the work-package boundary and should become an independent Concord requirement;
- call `state maintenance batch propose` to get the deterministic next batch recommendation, then ask the user before freezing it;
- call `state maintenance batch freeze` only after the user accepts the next batch;
- run `state next-action`; when it returns `decision_point: BATCH_FREEZE`, ask the user to confirm or revise the batch;
- when a frozen batch is returned with `kind: spawn`, hand the batch ID and item list to the implementer;
- after verification and code review, call `state maintenance batch complete` before asking whether to continue discovery, run another batch, or summarize.

Implementer duties:

- implement only the frozen batch;
- report new issues as backlog candidates instead of fixing them silently;
- handle a newly found issue inside the batch only when it blocks the current item, and record the evidence;
- stop when a discovered item is high risk or outside the agreed boundary.

Reviewer duties:

- verify that changes stay inside the frozen batch;
- flag batch-external modifications as findings unless the user explicitly expanded the batch;
- return new issues as backlog candidates when they are real but non-blocking.

For maintenance packages, `state next-action` is batch-aware. A focused requirement with open backlog items but no frozen batch returns `wait_user` with `decision_point: BATCH_FREEZE` and a `proposed_batch`. A focused requirement with a frozen batch at `READY_TO_IMPLEMENT` returns `spawn implementer` for that batch. After `state maintenance batch complete`, the requirement returns to `READY_TO_IMPLEMENT` and waits for the user to continue with another batch, add more discoveries, or summarize. The workflow must freeze the batch and must not silently expand it.

Every generated phase document must start with a title/frontmatter followed by `## 目录` before substantive content. The body must use stable numbered sections. Stable item IDs are optional tracking aids, not mandatory decoration: prefer `AC-001` for acceptance criteria, `TASK-001` for implementation tasks, and `FINDING-001` for review findings; use `REQ-001`, `SCOPE-001`, `NONGOAL-001`, `CONSTRAINT-001`, `RISK-001`, and `Q-001` only when the item needs later cross-stage reference.

## Review Orchestration

Objective facts and hard constraints take precedence over agreement. Reviewer consensus cannot override verified evidence, the intent lock, acceptance criteria, or an explicit constraint.

Plan review is staged: the primary plan reviewer writes the plan first, then the main session requests parallel read-only secondary reviews from the other configured models. Secondary reviewers return findings only and must not edit the primary plan. The main session must validate cited evidence before merging findings, discard unsupported claims, deduplicate equivalent findings, and use a set-union merge so a valid minority finding is not erased by majority agreement. After corrections, repeat review as needed, with a maximum of three plan-review rounds. If a reviewer invocation fails, retry once; after the retry fails, block with an incomplete review. Every configured reviewer must complete.

All code reviews run in parallel and remain read-only. Apply the same retry-once, evidence validation, deduplication, and set-union merge rules before deciding whether review passed. Conflicting findings are resolved by evidence and hard constraints, not by vote or model seniority.

Resolve review pools with `model role <review-role>` or `model spawn <review-role> <task>`. The legacy object form preserves the singular response; an explicitly configured array returns `profiles` or `requests`, even with one member. Hold one operation lock for the complete batch, spawn the returned requests concurrently, then write their structured results to a JSON array and aggregate them deterministically:

```text
python <runtime> review aggregate --input <reviews.json> --expected-reviewer <ID> [--expected-reviewer <ID> ...]
```

Pass one stable ID for every configured reviewer; this argument is mandatory. Each actionable finding must include `severity`, `title`, `body`, repository-relative `file`, and a positive 1-based `line`. Missing or unexpected reviewer results must not pass silently. `kind: retry` requires one retry of the named reviewers. `reason: incomplete_review` blocks the workflow. `kind: blocked` with blocker/major findings returns to plan correction or serial implementation. `kind: pass` may retain minor findings but permits the next workflow action.

Implementation remains serial: use one implementer at a time, including correction work triggered by review. Do not run product-code implementers in parallel.

When a requirement has `assurance.mode: light`, use the assurance-aware model helper to keep reviewer pools to the first profile unless hard risks force `strict`. When it has `assurance.mode: strict`, configured reviewer arrays may be expanded. Non-review roles remain singular in both modes.

Keep user-visible reporting concise in `light`: current phase, completed work, artifacts, risks, next step. In `strict`, include stronger evidence: risk signals, hard constraints, verification evidence, reviewer coverage, and remaining risks. This is a reporting and gate-strength difference, not permission to expose long internal reasoning.

## Git Confirmation

After code review passes and verification evidence is current, persist the passed aggregate result, complete reviewer set, and reviewed diff fingerprint with `state review record`. This creates the machine-enforced `review_gate`; a commit proposal with another fingerprint is rejected. Read the merged project configuration and use its configured document language to show a Conventional Commit suggestion of 50 characters or fewer and list the current requirement files proposed for the commit. Fixed commit types remain `feat/fix/refactor/docs/test/chore/build/ci/perf/style/revert`; the summary follows `language: cn|en`.

Inspect only files attributed to the focused requirement, then persist the exact proposal before asking the user:

```text
python <runtime> git inspect <project-root> --file <PATH> [--file <PATH> ...]
python <runtime> state review record .concord/state.md <GUID> --expected-revision <REV> --input <aggregate.json> --expected-reviewer <ID> --diff-fingerprint <SHA256> --operation-id <OPERATION_ID>
python <runtime> state commit propose .concord/state.md <GUID> --expected-revision <REV> --input <proposal.json> --operation-id <OPERATION_ID>
```

Show the message and A/M/D/R file list. Wait for explicit user confirmation, a replacement valid message, or a skip. On confirmation, use the stored fingerprint and exact file list:

```text
python <runtime> git execute <project-root> --message "<message>" --expected-fingerprint <SHA256> --file <PATH> [--file <PATH> ...]
python <runtime> state commit record .concord/state.md <GUID> --expected-revision <REV> --commit-hash <HASH>
```

If the user skips, run `state commit skip ... --reason <reason>`. A changed fingerprint requires code review again. Unrelated staged files block automatic commit. Commit only the confirmed current-requirement files and preserve unrelated worktree changes. `state commit record` also appends the commit hash and message to the current requirement summary document, without listing committed files. `record` and `skip` atomically enter `COMPLETED`, so `state next-action` returns the summarizer; generic transition cannot bypass this gate. Never push automatically.

## Decision Points

- **DP1**: after planner requirement clarification. Confirm intent, scope, non-goals, tier, and acceptance understanding.
- **DP2**: after technical planning/review. Confirm architecture, affected files, dependencies, risks, hard constraints, test plan, and acceptance criteria.
- **DP3**: at `READY_TO_IMPLEMENT`. Obtain explicit permission for implementer to modify product code.
- **DP4**: during L/XL implementation, after each 3-5 task batch. Report completed tasks, verification, hard constraints, and next batch; continue only after plain-language confirmation.

At a decision point, set structured decision pending and return the exact question. The user's next plain-language answer resolves that pending state. Do not treat maintenance commands as decision confirmations and do not run the full lifecycle through an unresolved decision point.

## Project And Requirement Documents

`docs/concord/CONCORD.md` is the project-level archive. Requirement artifacts live at `docs/concord/<four-digit-seq>_<localized-name>_<tier>/...`. GUID is the immutable identity used for state, delegation, events, and commit association; the directory name is mutable display metadata. The sequence is allocated by `state requirement next-seq`, starts at `0000` for an empty project, and is always four digits, for example `0000_统一签章Java调用_L`; `001_unified_signature_java_L` is invalid when the configured language is `cn`.

Every requirement directory must contain a root document named `<requirement-name>.md`. This document is a human-facing index and flow log, not machine state. Other requirement Markdown artifacts must be grouped in numbered section directories such as `00需求`, `01规划`, `02实施`, `03审查`, and `04总结`; files inside those sections must use two-digit filenames plus clear Chinese names, starting at `00`, for example `00需求/01需求澄清.md`. Generic English names such as `requirement.md` are invalid when `language: cn`.

If an implementation needs an external project, first read its shareable declaration in `docs/concord/CONCORD.md`, resolve the key through merged project configuration, and read the external source in place. Do not copy it into the current repository and do not write absolute local paths into committed documents.
