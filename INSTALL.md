# Concord Codex Install Guide

This file is the installation entry point for Concord. Concord now installs only as a Codex plugin bundle.

## What Gets Installed

The installer copies these repository directories into `~/.codex/`:

- `agents/`
- `skills/`
- `commands/`
- `references/`
- `usr/`

It also creates this file when missing:

```text
~/.codex/concord/models.toml
```

And it ensures this feature flag exists in `~/.codex/config.toml`:

```toml
[features]
multi_agent = true
```

If `config.toml` already exists, the installer creates a timestamped backup before editing it. If `models.toml` already exists, the installer keeps it.

## PowerShell Install

Run from the Concord repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1
```

Dry run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
```

## Bash Install

Run from the Concord repository root:

```bash
bash scripts/install.sh
```

Dry run:

```bash
bash scripts/install.sh --dry-run
```

Syntax check:

```bash
bash -n scripts/install.sh
```

## Manual Install

Use this only when the scripts are unavailable.

```bash
mkdir -p "$HOME/.codex"
cp -R agents "$HOME/.codex/"
cp -R skills "$HOME/.codex/"
cp -R commands "$HOME/.codex/"
cp -R references "$HOME/.codex/"
cp -R usr "$HOME/.codex/"
mkdir -p "$HOME/.codex/concord"
test -f "$HOME/.codex/concord/models.toml" || cp references/codex-model-routing.toml "$HOME/.codex/concord/models.toml"
python scripts/codex_installer_config.py "$HOME/.codex/config.toml"
```

## Model Routing

Default routing is copied from:

```text
references/codex-model-routing.toml
```

User override path:

```text
~/.codex/concord/models.toml
```

Edit the user override file to map roles to profiles or to change concrete model names.

## Verify

After installing, restart Codex and confirm the slash command list includes:

```text
/concord
/concord-review
/concord-summary
/concord-model
```

Optional repository checks:

```bash
python -m unittest
python scripts/validate-concord.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
```

## Upgrade

Run the installer again. Concord overwrites installed plugin files with the repository version, preserves existing `~/.codex/concord/models.toml`, and keeps user-maintained files under `~/.codex/usr/`.

## Uninstall

Remove only the Concord-owned plugin files you no longer want:

```bash
rm -f "$HOME/.codex/agents/planner.md"
rm -f "$HOME/.codex/agents/plan-reviewer.md"
rm -f "$HOME/.codex/agents/implementer.md"
rm -f "$HOME/.codex/agents/code-reviewer.md"
rm -f "$HOME/.codex/agents/summarizer.md"
rm -rf "$HOME/.codex/skills/project-init"
rm -rf "$HOME/.codex/skills/triage"
rm -rf "$HOME/.codex/skills/review-standard"
rm -rf "$HOME/.codex/skills/install-concord"
rm -f "$HOME/.codex/commands/concord.md"
rm -f "$HOME/.codex/commands/concord-review.md"
rm -f "$HOME/.codex/commands/concord-summary.md"
rm -f "$HOME/.codex/commands/concord-model.md"
```

Keep `~/.codex/usr/` unless you intentionally want to remove user-maintained standards.
