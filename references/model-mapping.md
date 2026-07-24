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

`plan-reviewer` and `code-reviewer` may instead use an array of one to four
distinct profiles to run a multi-model review pool:

```json
{
  "version": 1,
  "roles": {
    "plan-reviewer": [
      {"model": "gpt-5.6-sol", "reasoning_effort": "high"},
      {"model": "gpt-5.6-terra", "reasoning_effort": "medium"}
    ]
  }
}
```

Arrays are rejected for all other roles. Empty arrays, arrays longer than four,
and duplicate profiles are also rejected. The legacy object form remains valid
for every role.

Use `resolve_role_profiles` and `build_spawn_requests` when all review profiles
must be expanded. The singular `resolve_role_profile` and `build_spawn_request`
APIs remain compatible and select the first configured profile.

## Diagnostics

Run:

```powershell
python scripts\codex_model_router.py role planner
python scripts\codex_model_router.py spawn implementer "Implement task 1"
python ~/.codex/concord/runtime/concord_runtime_cli.py model role planner
```

For an explicitly configured review array, `model role` prints a `profiles`
array and `model spawn` prints a `requests` array, including when the array has
one member. The legacy object form retains the singular output shape. Repeating
the same reviewer role in a natural-language mapping produces a profile array
and applies the same validation rules.
