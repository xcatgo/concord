Run Concord code review in Codex.

## Behavior

1. Resolve the `code-reviewer` model profile.
2. Spawn the `code-reviewer` role with explicit model options.
3. Ask it to review the current diff read-only.
4. Apply review standards in this order:
   - `~/.codex/usr/review-standards/_team.md`
   - `.concord/review-standards.md`
   - `~/.codex/references/review-standards.md`
5. Report blocker, major, and minor findings with file and line references.
6. If a focused requirement exists, write the review under `03_审查/`.

The reviewer must not edit files.
