---
name: review-standard
description: 管理代码审查规范。两层模型——(1) 强制层 team 规范(最高、不可覆盖，存 usr/_team.md)；(2) 补充层：项目规范(.concord/review-standards.md, 存在则跳过usr/全局/默认) 或 全局 ~/.claude/references/review-standards.md(可被覆盖/追加/定点改)。支持自动按项目语言生成规范模板、配置 team 规范、列出规范。当用户说"为当前项目生成 review 规范模板""配置 team 规范""覆盖/追加内置规范""列出 review 规范""重置 review 规范"时调用。
---

# Review 规范管理 skill

Concord 审查规范是**两层**结构：

- **强制层（team 规范）**：`~/.claude/usr/review-standards/_team.md`（若存在）。**最高等级、始终强制应用、不可被任何其他层关闭或覆盖。** 用户自定义 / 项目 / 默认 都是它的并列补充。
- **补充层（仅一层生效）**：
  - 若当前项目存在 `.concord/review-standards.md` → 用它作为补充层，**不再使用 usr/ 其他规范、全局、默认**。
  - 否则用 `~/.claude/references/review-standards.md`（用户自定义或默认内置）。

> 即：team（强制，永远在）→ 项目文件（有则用，且屏蔽其他补充）→ 全局/默认。

## 规范文件格式（简单约定）
任何规范文件（team / 项目 / 全局）都遵循同一种简单格式：

```markdown
# Review 规范：<名称>

> 格式：## 通用 对所有文件生效；## 适用语言：X 仅对该语言文件；## 适用后缀：.ext 仅对该扩展名。
> 规则用 "- " 一条一行，不涉及代码格式。

## 通用
- 正确性：边界条件（空/单元素/极大极小/越界）必须处理
- 错误处理：不得静默吞掉错误
- 资源管理：句柄/连接/锁必须成对释放
- 安全：外部输入校验，密钥不硬编码

## 适用语言：C/C++
- 内存：禁止泄漏/越界/悬垂
- 禁止未定义行为

## 适用后缀：.py
- 禁止 bare except / 可变默认参数
```

- **通用**：所有文件都适用。
- **适用语言：X**：仅当变更文件属于该语言时适用（按扩展名/构建文件判定）。
- **适用后缀：.ext**：仅当变更文件扩展名匹配时适用。
- 冲突处理：team 层规则优先于补充层；同层内按出现顺序。

---

## 用法一：为当前项目生成规范模板（自动按语言）
触发："为当前项目生成 review 规范模板""给我建个项目的 review 规范"
1. **探测项目语言**：
   - 用 Glob 统计常见扩展名（`**/*.cpp` `**/*.c` `**/*.h` → C/C++；`**/*.java` → Java；`**/*.py` → Python；`**/*.js` `**/*.ts` → Node.js/JS；`**/*.go` → Go；另有 `**/*.rs` `**/*.rb` 等可选），排除 `node_modules/` `.git/` `build/` `dist/`。
   - 读构建文件辅助判定：`CMakeLists.txt`/`*.pro` → C/C++；`go.mod` → Go；`package.json` → Node.js/JS；`pyproject.toml`/`requirements.txt`/`setup.py` → Python；`pom.xml`/`build.gradle` → Java。
   - 取出现最多的 1~3 种语言；若完全探测不到或歧义大，用 AskUserQuestion 让用户选。
2. **创建目录与文件**：`mkdir -p <项目根>/.concord`，写入 `<项目根>/.concord/review-standards.md`，内容为根据上述格式生成的模板（含 `## 通用` + 每种探测语言的 `## 适用语言：X` 空小节 + 示例 `## 适用后缀`）。
3. 确认："已为项目生成规范模板：`.concord/review-standards.md`，含通用维度与 <语言列表> 的专属小节，直接在对应位置填规则即可。该文件仅对本项目生效。"

## 用法二：配置 team 规范（最高、强制、不可覆盖）
触发："配置 team 规范：<md路径>""设置团队规范"
1. Read 用户给的规范文件（须符合上述格式）。
2. 写入 `~/.claude/usr/review-standards/_team.md`（目录不存在则创建）。
3. 确认："已配置 team 规范（存于 usr/review-standards/_team.md）。它将作为最高强制层，所有项目的审查都会应用，且不可被项目/全局/默认规范覆盖。"
> 注意：`_team.md` 受保护——用法三/四的覆盖/追加只动全局文件，绝不触碰它；也不存在"关闭 team"的操作。

## 用法三：覆盖 / 追加 全局规范（补充层之默认）
触发："用这个文件**覆盖**内置规范：<路径>""**追加**我的规则""给内置加 Rust"
- 覆盖：整份替换 `~/.claude/references/review-standards.md`（首次前备份 `pristine.md`）。
- 追加：把内容追加/合并进该文件。
- 这层是"用户自定义/默认"，属于 team 的补充，项目文件存在时会被项目文件遮蔽。

## 用法四：定点改 / 重置 全局规范
- 定点改："把全局规范第 3 条改成…" → Edit 对应位置。
- 重置："重置 review 规范" → 从 `review-standards.pristine.md` 恢复全局文件（不影响 team、不影响项目文件）。

## 用法五：本次临时指定（不持久化）
触发："用 Go 规范审查这次""这次按 <某文件> 审" → 仅本次生效，不改任何文件。

## 用法六：列出 / 查看规范
触发："列出所有 review 规范""当前生效的是哪些"
- 列出：`~/.claude/usr/review-standards/_team.md`（若有，标注"强制层"）；当前项目 `.concord/review-standards.md`（若有，标注"项目层"）；全局 `~/.claude/references/review-standards.md`（标注"默认/自定义层"）。
- 读取并展示当前项目实际会生效的层组合。

## 注意
- **两层不混**：team 永远强制在顶；补充层三者取一（项目文件 > 全局/默认）。
- 项目规范必须是真实文件 `.concord/review-standards.md`，存在即屏蔽 usr/全局/默认。
- 规范**不涉及代码格式**（缩进/括号/命名大小写），聚焦实质问题。
- 升级 Concord 时**排除 `usr/` 目录**，否则会丢失 team 规范等用户数据。
