Roll back a Concord requirement phase.

Usage:

```text
/concord-rollback
/concord-rollback to <phase>
/concord-rollback status
```

Rollback means:

- Move the focused requirement phase in `.concord/state.md`.
- Archive superseded requirement artifacts under `.concord/archive/<guid>/`.
- Update the requirement metadata document.
- Explain any code rollback choices, but do not run destructive git commands without explicit user approval.

Valid phases are the Concord lifecycle phases documented in `references/workflow-guide.md`.
