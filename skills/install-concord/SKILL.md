---
name: install-concord
description: Install or upgrade Concord for Codex by copying agents, skills, commands, references, and usr templates to ~/.codex and enabling multi_agent.
---

# Install Concord

Use this skill when the user asks to install, deploy, upgrade, or reinstall Concord.

## Steps

1. Locate the Concord repository root, which contains `scripts/install.ps1`, `scripts/install.sh`, and `INSTALL.md`.
2. Run the platform installer:
   - Windows: `powershell -ExecutionPolicy Bypass -File scripts/install.ps1`
   - macOS/Linux/Git Bash: `bash scripts/install.sh`
3. The installer copies Concord files and runtime to `~/.codex/`, creates `~/.codex/concord/models.json` if missing, writes `~/.codex/concord/manifest.json`, and enables:
   ```toml
   [features]
   multi_agent = true
   ```
4. Tell the user to restart Codex and verify `concord` and `install-concord` entrypoints are visible.

## Notes

- Do not install to any other assistant home directory.
- Do not fetch external workflow dependencies.
- Existing user files under `~/.codex/usr`, `~/.codex/concord/models.json`, legacy `~/.codex/concord/config.json`, and `~/.codex/references/review-standards.md` must be preserved when possible.
