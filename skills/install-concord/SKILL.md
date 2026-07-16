---
name: install-concord
description: 安装或升级 Concord 插件到全局 ~/.claude/（复制 agents/skills/commands/references/usr，并拉取 Superpowers 依赖）。当用户说"安装 concord""部署 concord""升级 concord""重新安装 concord""初始化 concord 插件"或要求安装本插件时调用。
---

# Install Concord 技能

本技能用于把 Concord 插件部署 / 升级到全局配置目录 `~/.claude/`。逻辑与插件根目录的 `INSTALL.md` 一致。

## 步骤

1. **定位插件根目录**：即包含本技能文件 `skills/install-concord/SKILL.md` 的上级目录（向上两级），
   其中包含 `scripts/install.sh` 与 `INSTALL.md`。

2. **优先运行安装脚本**（最干净）：
   ```bash
   bash "<插件根>/scripts/install.sh"
   ```
   脚本会复制 Concord 本体到 `~/.claude/`，并自动处理 Superpowers 依赖（已装跳过、未装 clone）。

3. **若脚本无法运行**（如环境无 bash），按 `INSTALL.md` 的「第 4 节 手动安装步骤」用 cp 命令完成复制，
   并同样处理 Superpowers（检测 `~/.claude/skills/writing-plans`，缺失则 `git clone https://github.com/obra/superpowers.git` 后复制其 `skills/`）。

4. **完成后提示用户**：重启 CC GUI / Claude Code 使配置生效；输入 `/` 应能看到
   `/concord` `/concord-summary` `/concord-review` `/concord-decision-test` `/install-concord`。

## 注意
- 全局目录 `~/.claude/`：Windows 实际为 `C:\Users\<用户名>\.claude`。
- `usr/` 仅含模板，复制不会覆盖用户已建的团队 / 项目规范。
- Superpowers 是可选依赖（git clone obra/superpowers 复制 skills/），本技能已能自动处理；Concord 不再依赖外部 OpenSpec，方案文档由自身 `.concord/` + `docs/concord/01规划/` 管理。
- CC GUI（codemoss 外壳）不支持 `/plugin` 命令，一律用复制文件方式，不要尝试 `/plugin install`。
