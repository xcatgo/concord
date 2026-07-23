# Concord State Schema

Location: `.concord/state.md`

`state.md` is routing state only. Detailed history lives in each requirement metadata document.

## Shape

```yaml
focus_requirement: ""
focus_phase: 初始化
requirements: []
log: []
pending: ""
```

## Requirement Entry

```yaml
- guid: 550e8400-e29b-41d4-a716-446655440000
  seq: "0000"
  name: batch-compress
  tier: L
  phase: 需求确认
  started_at: 2026-07-23 10:00
  last_updated: 2026-07-23 10:00
```

## Rules

- `guid` is immutable and globally unique.
- `seq`, `name`, and `tier` form the display directory name.
- `focus_requirement` stores the GUID, not the directory name.
- `focus_phase` uses the Chinese lifecycle phase.
- Update only the focused requirement unless the user explicitly switches focus.
- Append to `log`; do not store full conversation history in state.
