List and inspect Concord requirements.

Usage:

```text
/concord-list
/concord-list active
/concord-list archived
/concord-list <guid>
/concord-list focus <guid>
/concord-list new
```

Read `.concord/state.md` and `docs/concord/CONCORD.md`. Show requirement GUID, sequence, name, tier, phase, and last update time. `focus <guid>` updates only the active focus. `new` starts the explicit new-requirement path through `triage`.
