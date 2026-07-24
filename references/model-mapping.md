# Concord Codex Model Routing

Concord uses JSON role-level model routing. Role files do not bind models.

## Sources

- Default routing: `references/codex-model-routing.json`
- User override: `~/.codex/concord/models.json`
- Legacy fallback: `~/.codex/concord/models.toml`
- Runtime resolver: `~/.codex/concord/runtime/concord_runtime_cli.py model`
- Compatibility resolver in this repository: `scripts/codex_model_router.py`

## Shape

```json
{
  "version": 1,
  "roles": {
    "planner": {
      "model": "gpt-5.6-sol",
      "reasoning_effort": "high"
    }
  }
}
```

Only `model` and `reasoning_effort` are supported. Unsupported fields are rejected.

## Diagnostics

Run:

```powershell
python scripts\codex_model_router.py role planner
python scripts\codex_model_router.py spawn implementer "Implement task 1"
python ~/.codex/concord/runtime/concord_runtime_cli.py model role planner
```

The printed JSON is the spawn request shape the orchestrator should use.
