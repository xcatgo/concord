# Concord — 多 Agent 契约驱动开发工作流 · 使用说明书

> 一句话理解：**Concord = 4 个专职 AI 角色 + 一份"契约"（意图锁 + 约束清单）+ 自动分级 + 你拍板的决策点**。
> 你只管提需求、在关键节点确认，其余规划/实施/审查/总结交给不同角色协作完成，且执行绝不会跑偏。

---

## 目录

0. [先看这个：核心概念](#0-先看这个核心概念)
1. [适用环境与前置条件](#1-适用环境与前置条件)
2. [安装部署](#2-安装部署)
3. [模拟使用场景](#3-模拟使用场景)
4. [详细使用步骤（端到端）](#4-详细使用步骤端到端)
5. [命令参考](#5-命令参考)
6. [模型分层配置详解](#6-模型分层配置详解)
7. [与 spec-superflow 的对比](#7-与-spec-superflow-的对比)
8. [常见问题 FAQ](#8-常见问题-faq)
9. [插件文件结构](#9-插件文件结构)
10. [代码审查规范（内置 + 自定义）](#10-代码审查规范内置-自定义)
11. [升级与维护](#11-升级与维护)

---

## 0. 先看这个：核心概念

不用懂原理，记住这四件事就能用：

### 0.0 多需求并存（v0.4.0+）

每个需求有独立 GUID（标准 36 字符 UUID v4，绝对唯一）+ 独立目录 `docs/concord/<seq>-<name>/`，互不覆盖。

- **guid** = 真实身份，**永不动**（agent 委派、日志、commit 关联全用它）
- **seq + name** = 展示，可改（文件夹名 `<seq>-<name>`）
- **元数据文档 `<name>.md`** = 该需求单一可信源（frontmatter + 阶段历史 + Git 记录 + 决策）
- **state.md** = 全局路由（极简，只做 focus + 最小索引）

主会话自动维护所有需求列表，**多需求可并存**（如同时跑 3 个需求），master 索引 `docs/concord/_requirements.md` 一目了然。完整架构见 `docs/lifecycle-architecture.md`。

### 0.1 四个角色（agent）

| 角色 | 干什么 | 用什么模型档 | 你能看到它 |
|---|---|---|---|
| **planner-reviewer** | 规划方案 + 审核方案（同一个人，但两个阶段） | opus（最强） | 出方案文档、问你"理解对不对" |
| **implementer** | 真正写代码（TDD 驱动） | sonnet（平衡） | 改文件、跑测试 |
| **code-reviewer** | 代码审查，挑毛病 | opus（最强） | 出审查报告，有 blocker 打回 |
| **summarizer** | 写阶段总结（增量记忆） | haiku（最轻） | 出总结文档 |

> 模型档是"档位别名"，具体用哪个模型由你 cc switch 决定，换模型只改一处（见第 6 节）。

### 0.2 契约桥接（防跑偏的关键）

规划阶段和实施阶段最容易"脱节"——规划写得很好，实施时 AI 顺手就改了不该改的地方（scope creep）。Concord 用两样东西焊死：

- **意图锁**：planner 在方案顶部写一句话，锁定"这次到底要干什么、不干什么"。
  例：`## 意图锁：为图片添加水印，不改动压缩流程`
  implementer 开工前必读，任何偏离意图的"顺手改动"必须停下来问你。
- **约束清单**：tasks.md 每个任务带"硬约束"字段（性能 / 兼容性 / 安全），implementer 每完成一项对照检查，不满足不算做完。

### 0.3 四个决策点

| 决策点 | 出现的时机 | 你要做什么 |
|---|---|---|
| **DP1 需求确认** | 规划前 | planner 复述它理解的你的需求，你说"对"或"不对" |
| **DP2 终审方案** | 方案定稿后 | 看方案文档，确认方向对不对 |
| **DP3 确认实施** | 实施前 | 确认实施方案，可以动手了 |
| **DP4 批次确认** | 实施过程中（仅 L/XL 大需求） | 每批任务做完暂停，你说"继续"才走下一批 |

> DP2/DP3 由 Claude Code 的 `plan` 模式强制停顿保证，不是靠 AI 自觉。

### 0.4 分级路由（S/M/L/XL）

你不用自己判断需求大小，`triage` 技能自动判：

| 级别 | 判据（影响文件数 / 是否跨模块） | 走的流程 |
|---|---|---|
| **S** | 改 1~2 个文件、不跨模块 | 直接实施 → 审查（无决策点） |
| **M** | 改少量文件、单模块内 | DP1 → 规划 → 实施 → 审查 |
| **L** | 跨模块、多个文件、需设计 | 完整 14 步（DP1~DP4） |
| **XL** | 大型重构 / 新子系统 | 完整 14 步 + 多轮迭代 + 强制总结 |

---

## 1. 适用环境与前置条件

- **IDE**：CLion（用 CC GUI 插件）或 VSCode（用 Claude Code 扩展）。两者共享 `~/.claude/`，agent 配置通用。
- **必需**：**cc switch**——把 opus/sonnet/haiku 三档映射到你手上的真实模型（见第 6 节）。
- **可选依赖（由安装脚本处理，不固定版本）**：
  - **Superpowers**：提供 TDD / 系统化调试 / 代码审查技能。安装脚本会按需 `git clone` 其 skills（取最新）。
  - 装不上时，安装脚本会停下问你要「自己手动装」还是「下载源码包后从本地继续」，详见根目录 `INSTALL.md`。

> 验证：在 CC GUI 的对话框问"你有哪些技能"，应能看到 `test-driven-development`、`requesting-code-review` 等 Superpowers 技能（若已装），以及 `project-init`、`triage`（Concord 自带）。

> 注：Concord 与项目语言无关，C++/Go/Python/JS 等任意语言的项目都能用，以上验证步骤与语言无关。

---

## 2. 安装部署

> **一句话**：在插件根目录执行 `bash scripts/install.sh` 即可，或把根目录的 `INSTALL.md` 交给任意 Agent 自动装。CC GUI 外壳过滤了 `/plugin` 命令，所以**不走** `/plugin install`，统一用「复制文件到 `~/.claude/`」方式。

### 2.1 推荐：一键安装脚本

```bash
# 在 Concord 插件根目录（即 INSTALL.md 所在目录）下执行
bash scripts/install.sh
```

脚本会：① 复制 `agents/skills/commands/references/usr` 到 `~/.claude/`；② 检测 Superpowers，**已装则跳过**，未装则自动 `git clone` 并复制其 `skills/`；③ 提示重启。

### 2.2 让 Agent 自动装（最省事）

把插件根目录的 **`INSTALL.md`** 交给任意 Agent（Claude / CodeBuddy / 其他），说"按 INSTALL.md 安装 Concord"，它就会执行等价步骤并帮你验证。

### 2.3 已加载插件时升级 / 重装

若 Concord 已部分加载，输入 `/install-concord` 即可（逻辑同 2.1）。

### 2.4 前置依赖

| 依赖 | 用途 | 安装 |
|---|---|---|
| **Superpowers** | TDD / 系统化调试 / 代码审查技能 | 安装脚本自动拉取（已装则跳过） |

### 2.5 重启生效

新复制的 agent / skill / command 需要**重启 CLion 的 CC GUI 面板**（或 Claude Code）才能加载。重启后输入 `/`，应能看到 `/concord`、`/concord-summary`、`/concord-review`、`/concord-decision-test`、`/install-concord`。

> 完整的手动安装、升级、卸载步骤见插件根的 **`INSTALL.md`**。

---

## 3. 模拟使用场景

> **版本说明**：本节按 **v0.4.0+** 行为编写。v0.4.0 之前版本（单需求 / 无 `<name>.md` / 无 commit 检查点 / 无对话优先）行为差异较大，详见 [§0.0 多需求并存](#00-多需求并存v040) 和 [§12 项目文档索引](#12-项目文档索引)。

下面用 4 个场景演示 v0.4.0+ 工作流：**单需求完整链路、多需求并存、沟通原则、commit 检查点**。

### 虚拟项目：ImgTool

图片处理命令行工具（语言不限，C++/Go/Python 都适用）。

---

### 场景 A：S 级 —— 给 ImgTool 加 `--version` 参数 [v0.4.0+]

**你输入：**
```
/concord 给 ImgTool 的命令行入口加一个 --version 参数，打印当前版本号
```

**实际发生（v0.4.0+ 完整链路）：**

1. **triage 判级 + 元数据** [v0.4.0+]
   - 检测 state.md → 无活跃需求 → `new_requirement=true`
   - 判定 S（只改一个文件）
   - 创建 `<add-version-flag>.md`（frontmatter: GUID/seq/status/phase）
   - master 索引 `_requirements.md` 追加新行

2. **planner-reviewer 开工检查**（首次用 → 自动 `project-init`）

3. **◆ DP1 需求确认** [v0.4.0+ 对话优先]
   - planner 在主会话复述（**不直接生成文档**）：
     > 我的理解：在 main.cpp 入口处加 `--version` 参数，输出 `IMAGE_TOOL_VERSION` 常量。不改其他行为。对吗？
   - 你回复"对"

4. **implementer 实施**（TDD：先写版本号输出测试）

5. **v0.4.0+ commit 检查点** [v0.4.0+ 新增]
   - implementer 每批完成后**自动弹出**：
     > 本批改动：
     > - M src/main.cpp
     > - M tests/test_version.cpp
     > - Untracked: 无
     > - 拟定 message: `Requirement-550e8400-e29b-41d4-a716-446655440000/0001/add-version-flag: 实现 --version 参数`
     > - 是否接受？(y/n)
   - 你回复 `y` → 执行 `git commit`
   - `<add-version-flag>.md` **自动追加**"Git 记录"章节：
     ```
     - abc1234 (2026-07-20) 实现 --version 参数
       - src/main.cpp, tests/test_version.cpp
     ```

6. **code-reviewer 审查**（结果写入 `<add-version-flag>.md`）

7. **阶段总结** [v0.4.0+ 同步元数据]
   - `/concord-summary` → frontmatter `status: planning → done`

**你要做：** DP1 回"对" / commit 检查点回"y" / 完成时 `/concord-summary`

**预期结果：**
- `--version` 可用，无编译警告
- `git log` 有 `Requirement-...` 格式 commit
- `<add-version-flag>.md` 完整记录全生命周期

---

### 场景 B：L 级 —— 给 ImgTool 增加批量图片压缩功能 [v0.4.0+]

**你输入：**
```
/concord 给 ImgTool 增加批量压缩图片的功能，支持压缩质量/输出目录/并发数
```

**实际发生（v0.4.0+ 完整链路）：**

1. **triage 判级 + 元数据**
   - 判定 L（跨模块：参数解析 + 压缩引擎 + 并发控制）
   - 创建 `<batch-compress>.md`（seq=0002）

2. **◆ DP1 对话优先 + 沟通原则** [v0.4.0+]
   - planner 在主会话复述（**不直接生成文档**）：
     > 我的理解：新增批量压缩子命令，
     > input=输入目录, quality=1-100, output=输出目录, jobs=N。
     > 不改变单图处理流程，保持原 EXIF 信息。
     >
     > 我注意到 quality 默认 75 偏激进（高压缩/有损），
     > 建议默认 85（更平衡）。对吗？
   - 你回复"对，默认 85"
   - 决策自动写入 `<batch-compress>.md` 的"决策记录"章节

3. **规划产物** 落到 `docs/concord/0002-batch-compress/00需求/01规划/02实施/03审查/04总结/`
   - `<batch-compress>.md` 元数据文档同步维护

4. **◆ DP2 终审 + 沟通原则** [v0.4.0+]
   - 你看 design.md 后，agent **主动指出风险**：
     > jobs=N 在 Windows 上并发受限（IOCP 限制），
     > 建议默认 N=min(8, CPU核心数)，
     > 用 std::async + semaphore 限制并发度
   - 你采纳 → 决策写入元数据

5. **◆ DP3 确认实施**

6. **实施分批 + commit 检查点** [v0.4.0+]
   - 第 1 批：参数解析 → commit `Requirement-.../0002/batch-compress: 参数解析`
   - 第 2 批：压缩引擎 → commit `...: 压缩引擎`
   - 第 3 批：并发控制 → commit `...: 并发控制`
   - 每批 commit 哈希**自动回填** `<batch-compress>.md`

7. **code-reviewer 审查**（结果写入 `<batch-compress>.md`）

8. **阶段总结** → `<batch-compress>.md` `status: planning → done`

**你要做：** DP1/DP2/DP3 拍板 / 每批 commit 回"y" / 完成时 `/concord-summary`

**预期结果：**
- 批量压缩功能可用，单图处理流程未受影响
- `git log` 有 3 个 `Requirement-...` 格式 commit
- `<batch-compress>.md` 完整记录所有决策 + commit + 审查

---

### 场景 C：多需求并存 [v0.4.0+ 新增能力]

> v0.4.0 之前版本只能串行处理一个需求。

```
已有：0001 (--version) 已完成归档
state.md 路由表为空

你输入 A：/concord 加 --debug 参数
  → triage 创建 0002 (<add-debug-flag>.md)，等待 DP1

你立刻输入 B：/concord 重构 main.cpp 参数解析
  → triage 检测到 0002 还在 DP1
  → [v0.4.0+ 新增] 主动询问：
     "检测到 0002 还在 DP1，这个新需求：
      A) 加入 0002 一起规划
      B) 独立创建 0003
      C) 替换 0002"
  → 你选 B → 创建 0003 (<refactor-args>.md)
```

**主会话视角（`_requirements.md`）：**
```
0001 ✓ 已完成 add-version-flag
0002 📋 规划中 add-debug-flag (DP1 待确认)
0003 📋 规划中 refactor-args (DP1 待确认)
```

**切换命令：**
- `/concord 0002` → 跳到 0002 继续 DP1
- `/concord 0003` → 跳到 0003
- `/concord-list` → 列出所有需求 + 状态
- 每个需求独立 commit、独立 `<name>.md`

---

### 场景 D：沟通原则 —— Agent 主动质疑 [v0.4.0+ 新增]

> v0.4.0+ 所有 agent 顶部加载 `references/communication-principles.md`，要求不盲从用户。

**示例 1：agent 主动质疑 + 给替代方案**

```
你：/concord 把日志系统改成单例模式

planner：
  我需要先澄清一下你的需求。

  [v0.4.0+ 沟通原则触发]
  ImgTool 日志是多模块共享的：
    - main.cpp 启动期就有日志调用
    - 压缩引擎异步线程
    - 错误处理回调

  单例的问题：
    1. 启动期未初始化会段错误
    2. 退出期异步线程销毁有竞态
    3. 测试无法 mock

  替代方案：
    A) 静态函数 + 全局对象（最简单）
    B) 依赖注入（推荐，可测试）
    C) Service Locator（折中）

  你的意图是？
```

**示例 2：用户坚持时，agent 不强行反对但加保护**

```
你：就用单例吧，我不在意测试

planner：
  明白。我会加两个保护措施：
    1. main() 入口显式初始化（防启动期崩溃）
    2. 退出期 flush + 标记只读（防退出期竞态）

  增加 ~20 行代码，能避免最常见的两个崩溃。接受吗？

  → 你：接受
  → 决策写入 <name>.md：用户明确要求单例，agent 附加启动/退出保护
```

**沟通原则 6 条：**
1. 不盲从用户（觉得有问题会明确说出来）
2. 主动给理由（不是"我觉得不好"，而是"会引入 X 问题"）
3. 给替代方案（不止指出问题，还给可执行方案）
4. 主动提醒风险（不藏私）
5. 不假装同意（反对时明确表态）
6. 讨论而非争论（用户拍板后执行）

所有决策写入 `<name>.md` 的"决策记录"章节。

---

## 4. 详细使用步骤（端到端）[v0.4.0+]

> **版本说明**：本节按 **v0.4.0+** 行为编写。每个步骤会标 `[v0.4.0+]` 提示相比之前版本的变化。

以场景 B（批量压缩）为例，一步步照着做：

### 步骤 1：打开项目与 CC GUI
在 CLion（或任意装了 Claude Code 扩展的 IDE）打开你的项目，确保 CC GUI 面板已加载（能看到对话框）。

### 步骤 2：启动工作流
在对话框输入：
```
/concord 给 ImgTool 增加批量图片压缩功能，支持压缩质量/输出目录/并发数
```
回车后，主 agent 会加载 `triage` 技能判级。

### 步骤 3：看分级结果
CC GUI 会显示：`[triage] 判定级别：L（跨模块，多文件）`。
> 觉得判错？直接说"这其实是 M 级"，主 agent 会调整路径。

### 步骤 4：首次使用 —— 自动初始化（仅第一次）
如果是项目第一次用 Concord，planner-reviewer 检测到没有 `.concord/project.md`，自动运行 `project-init`：
- 创建 `.concord/project.md` 技术栈模板
- 提示确认技术栈（语言版本 / 框架 / 构建工具）

**你要做：** 确认或补充技术栈，回车继续。

### 步骤 5：◆ DP1 需求确认 [v0.4.0+ 对话优先]

planner **不直接生成文档**，而是在主会话复述理解 + 主动给建议：

```
planner：
  我的理解：新增批量压缩子命令，
  input=输入目录, quality=1-100, output=输出目录, jobs=N。
  不改变单图处理流程，保持原 EXIF 信息。

  我注意到 quality 默认 75 偏激进，
  建议默认 85（更平衡）。对吗？
```

**你要做：** 回复 `对` / `没错` / 或直接说哪里理解错了。

DP1 通过后，triage 自动创建 `<name>.md` 元数据文档（v0.4.0+ 新增）和产品目录 `docs/concord/<seq>-<name>/`。

### 步骤 6：看规划方案 + ◆ DP2 [v0.4.0+ 沟通原则 + 元数据]

planner 产出落到 `docs/concord/0002-batch-compress/01规划/`：
- `02_提案.md`（为什么做，顶部带 `[TOC]`）
- `03_设计.md`（顶部带"意图锁"）
- `04_任务.md`（每个任务带"硬约束"）

同时 `<batch-compress>.md` 元数据文档自动维护：阶段状态、决策记录、Git 记录占位。

**你要做：** 打开 design.md 看方案。agent 会**主动指出风险 + 给替代方案**：

```
planner：
  我注意到 jobs=N 在 Windows 上并发受限，
  建议默认 N=min(8, CPU核心数)，
  用 std::async + semaphore 限制并发度。采纳吗？
```

回复 `确认` / `可以`，决策自动写入 `<batch-compress>.md`。

### 步骤 7：◆ DP3 确认实施
方案细化后，planner 提示"可以开始实施了"。
**你要做：** 说 `开始` / `确认`。

### 步骤 8：实施与 ◆ DP4（L/XL 才有）[v0.4.0+ commit 检查点]

implementer 开始改代码。L/XL 级分批（每 3-5 个 task 一批），**每批完成后自动弹出 commit 检查点**：

```
本批改动（第 1 批）：
  M src/cli/args.cpp
  M tests/test_args.cpp
  A src/cli/args.h
Untracked: build/ (建议加入 .gitignore)
拟定 commit message:
  Requirement-550e8400-e29b-41d4-a716-446655440000/0002/batch-compress: 参数解析
是否接受？(y/n)
```

**你要做：**
- 回复 `y` → implementer 执行 commit
- 回复 `n` → 修改 message 或跳过本批
- 回复 `e` → 编辑 message 后再决定

**commit 后自动回填：** `<batch-compress>.md` 的"Git 记录"章节追加：
```
- abc1234 (2026-07-20) 参数解析
  - src/cli/args.cpp, src/cli/args.h, tests/test_args.cpp
```

> **v0.4.0 之前行为**：implementer 不主动提交，每批只汇报进度让你手动处理。

### 步骤 9：代码审查
实施完，code-reviewer 介入：
- 有 **blocker**：打回 implementer 修复后重审
- 只有 **suggestion**：可忽略

审查结果自动追加到 `<batch-compress>.md` 的"代码审查"章节。

**你要做：** 看审查报告，决定接受建议或让 AI 改。

### 步骤 10：阶段总结 [v0.4.0+ 元数据同步]
随时（推荐每个需求做完）输入：
```
/concord-summary
```
summarizer 行为：
- 读上一份总结，只追加本次新增
- 输出到 `docs/concord/0002-batch-compress/04总结/`
- **同步更新** `<batch-compress>.md` 的状态：
  - frontmatter `status: planning → done`
  - `phase: 实施中 → 已完成`
- 更新 master 索引 `_requirements.md`

### 步骤 11：最终 commit 检查点 [v0.4.0+ 新增]

实施 + 审查 + 总结全部完成后，**主流程还会做一次最终 commit 检查点**：
- 列出所有 untracked 文件
- 列出所有未提交改动
- `.gitignore` 候选
- 拟定汇总 commit message（如 `Requirement-.../0002/batch-compress: 阶段总结`）

**你要做：** 回复 `y` 执行，或 `n` 跳过。

> 与步骤 8 的区别：步骤 8 是每个实施批次的 commit 检查点，步骤 11 是最终汇总的 commit 检查点。

### 步骤 12：归档（可选）[v0.4.0+ 路径变更]

归档路径在 v0.4.0+ 变更为：
```
.concord/archive/<guid>/<seq>-<name>/<stagedir>/<时间戳>/
```

例如 0002 需求归档到：
```
.concord/archive/550e8400-e29b-41d4-a716-446655440000/0002-batch-compress/04总结/2026-07-20-1830/
```

**自动同步：** `<batch-compress>.md` 也复制到归档目录，确保归档后可追溯。

---

## 5. 命令参考

| 命令 | 作用 | 何时用 |
|---|---|---|
| `/concord <需求>` | 启动完整工作流（triage 判级 → 按级别委派 agent → 遇决策点停下）；支持 `/concord <guid>` 切换 focus | 提任何开发需求时 |
| `/concord-list [active\|archived\|<guid>\|focus <guid>\|new]` | 列出/管理所有需求（活跃 + 已归档） | 多需求并存时查看/切换 focus |
| `/concord-summary` | 触发增量阶段总结 | 一个需求做完、或一个里程碑想留档时 |
| `/concord-review` | 触发代码审查（调用 code-reviewer 审当前变更） | 自己手改完代码想让 AI 审查时 |
| `/concord-link`（无参） | **v0.4.0+** 默认 scan：自动检测 `workspace_root`（≥2 个 git 项目的父目录），勾选后写入项目级 `docs/concord/linked-projects.md` + 个人级 `.concord/linked-projects.json`（dict）+ `.concord/state.md` frontmatter `workspace_root` | 首次接入项目、团队共享外部引用时 |
| `/concord-link <项目名或路径>` | 按名搜索（workspace_root 下）或注册绝对路径，写入 `.concord/linked-projects.json`（个人级 dict，覆盖项目级） | 想让本项目 AI 参考另一个项目源码时 |
| `/concord-link list` | 列出所有 linked 项目（项目级 MD + 个人级 JSON + 健康检查） | 查看已注册外部引用 |
| `/concord-link remove <name>` | 移除某个 linked 项目（默认个人级 JSON，可用 `--project` 移除项目级） | 清理过期引用 |
| `/concord-model apply` | 把当前 cc switch provider 的模型映射物化进部署态 agent（解决 CC GUI 下 subagent 别名不生效） | codemoss/CC GUI 环境、切了 provider 后 |
| `/concord-rollback [to <phase>]` | 显式回退到指定阶段（归档旧文档到 `.concord/archive/<guid>/<seq>-<name>/`、改 state.phase），代码改动按 git 处理 | 某阶段发现方案/实施有根本性错误要撤销重做时 |
| `/concord-resolve [apply\|status\|fix <guid>]` | 自动解决需求 seq 冲突（基于 guid 判定真实身份，仅 rename seq 文件夹） | 多人协作 merge 后、跨项目复制需求后清理 |

> 命令名带 `concord-` 前缀，避免与 Claude Code 内置命令（如 `/review` 审 PR）冲突。

---

## 6. 模型分层配置详解

Concord 的核心卖点：**4 个 agent 各用不同档位的模型**（规划/审查用强、总结用弱）。agent 文件 frontmatter 写的是档位别名 `opus/sonnet/haiku`，不是具体模型。

### 6.1 两种客户端，两套机制

| 客户端 | 别名能否自动解析 | 怎么做 |
|---|---|---|
| **官方 Claude Code CLI** | ✅ 能（env 正常透传） | 在 settings.json / 系统 env 配三档即可，agent 不动 |
| **CC GUI / codemoss** | ❌ 不能（subagent 不收到 env） | 必须 **apply 物化**：把具体名写进 agent 文件 |

> **为什么 CC GUI 下别名会坏**：codemoss 拉起 subagent 时不把 `ANTHROPIC_DEFAULT_OPUS_MODEL` 等 env 透传给子进程，别名 `opus` 回退到 claude.exe 二进制硬编码默认 `claude-opus-4-8`，网关 503。把具体名直接写进 agent 文件可绕过（claude.exe 必读 agent 文件才能 spawn）。

### 6.2 CC GUI 下配置（apply 物化）

1. 在 **cc switch** 的供应商 env 里填三档（以 geek 为例）：
   ```
   ANTHROPIC_DEFAULT_OPUS_MODEL   = gpt-5.5
   ANTHROPIC_DEFAULT_SONNET_MODEL = gpt-5.5
   ANTHROPIC_DEFAULT_HAIKU_MODEL  = gpt-5.4-mini
   ```
2. 跑一次 `/concord-model apply`（或安装/同步 Concord 后自动 apply）→ 把具体名写进 `~/.claude/agents/*.md`。
3. **切了 provider 后重跑一次** `/concord-model apply`（或等下次工作流 triage 开工自动自检）。
4. 完整设计见 `docs/model-mapping.md`，运行时速查见 `references/model-mapping.md`。

### 6.3 好处

- 今天用 geek、明天换 kimi/DeepSeek：**只改 cc switch 三档 + 重 apply**，4 个 agent 源码一个字不动。
- 源码 `concord/agents/*.md` **永远是别名**，不写死任何私有模型名 → 跨客户端安全、可直接分享给别人。

### 6.4 验证

CC GUI 下跑一个需求（或 `/concord-model status`），确认 planner/code-reviewer 用 opus 档、`summarizer` 用 haiku 档的具体名。若 subagent 报 `claude-opus-4-8` / 503，说明没 apply 或切 provider 后忘重 apply。

---

## 7. 与 spec-superflow 的对比

| | spec-superflow | Concord |
|---|---|---|
| 架构 | 单 agent + 9 skill 状态机 | 4 agent 多角色 + 契约桥接 |
| 模型分层 | ❌ 单模型 | ✅ opus/sonnet/haiku 三档 |
| 权限隔离 | ❌ 靠提示词 | ✅ tools/permissionMode 硬隔离 |
| 分级路由 | ❌ 靠人判断 | ✅ triage 技能自动判 S/M/L/XL |
| 契约桥接 | ✅ SHA256 哈希校验 | ✅ 意图锁 + 约束清单（轻量版） |
| 跨平台 | ✅ 7 平台 | ❌ Claude Code 专有 |
| 适用 | 跨平台团队 | 主力 Claude Code、在乎模型成本、要权限隔离的开发者 |

**一句话定位：** spec-superflow 是"跨平台通用款"，Concord 是"Claude Code 深度款"——用专有特性换来模型分层和角色硬隔离，适合像你这样主力 Claude Code 且在乎模型费用的开发者。

---

## 8. 常见问题 FAQ

**Q：CC GUI 里没有 `/plugin` 命令，怎么装？**
A：CC GUI（codemoss 外壳）过滤了 `/plugin`。改用本地复制法（见第 2 节），直接把 agent/skill/command 文件复制到 `~/.claude/`。

**Q：项目第一次用 Concord 会怎样？**
A：planner-reviewer 开工检查 `.concord/project.md`，不存在就自动跑 `project-init` 初始化（创建技术栈模板 + 建 `docs/concord/` 工作流文档树），然后提示你确认技术栈。

**Q：换模型要改很多地方吗？**
A：只改 cc switch 的三档映射（第 6 节那三行），agent 配置不动。

**Q：总结怎么触发？会不会每次从头重写？**
A：主动喊 `/concord-summary`。summarizer 会先读上一份总结，只追加本次新增，开头注明承接哪份，形成连续记忆链。

**Q：审核不通过怎么办？**
A：打回原 agent 并附带结构化评审意见（可行性/完整性/风险/遗漏项），最多 2 轮；第 3 轮升级由你介入。

**Q：分级判错了怎么办？**
A：triage 靠主 agent 自动判。若频繁判错，可在 `triage` 技能里加用户确认环节（目前默认不确认，先跑两周看准不准）。

**Q：实施时 AI 想顺手重构别的代码怎么办？**
A：意图锁 + 硬约束会拦。implementer 开工前读意图锁，任何偏离意图的改动必须停下问你；每任务的硬约束不满足不算完成。

**Q：Superpowers 能升级吗？**
A：Superpowers 不走 npm，只能从 GitHub 获取。你网络挡 GitHub 时，手动下载 zip 再复制 `skills/` 目录即可（OpenSpec 升级则一条 `npm update -g`）。

---

## 9. 插件文件结构

```
concord/
├── .claude-plugin/
│   └── plugin.json              # 插件元数据（name/version/description + 依赖声明）
├── INSTALL.md                   # ★ 安装入口：Agent 读它即可自动安装（含手动/卸载步骤）
├── scripts/
│   ├── install.sh               # ★ 一键安装脚本（复制本体 + 自动拉取 Superpowers + 模型物化）
│   └── apply-models.py          # 模型物化核心（读 cc switch provider → 写部署态 agent）
├── agents/                      # 4 个 subagent
│   ├── planner-reviewer.md      # 规划+审核（opus，写文档 acceptEdits，含 DP1/意图锁/硬约束）
│   ├── implementer.md           # 实施（sonnet，全工具，acceptEdits，读意图锁+DP4+约束对照）
│   ├── code-reviewer.md         # 审查（opus，只读，按 review-standards 规范审查）
│   └── summarizer.md            # 总结（haiku，只读+写文档，增量记忆）
├── skills/
│   ├── project-init/            # 项目自动初始化（创建 .concord/project.md + 文档树）
│   │   └── SKILL.md
│   ├── triage/                  # 需求分级判定 S/M/L/XL
│   │   └── SKILL.md
│   ├── review-standard/         # 改写 review 规范（覆盖 / 追加 / 定点改 / 重置 / 模板生成）
│   │   └── SKILL.md
│   └── install-concord/         # ★ 已加载插件时 /install-concord 重装或升级
│       └── SKILL.md
├── commands/
│   ├── concord.md               # /concord 启动工作流
│   ├── concord-summary.md       # /concord-summary 增量总结
│   ├── concord-review.md        # /concord-review 代码审查
│   ├── concord-link.md          # /concord-link 默认 scan + 双层（项目级 MD + 个人级 JSON）+ state.md workspace_root
│   ├── concord-model.md         # /concord-model 模型映射物化（CC GUI 下必用）
│   ├── concord-rollback.md      # /concord-rollback 跨阶段回退（归档旧文档 + 改 state）
│   ├── concord-list.md          # /concord-list 列出/管理所有需求（多需求并存）
│   ├── concord-resolve.md       # /concord-resolve 自动解决 seq 冲突
│   └── concord-decision-test.md # /concord-decision-test 决策交互自测（唯一测试命令）
├── references/
│   ├── workflow-guide.md        # 工作流详细指南（14 步 + 各级路径 + 契约机制 + 冲突解决）
│   ├── review-standards.md      # 内置多语言 review 规范（通用维度 + C/C++/Java/Python/Node/Go）
│   ├── confirm-words.md         # 文字决策词表（确认/修改/中止/回退，灵活匹配）
│   ├── model-mapping.md         # 模型映射运行时参考（机制 + 兼容性边界 + 排查）
│   └── state-schema.md          # state.md 完整 schema 文档（中文 phase + 双标识 + 写入规则）
├── docs/
│   ├── model-mapping.md         # ★ 模型映射设计文档（根因 + 方案 + 兼容性，供确认/回溯）
│   └── requirement-architecture.md  # ★ 需求级架构设计（多需求并存 + seq+guid + 冲突解决）
├── usr/                         # ★ 用户区：集中存放 team 规范等用户数据（升级时不覆盖）
│   └── review-standards/        # 规范仓库，用于存放强制层 _team.md（由你创建）
│       └── README.md            # 本目录说明
├── .gitignore                   # 忽略系统垃圾与本地临时文件
└── README.md                    # 本说明书
```

> 注：Superpowers 是**可选依赖**，由 `scripts/install.sh` 在装 Concord 时按需处理：**已装则跳过**；未装且网络可用则 `git clone` 最新源码并复制其 `skills/` 到 `~/.claude/skills/`；若网络失败则**停下询问用户**（由你手动下载源码包或自行安装），**不内嵌、不固定版本、不静默降级**。Concord 自身的 skill 与 Superpowers 的 skill 命名不冲突，可共存于 `~/.claude/skills/`。

---

## 10. 代码审查规范（内置 + 自定义）

Concord 的代码审查（`/concord-review` 或自动触发）默认依据一份**语言中立、与代码格式无关**的规范，聚焦正确性、健壮性、安全与可维护性等实质问题。

### 10.1 内置规范
`references/review-standards.md` 包含：
- **通用维度**：正确性、错误处理、资源管理、并发与线程安全、安全（注入 / 密钥 / 输入校验）、接口契约、依赖与供应链、测试覆盖、性能瓶颈。
- **语言专属关注点**（不涉及缩进 / 括号等格式）：C/C++（内存与所有权、未定义行为、整数溢出）、Java（空指针、异常粒度、资源与并发集合）、Python（None / 异常 / 可变默认参数 / 反序列化安全）、Node.js/JS（Promise / 未处理 rejection / 事件循环阻塞 / 依赖审计）、Go（error 显式处理、goroutine 泄漏、channel、context）。

### 10.2 用你自己的规范（两层模型）

Concord 的审查规范是**两层**：

- **强制层 · team 规范**：`~/.claude/usr/review-standards/_team.md`（若存在）。**最高等级、始终强制应用、不可被任何其他层关闭或覆盖。** 用户自定义 / 项目 / 默认 都是它的并列补充。
- **补充层（仅一层生效）**：
  - 若当前项目有 `.concord/review-standards.md` → 用它（**只对本项目生效，且屏蔽 usr/ 其他规范、全局、默认**）。
  - 否则用 `~/.claude/references/review-standards.md`（用户自定义或默认内置）。

即：**team（永远在顶）→ 项目文件（有则用，且屏蔽其他补充）→ 全局/默认**。

#### 规范格式（简单）
三层规范用同一种简单格式，规则可标「适用语言」或「文件后缀」：
```markdown
# Review 规范：<名称>
## 通用
- 对所有文件生效的规则
## 适用语言：C/C++
- 仅对该语言文件生效
## 适用后缀：.py
- 仅对该扩展名文件生效
```
`- ` 一条一行，**不涉及代码格式**（缩进/括号/命名大小写）。

#### 自动生成项目模板（最省事）
"为当前项目生成 review 规范模板" → `review-standard` skill 会：
1. 探测项目语言（扫描 `*.cpp/*.java/*.py/*.go/*.js/*.ts` 等扩展名 + 读 `CMakeLists.txt`/`go.mod`/`package.json`/`pyproject.toml`/`pom.xml` 等构建文件）。
2. 自动建好 `<项目根>/.concord/review-standards.md`，内含 `## 通用` + 每种探测语言的 `## 适用语言：X` 空小节 + 示例后缀小节。
3. 你只需在对应位置填规则。该文件仅对本项目生效。

#### 配置 team 规范（强制、不可覆盖）
"配置 team 规范：<md路径>" → skill 把规范写入 `~/.claude/usr/review-standards/_team.md`。之后所有项目审查都会应用它，且不可被项目/全局/默认覆盖。

#### 覆盖 / 追加 全局规范（默认补充层）
全局 `~/.claude/references/review-standards.md` 可被直接改写：
- **覆盖**："用这个文件**覆盖**内置规范：<路径>" → 整份替换。
- **追加**："给内置规范**加** Rust 语言" / "**追加**我的规则" → 补差异。
- 首次改写前自动备份 `pristine.md`，"重置 review 规范" 可恢复。

#### 通用操作
- 列出 / 查看："列出所有 review 规范" → 显示 team / 项目 / 全局 各层状态与内容。
- 临时指定（不持久化）："用 Go 规范审查这次" / "这次按 <某文件> 审" → 仅本次生效。

> 项目规范是项目里的真实文件 `.concord/review-standards.md`（随项目版本库走）；team 规范集中在插件 `usr/` 目录。两者都不散落到别处。升级 Concord 时务必排除 `usr/`。

---

## 11. 升级与维护

- **升级 Concord**：重新运行 `bash scripts/install.sh`（或 `/install-concord`）即可。脚本只覆盖同名文件、不删除你 `~/.claude/` 下的其他内容；`usr/` 仅复制同名模板，**不会覆盖**你维护的团队/项目规范。
- **升级 Superpowers**：重跑安装脚本即会重新 clone 最新版（已装时脚本会跳过，如需强制更新先删 `~/.claude/skills/writing-plans` 再跑）。
- **升级 Superpowers**：重跑安装脚本即会重新 clone 最新版（已装时脚本会跳过，如需强制更新先删 `~/.claude/skills/writing-plans` 再跑）。
- **改流程规则**：想调整分级标准改 `skills/triage/SKILL.md`；想改规划模板改 `agents/planner-reviewer.md`；全局生效，所有项目共用。
- **备份用户规范**：`usr/review-standards/` 下的规范是你的资产，建议随项目或单独备份，重装系统 / 换机器时迁移。

---

## 12. 项目文档索引

> 全部设计文档、模板、规范都在 `references/` 和 `docs/` 下。

### 设计文档（`docs/`）

| 文档 | 用途 |
|---|---|
| `docs/lifecycle-architecture.md` | **v0.4.0+ 完整架构设计**（多需求并存、元数据文档、提交检查点、linked 自动扫描） |
| `docs/requirement-architecture.md` | 早期 v0.4.0 架构设计（已被 lifecycle-architecture 取代，仅作历史参考） |
| `docs/model-mapping.md` | CC GUI 下模型物化方案 |

### 参考文档（`references/`）

| 文档 | 用途 |
|---|---|
| `references/workflow-guide.md` | 工作流详细指南（状态机、对话模式、目录结构、冲突解决） |
| `references/state-schema.md` | `state.md` schema 完整文档（v0.4.0+ 只做路由） |
| `references/confirm-words.md` | 文字决策词表（确认/修改/中止/写文档触发词） |
| `references/review-standards.md` | 内置多语言 review 规范 |
| `references/model-mapping.md` | 模型映射运行时参考 |
| `references/communication-principles.md` | **v0.4.0+ 沟通原则**（不盲从、给理由、主动提醒风险） |
| `references/requirement-doc-template.md` | **v0.4.0+ 需求元数据文档模板** |

### 项目级文档（每个项目生成）

```
docs/concord/
├── _requirements.md                ← master 需求索引
├── linked-projects.md              ← 项目级外部项目引用
└── <seq>-<name>/                   ← 每个需求独立目录
    ├── <name>.md                   ← 【元数据】单一可信源
    ├── 00需求/
    ├── 01规划/
    ├── 02实施/
    ├── 03审查/
    └── 04总结/
```

---

## 许可证

MIT
