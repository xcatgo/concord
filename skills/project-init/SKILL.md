---
name: project-init
description: Initialize Concord in the current project by creating .concord/project.md, .concord/state.md, and docs/concord/CONCORD.md.
---

# Project Init

Use this skill when a project has no `.concord/project.md` or no `.concord/state.md`.

## Steps

1. Inspect the project stack using README files, build manifests, and directory structure.
2. Create `.concord/project.md` with detected language, framework, build command, test command, and open questions.
3. Create `.concord/state.md` with an empty focus and empty requirements list.
4. Create `docs/concord/CONCORD.md` with project overview, model routing summary, external references, and requirement index.
5. Create `.concord/archive/`.
6. Report detected build and test commands for user confirmation.

## Codex Requirements

- The global plugin files live under `~/.codex/`.
- Codex multi-agent must be enabled in `~/.codex/config.toml`.
- Models are routed at spawn time through `~/.codex/concord/models.toml`.

Do not create assistant-specific project permission files. Codex permissions are handled by the current session and user approvals.
