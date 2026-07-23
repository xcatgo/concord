---
name: triage
description: Classify incoming development requests as S/M/L/XL and choose the Concord workflow path.
---

# Triage

Use this skill when a new or focused development request needs sizing.

## Inputs

- `new_requirement=true`: create one new requirement identity.
- `new_requirement=false`: reuse the focused requirement identity and only update classification.

Never create a new GUID unless the main session explicitly chose the new-requirement path.

## Tiers

- S: 1-2 files, no API change, small fix or config change. Route: implementer -> code-reviewer.
- M: 2-5 files in one module, no public contract change. Route: planner -> plan-reviewer -> implementer -> code-reviewer.
- L: cross-module feature, 6-10 files, new user-visible behavior. Route: full lifecycle with DP1-DP4.
- XL: architecture shift, broad refactor, public contract change, or 10+ files. Route: full lifecycle with explicit batching and summary.

When uncertain, choose the higher tier.

## Codex Model Routing

Before spawning any role, resolve the role model through `references/codex-model-routing.toml` plus `~/.codex/concord/models.toml`.

Do not rewrite agent files. Do not use model aliases. Model selection happens only in the Codex spawn request.
