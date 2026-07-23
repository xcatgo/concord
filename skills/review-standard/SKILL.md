---
name: review-standard
description: Manage Concord review standards for Codex. Supports team standards, project standards, global defaults, listing, and templates.
---

# Review Standard

Concord review standards have two layers:

- Team layer: `~/.codex/usr/review-standards/_team.md`, always applied when present.
- Supplemental layer: `.concord/review-standards.md` when present, otherwise `~/.codex/references/review-standards.md`.

## Supported Actions

- Generate a project template at `.concord/review-standards.md`.
- Configure team standards by writing `~/.codex/usr/review-standards/_team.md`.
- Replace or append global standards at `~/.codex/references/review-standards.md`.
- List the effective standards for the current project.
- Reset global standards from the installed default when available.

## Format

```markdown
# Review Standards

## General
- One rule per line.

## Language: Python
- Rules for Python files.

## Extension: ts
- Rules for .ts files.
```

Review standards should focus on correctness, safety, robustness, contracts, tests, and maintainability. Do not encode pure formatting preferences unless they prevent real defects.
