# Concord 安装指南（INSTALL.md）

> 本文件是 Concord 插件的**安装入口**。任何 AI Agent（Claude / CodeBuddy / 其他）读完本文件后，
> 都能自动完成安装——也可以直接由你手动执行。两种路径都行。

---

## 0. Concord 是什么（一句话）

Concord 是一个 Claude Code 插件：4 个专职 AI 角色（规划 / 实施 / 审查 / 总结）+ 一份"契约"
（意图锁 + 约束清单）+ 自动分级（S/M/L/XL）+ 你拍板的决策点。让多 Agent 协作写代码不跑偏。

---

## 1. 前置条件

| 依赖 | 用途 | 是否必须 |
|---|---|---|
| **Claude Code / CC GUI** | 运行环境（CLion 插件或 VSCode 扩展） | 必须（你已有） |
| **Git** | 安装时拉取 Superpowers 源码 | 仅自动安装 Superpowers 需要时；装不上可手动下源码包 |

> ⚠️ **CC GUI（codemoss 外壳）过滤了 `/plugin` 命令**，所以**不走** `/plugin install`，
> 一律用下面的"复制文件到 `~/.claude/`"方式。这与官方 Claude Code 不同，请注意。

> 全局目录 `~/.claude/`：Windows 实际是 `C:\Users\<你的用户名>\.claude`；
> 本文件与脚本统一用 `$HOME/.claude` 表示。

> **不固定依赖版本**：Superpowers 安装时取仓库**最新**，不在任何地方写死版本号。

---

## 2. 安装方法（任选其一）

### 方法 A：一键脚本（推荐）

在 **Concord 插件根目录**（即本 `INSTALL.md` 所在目录）下执行：

```bash
bash scripts/install.sh
```

脚本会：
1. 复制 `agents / skills / commands / references / usr` 到 `$HOME/.claude/`；
2. 检测 Superpowers：**已装则跳过**，未装则自动 `git clone` 并复制其 `skills/`；
3. 若 Superpowers 因网络超时 / 无网络而**安装失败**，脚本会**明确报告并退出**，不会静默继续——
   此时由读取本文件的 Agent 按第 4 节停下来问你怎么办。

### 方法 B：让 Agent 读本文自动装

把本文件 `INSTALL.md` 交给任意 Agent，说："**按 INSTALL.md 安装 Concord**"。
Agent 会执行与方法 A 等价的复制 + 依赖处理步骤（见第 5 节手动步骤）。
当依赖装不上时，Agent 会按第 4 节**停下用可点击选项问你**。

### 方法 C：已加载插件时升级 / 重装

若 Concord 已部分加载，直接输入：

```
/install-concord
```

该 skill 会定位插件根并运行安装脚本（逻辑同方法 A）。

---

## 3. 依赖说明（不固定版本）

### Superpowers（obra 出品，可选依赖）
复用其 TDD / 系统化调试 / 代码审查等技能。
- 已安装（检测到 `~/.claude/skills/writing-plans`）则跳过。
- 未安装则自动 `git clone https://github.com/obra/superpowers.git`（取最新），复制 `skills/` 到全局。

> 取最新、不固定版本。如果你机器上已经装过，就不必重复。
>
> **OpenSpec 已不再依赖**：Concord 现在自管方案文档（`.concord/project.md` + `docs/concord/01规划/` 下的提案 / 设计 / 任务），不再使用外部 OpenSpec，无需安装。

---

## 4. 依赖无法下载时怎么办（Agent 必读）

当安装脚本出现以下失败（网络超时 / 无网络 / 被拦截），**Agent 不要静默跳过，
必须停下来，用可点击选项问用户**：

- `git clone https://github.com/obra/superpowers.git` 超时或失败

**问法（用 AskUserQuestion 风格的可点击选项）：**

> 安装 Superpowers 时网络失败。你想怎么处理？
> - **A. 我自己手动装这个依赖** —— 你给我手动安装命令，我装好后再重跑 `bash scripts/install.sh`
> - **B. 我已下载好源码包，放在 `<路径>`** —— 你从本地路径继续安装，不用联网

**分支处理：**
- 选 A：Agent 把手动安装命令告诉用户（见第 5 节手动步骤的对应部分），**等用户确认装好后**再重跑安装脚本收尾。
- 选 B：用户提供本地路径后，Agent 从本地安装，不再联网：
  - Superpowers：把 `<用户路径>/skills/` 复制到 `$HOME/.claude/skills/`

> 关键点：**确认用户已处理好（手动装好 / 源码包就位）之后，才算完整安装完成**。不要在网络失败时假装成功。

---

## 5. 手动安装步骤（脚本不可用 / 网络失败时的兜底）

```bash
# 1) 复制 Concord 本体
SRC="<Concord 插件根目录>"      # 即本 INSTALL.md 所在目录
DST="$HOME/.claude"

cp -R "$SRC/agents"     "$DST/"
cp -R "$SRC/skills"     "$DST/"
cp -R "$SRC/commands"   "$DST/"
cp -R "$SRC/references" "$DST/"
cp -R "$SRC/usr"        "$DST/"     # 仅模板，不会覆盖你的规范

# 2) 安装 Superpowers（可选依赖；取最新，不固定版本）
#    方式一：有网直接 clone
git clone https://github.com/obra/superpowers.git /tmp/superpowers
cp -R /tmp/superpowers/skills/. "$DST/skills/"
#    方式二：无网，用你下载好的源码包
#    cp -R "<你下载解压的路径>/skills/." "$DST/skills/"
```

---

## 6. 验证

```bash
ls "$HOME/.claude/agents" | grep -E "planner|plan-reviewer|implementer|code-reviewer|summarizer"
```

在 CC GUI 里输入 `/`，应能看到：`/concord` `/concord-summary` `/concord-review`
`/concord-decision-test` `/install-concord`。

---

## 7. 升级与维护

- **升级 Concord**：重新运行 `bash scripts/install.sh`（或 `/install-concord`）。
  脚本只覆盖同名文件、不会删除你 `~/.claude/` 下的其他内容。
- **`usr/` 是用户数据**：团队规范 `_team.md`、项目规范指针都在这。脚本复制时只动同名模板，
  **不会覆盖**你维护的规范。升级 Concord 无需（也不应）手动删除 `usr/`。
- **升级 Superpowers**：重跑安装脚本会重新 clone 最新版；或按第 5 节手动更新。

---

## 8. 卸载

```bash
rm -f "$HOME/.claude/agents/planner.md" \
      "$HOME/.claude/agents/plan-reviewer.md" \
      "$HOME/.claude/agents/implementer.md" \
      "$HOME/.claude/agents/code-reviewer.md" \
      "$HOME/.claude/agents/summarizer.md"
rm -rf "$HOME/.claude/skills/project-init" \
       "$HOME/.claude/skills/triage" \
       "$HOME/.claude/skills/review-standard" \
       "$HOME/.claude/skills/install-concord"
rm -f "$HOME/.claude/commands/concord.md" \
      "$HOME/.claude/commands/concord-summary.md" \
      "$HOME/.claude/commands/concord-review.md" \
      "$HOME/.claude/commands/concord-decision-test.md"
# 注意：usr/ 下的团队/项目规范是用户资产，默认保留；如需清理请单独处理。
```

> Superpowers 是独立依赖，不在上述卸载范围内；按需自行移除。
