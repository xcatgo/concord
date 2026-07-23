Resolve Concord requirement sequence conflicts.

GUID is the stable identity. Sequence is only a display number.

Usage:

```text
/concord-resolve
/concord-resolve apply
/concord-resolve status
/concord-resolve fix <guid>
```

Scan `docs/concord/` for duplicate `NNNN_` prefixes. When applying a fix, keep GUIDs unchanged, assign the conflicting requirement the next available sequence, rename its directory, and update `.concord/state.md`, `docs/concord/CONCORD.md`, and that requirement metadata document.
