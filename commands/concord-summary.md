Generate an incremental Concord summary in Codex.

## Behavior

1. Resolve the current focused requirement from `.concord/state.md`.
2. Spawn the `summarizer` role with explicit model options.
3. Ask it to read the latest summary under `04_总结/`.
4. Write only the delta since the previous summary.
5. Update the requirement metadata document with the new summary link.

Use this after implementation, review, a milestone, or before archiving a requirement.
