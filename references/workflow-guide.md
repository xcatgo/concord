# Concord Workflow Guide

Concord is a Codex-only multi-agent workflow. The main session orchestrates state and spawns specialized roles with runtime model routing.

## Roles

| Role | Responsibility | Default profile |
|---|---|---|
| planner | requirement document and intent lock | strong |
| plan-reviewer | plan review and implementation documents | strong |
| implementer | accepted code changes with TDD | balanced |
| code-reviewer | read-only review | strong |
| summarizer | incremental summary | fast |

## Lifecycle

1. `初始化`
2. `需求确认`
3. `方案评审`
4. `方案已定`
5. `实施中`
6. `已实施`
7. `审查中`
8. `已完成`
9. `已归档`

## Decision Points

- DP1: confirm requirement understanding.
- DP2: confirm the final plan.
- DP3: confirm implementation may start.
- DP4: confirm each L/XL implementation batch may continue.

Codex does not provide a hard lifecycle pause. Concord enforces soft pauses through prompt protocol: stop, summarize the decision, and wait for explicit user confirmation.

## Tier Routing

- S: implementer -> code-reviewer.
- M: planner -> plan-reviewer -> implementer -> code-reviewer.
- L: full lifecycle with DP1-DP4.
- XL: full lifecycle with batching, repeated review, and summary.

## State Files

- `.concord/state.md`: small routing state and current focus.
- `docs/concord/CONCORD.md`: project-level index.
- `docs/concord/<seq>_<name>_<tier>/<name>.md`: requirement metadata and history.

GUID is the stable identity. Sequence and name are display fields.
