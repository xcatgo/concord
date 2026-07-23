Show or validate Concord Codex model routing.

Usage:

```text
/concord-model
/concord-model show
/concord-model role <role>
/concord-model spawn <role> <task>
```

## Behavior

- Read defaults from `references/codex-model-routing.toml`.
- Read user overrides from `~/.codex/concord/models.toml` when present.
- Show role to profile to model mapping.
- For `role <role>`, resolve the final model, reasoning effort, and service tier.
- For `spawn <role> <task>`, print the spawn request that should be passed to Codex `spawn_agent`.

This command never rewrites agent files. Role prompts are platform-neutral; model selection happens only at Codex spawn time.
