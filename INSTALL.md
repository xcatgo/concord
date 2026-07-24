# Concord Codex Install Guide

Concord installs only as a Codex plugin bundle.

## What Gets Installed

The installer copies these repository directories into `~/.codex/`:

- `agents/`
- `skills/`
- `commands/`
- `references/`
- `usr/`
- `runtime/` to `~/.codex/concord/runtime/`

Codex loads user-facing Concord entrypoints from `skills/`. Concord now exposes only:

```text
concord
install-concord
```

The installer removes legacy split entrypoints from older installs, creates this file when missing:

```text
~/.codex/concord/models.json
```

It also writes the Concord-owned file manifest:

```text
~/.codex/concord/manifest.json
```

and ensures this feature flag exists in `~/.codex/config.toml`:

```toml
[features]
multi_agent = true
```

If `config.toml` already exists, the installer creates a timestamped backup before editing it. If `models.json` already exists, the installer keeps it. A legacy `~/.codex/concord/config.json` is treated as a user file and is not deleted or used as fallback.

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
mkdir -p "$HOME/.codex/concord/runtime"
cp -R runtime/. "$HOME/.codex/concord/runtime/"
mkdir -p "$HOME/.codex/concord"
test -f "$HOME/.codex/concord/models.json" || cp references/codex-model-routing.json "$HOME/.codex/concord/models.json"
python scripts/codex_installer_config.py "$HOME/.codex/config.toml"
```

## Model Routing

Default routing is copied from:

```text
references/codex-model-routing.json
```

User override path:

```text
~/.codex/concord/models.json
```

Edit the user override file or use `concord model apply` to map each role directly to `model` and optional `reasoning_effort`.

## Verify

After installing, restart Codex and confirm the entrypoint list includes:

```text
concord
install-concord
```

Optional repository checks:

```bash
python -m unittest
python scripts/validate-concord.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
```

## Upgrade

Run the installer again. Concord overwrites installed plugin files with the repository version, removes legacy split entrypoints, removes obsolete Concord-owned files listed in the previous manifest, preserves existing `~/.codex/concord/models.json` and legacy `~/.codex/concord/config.json`, and keeps user-maintained files under `~/.codex/usr/`.

## Uninstall

Remove only the Concord-owned plugin files you no longer want:

```bash
rm -f "$HOME/.codex/agents/planner.md"
rm -f "$HOME/.codex/agents/plan-reviewer.md"
rm -f "$HOME/.codex/agents/implementer.md"
rm -f "$HOME/.codex/agents/code-reviewer.md"
rm -f "$HOME/.codex/agents/summarizer.md"
rm -rf "$HOME/.codex/skills/concord"
rm -rf "$HOME/.codex/skills/install-concord"
rm -f "$HOME/.codex/commands/concord.md"
rm -rf "$HOME/.codex/concord/runtime"
rm -f "$HOME/.codex/concord/manifest.json"
```

Keep `~/.codex/usr/`, `~/.codex/concord/models.json`, and legacy `~/.codex/concord/config.json` unless you intentionally want to remove user-maintained configuration.
