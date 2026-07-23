# Concord Codex Model Routing

Concord uses runtime model routing in Codex. Role files do not bind models.

## Sources

- Default routing: `references/codex-model-routing.toml`
- User override: `~/.codex/concord/models.toml`
- Resolver: `scripts/codex_model_router.py`

## Default Roles

| Role | Profile | Purpose |
|---|---|---|
| planner | strong | requirement analysis and intent lock |
| plan-reviewer | strong | plan critique and acceptance criteria |
| implementer | balanced | implementation and TDD |
| code-reviewer | strong | read-only defect finding |
| summarizer | fast | incremental memory |

## Spawn Contract

Before spawning a role, resolve:

- `model`
- optional `reasoning_effort`
- optional `service_tier`

If Codex exposes the role as `agent_type`, use it. Otherwise use `default` and inject the role prompt at the top of the message.

## Diagnostics

Run:

```powershell
python scripts\codex_model_router.py planner
python scripts\codex_model_router.py implementer --task "Implement task 1"
```

The printed JSON is the spawn request shape the orchestrator should use.
