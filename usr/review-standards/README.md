# review-standards 用户规范仓库（usr 区）

本目录是 Concord 的**用户区**，集中存放**强制层 team 规范**等跨项目共享、且不宜散落的文件。

## 本目录当前用途
- **`_team.md`**：team 规范（最高等级、强制、不可被覆盖）。由 `review-standard` skill 的"配置 team 规范"写入。
  - 路径：`~/.claude/usr/review-standards/_team.md`
  - 所有项目的审查都会应用它，且项目 / 全局 / 默认规范都不能关闭或覆盖它。
  - 格式与项目/全局规范一致（见下）。

## 项目规范在哪里？
**不在本目录。** 项目专属规范是项目里的真实文件：`<项目根>/.concord/review-standards.md`。
- 一旦项目有这个文件，审查**只**用它作为补充层，**不使用本 usr/ 目录里的其他规范、也不使用全局/默认**。
- 它随项目版本库走，方便团队共享项目级规则。

## 规范格式（三层通用）
```markdown
# Review 规范：<名称>
## 通用
- 对所有文件生效的规则
## 适用语言：C/C++
- 仅对该语言文件生效
## 适用后缀：.py
- 仅对该扩展名文件生效
```
规则用 `- ` 一条一行，不涉及代码格式（缩进/括号/命名大小写）。

## ⚠️ 升级注意
本 `usr/` 目录是**用户数据**（含你的 team 规范），重新复制 Concord 插件时务必**排除 `usr/`**，否则会覆盖。
复制示例（不含 usr）：
```bash
SRC="$HOME/concord"; DST="$HOME/.claude"
cp -r "$SRC/agents" "$SRC/skills" "$SRC/commands" "$SRC/references" "$DST/"
```
