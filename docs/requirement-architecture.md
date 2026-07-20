# 需求级架构（seq + guid）设计

> 状态：设计稿（2026-07-20）—— 待用户审阅后实施

## 背景与目标

### 当前架构痛点
`docs/concord/00需求/` ~ `04总结/` 5 个目录是**全局共享**的：
1. **新需求来时旧需求文档会被覆盖**（planner 写 `产出/更新 docs/concord/00需求/00_需求确认.md`）
2. **回退只能按"目录级"**——不能"只回退某个需求"
3. **跨需求看进度困难**——要逐个翻 5 个目录
4. **无法分享/移植单个需求**——要把整个 docs/concord/ 拷走

### 设计目标
- **每个需求独立目录**：历史天然隔离、回退粒度到需求级、可移植单个需求
- **需求有稳定标识**（guid）：用于日志/commit/跨工具关联
- **多需求可并存**：state.md 维护活跃需求列表，互不干扰
- **master index 自动维护**：一眼看全所有需求进度
- **目录名极简**：稳定不随时间变，时间信息独立标注

## 核心概念

### 双标识：seq + guid（**核心**）

**seq**（序号，4 位全局）：
- 4 位全局递增（0000、0001、…），从 `0000` 起
- 用途：**文件夹名、index.md 排序、人类阅读**
- 特点：**可能重复**（多项目/多分支并行时）

**guid**（真实标识，标准 UUID v4）:
- 由系统提供的 Node `crypto.randomUUID()` 或 Windows PowerShell `[guid]::NewGuid()` 生成
- 用途：**state.md 索引、agent 委派、日志、commit 关联**
- 特点：标准 36 字符、128 位随机标识，作为需求真实身份，永不修改

**name**（短名，4-8 字）：
- 用户可改
- 用途：文件夹名后缀、index.md 展示

**两者的关系**：
| 标识 | 进文件夹名？ | 进 state.md？ | 进 commit message？ |
|---|---|---|---|
| seq | ✅（序号段） | ✅ | ⚠️ 可选 |
| guid | ❌（避免名字过长） | ✅ | ✅（推荐） |
| name | ✅（后缀段） | ✅ | ⚠️ 可选 |

**核心规则**：
- **真实身份 = guid**（永远不变、永远唯一）
- **展示形式 = seq-name**（可改、可能重复）
- seq/name 改了不影响 guid；guid 改了 seq/name 不变
- agent 委派、日志、commit 关联——**全部基于 guid**

### 需求（Requirement）= 一段从需求到代码的完整工作流
- 唯一 guid 标识
- 独立目录（5 个子目录归到需求名下）
- 独立状态机（每个需求可处于不同 phase）
- 独立日志

### 活跃需求（Active Requirement）
- 还在工作流中的需求（未 完成 也未归档）
- state.md 维护一个列表
- 一次只能 focus 一个（用于 /concord 上下文）

### Focus 需求
- 当前 /concord 会话聚焦的需求
- 状态机路由/agent 委派都基于 focus 需求

### 归档需求（Archived Requirement）
- 已完成（phase=已完成）且明确归档
- 目录仍在 `docs/concord/<seq>-<name>/` 下
- index.md 状态列标"📦 已归档"

## 目录结构

```
docs/concord/
├── _index.md                                    # master 索引（自动维护）
├── 0000-水印功能/                              # 需求文件夹：seq-name
│   ├── 00需求/
│   │   └── 00_需求确认.md                      # 顶部 frontmatter 写 guid
│   ├── 01规划/
│   │   ├── 00_方案评审.md
│   │   ├── 01_意图锁与硬约束.md
│   │   ├── 02_提案.md
│   │   ├── 03_设计.md
│   │   └── 04_任务.md
│   ├── 02实施/
│   │   ├── 00_实施批次记录.md
│   │   └── 01_单元测试报告.md
│   ├── 03审查/
│   │   └── 00_2026-07-21_review.md
│   └── 04总结/
│       └── 00_2026-07-22_总结.md
├── 0001-版本号参数/                            # 第二个需求（seq 递增）
│   └── ... 同上结构
└── 0002-初版架构/                              # 已归档需求
    └── ...
```

> **下划线 `_index.md` 前缀**：按字典序排最前，自然成为入口页
> **文件夹名只有 seq-name**：guid 不进文件夹名（避免过长），真实身份靠 state.md guid 字段

## 状态机（phase 字段，中文）

| 中文 phase | 英文等价 | 含义 | 等待用户 |
|---|---|---|---|
| `初始化` | INIT | 无状态/未初始化 | （编排层自动初始化） |
| `需求确认` | REQUIREMENT | 需求起草与讨论中 | 阅读需求文档、讨论开放问题、确认说 ok |
| `方案评审` | PLAN_REVIEW | 审核与产出实施文档中（仅 M/L/XL） | （planner 运行中） |
| `方案已定` | PLAN_APPROVED | 实施文档已就绪 | 阅读实施文档，确认说 开始实施 |
| `实施中` | IMPLEMENTING | implementer 运行中 | （自动转 已实施） |
| `已实施` | IMPLEMENTED | 实施完成 | 阅读测试报告 + 手动测试，确认说 review |
| `审查中` | REVIEWING | code-reviewer 运行中 | （自动转 已完成） |
| `已完成` | DONE | 审查完成 | 可 /concord-summary 或 归档 |
| `已归档` | ARCHIVED | 已完成 + 显式归档 | （终态） |

**转移顺序**（严格有序）：
```
初始化 → 需求确认 → 方案评审 → 方案已定 → 实施中 → 已实施 → 审查中 → 已完成 → (可选) 已归档
```

> 实际代码里既用中文也支持英文别名（双写，迁移期兼容），主展示用中文。

## 需求名提取

主会话在 triage 完成后、写 state.md 前：

1. **取源**：用户在**本需求首次输入**中的真实需求描述（剔除 cc switch 启动消息、命令调用消息等噪声）
2. **提取方式**：用 LLM 总结成 4-8 字关键字（如"为图片加个水印功能" → "水印功能"）
3. **fallback**：
   - 失败则用需求文档标题（`# 需求确认：xxx` 中的 xxx）
   - 都不行用"未命名需求"占位
4. **用户确认**：提取后**主会话呈现候选名 + 选项**：
   - "接受：<候选名>"
   - "自定义：<用户输入>"
   - 让你快速确认或修改

## GUID 生成

Concord 不内嵌 Python 脚本，也不让 AI 自造 GUID。主会话只在显式创建新需求时生成一次标准 UUID v4。

### 命令优先级
1. CC GUI / Node 环境：`node -e "console.log(require('crypto').randomUUID())"`
2. Windows fallback：`powershell -NoProfile -Command "[guid]::NewGuid().ToString()"`
3. 两者均不可用：停止初始化并报告环境问题，**不使用时间戳伪装 UUID**。

### 输出校验
必须符合 UUID v4 格式：
```text
^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$
```

### 生成时机与幂等性
- 入口只有两个：`/concord` 明确选择“新建需求”，或 `/concord-list new`。
- 已有 `focus_requirement` 且能命中 `requirements[]` 时，任何 triage 都只做分级，**禁止再次生成 GUID**。
- UUID 生成后立即写入 `state.md`、`_index.md` 和需求目录；重试前先读 state，已存在就复用。

### 时间字段
`started_at` / `last_updated` 使用主会话已获得的当前时间。不得为了补写这些元数据单独执行 Node、PowerShell 或 `date` 命令。

## state.md 新 schema

```markdown
# Concord 状态

# === 当前焦点（/concord 上下文） ===
focus_requirement: 550e8400-e29b-41d4-a716-446655440000                       # 纯 guid（真实身份，≠ 文件夹名）
focus_phase: 方案评审                              # 中文 phase

# === 活跃需求（多需求并存，按最后更新时间倒序） ===
# guid 是真实身份，seq 是展示序号，name 是短名
# 文件夹名 = <seq>-<name>，不含 guid
requirements:
  - guid: 550e8400-e29b-41d4-a716-446655440000                                # 标准 UUID v4（绝对唯一）
    seq: 0000                                     # 4 位全局序号（仅展示用）
    name: 水印功能                                # 短名（可改）
    tier: M
    phase: 方案评审
    started_at: 2026-07-20 14:30
    last_updated: 2026-07-22 10:15
  - guid: 7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a
    seq: 0001
    name: 版本号参数
    tier: S
    phase: 需求确认
    started_at: 2026-07-22 09:00
    last_updated: 2026-07-22 09:00

# === 当前 focus 的日志 ===
log:
  - 2026-07-20 14:30 需求确认
  - 2026-07-22 10:15 进入审核

# === 快捷 ===
pending: <根据 focus_phase 给出>
```

### 字段说明

| 字段 | 含义 | 写入者 |
|---|---|---|
| `focus_requirement` | 当前 focus 的 **guid**（≠ seq、≠ 文件夹名） | /concord 路由 |
| `focus_phase` | 当前 focus 的 phase（**中文**） | /concord 路由 |
| `requirements[]` | 所有活跃需求 | triage/state 更新 |
| `requirements[].guid` | **稳定真实身份**（标准 36 字符 UUID v4，工具生成） | triage 时生成，**永不重用、永不修改** |
| `requirements[].seq` | 4 位展示序号（**可改、可重用**） | triage 时生成 |
| `requirements[].name` | 短关键字名（4-8 字，可改） | triage 后提取 |
| `requirements[].tier` | 规模等级（S/M/L/XL） | triage |
| `requirements[].phase` | 该需求独立的中文 phase | 状态推进时 |
| `requirements[].started_at` | 创建时间（ISO 格式） | triage |
| `requirements[].last_updated` | 最后状态推进时间 | 每次状态推进 |
| `log` | 当前 focus 的动作日志（追加） | 状态推进 |
| `pending` | 当前 focus 的待办提示 | 按 focus_phase 派生 |

### 兼容迁移

老 state.md 格式（`phase: REQUIREMENT` 单字段）：
- 检测到旧格式时，**主会话自动迁移**：
  - 旧 `phase` → 转为 `focus_phase`（中文化：`REQUIREMENT` → `需求确认`）
  - 旧 `tier` → 派生一个 guid + seq=0000 + name="未命名" 需求
  - 旧 `log` → 转为新 `log`
  - 旧 `pending` → 派生新 `pending`
- 迁移仅在主会话首次读到老格式时执行一次
- 老项目（PdfEngine 等）按用户决定**不迁移**——维持扁平

## master index.md 自动维护

位置：`docs/concord/_index.md`

### 格式

```markdown
# 需求索引

> 由 /concord 工作流自动维护；不要手改（手改会被下次状态推进覆盖）

| guid | seq | 需求名 | tier | 当前阶段 | 开始 | 最后更新 | 状态 |
|---|---|---|---|---|---|---|---|
| 550e8400-e29b-41d4-a716-446655440000 | 0000 | 水印功能 | M | 方案评审 | 2026-07-20 14:30 | 2026-07-22 10:15 | 🔄 进行中 |
| 7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a | 0001 | 版本号参数 | S | 需求确认 | 2026-07-22 09:00 | 2026-07-22 09:00 | 📝 讨论中 |
| 9f1c2b3a-4d5e-4f60-8a7b-1c2d3e4f5a6b | 0002 | 初版架构 | L | 已完成 | 2026-07-15 09:00 | 2026-07-18 18:00 | ✅ 已完成 |
| c2a1b0f9-8e7d-4c6b-a5f4-3210fedcba98 | 0003 | 旧版实现 | XL | 已归档 | 2026-07-10 | 2026-07-14 | 📦 已归档 |
```

> **第一列是 guid**（稳定真实身份），不是 seq。排序按 seq 升序展示。

### 自动维护时机

| 时机 | 动作 |
|---|---|
| project-init | 建表头（无数据行） |
| triage 完成 | 追加新行 |
| /concord 状态推进 | 更新"当前阶段"和"最后更新" |
| 阶段变 已完成 | 状态列改"✅ 已完成" |
| /concord-rollback 归档 | 状态列改"📦 已归档"，移到表末尾 |
| 重新激活归档需求 | 状态列改"🔄 进行中"，移到表头 |

### 写入方式

主会话用 Edit 工具改 `_index.md`，定位行用 `| <guid> |` 前缀匹配；新增行追加在表头后、已完成行前。

## 需求确认文档 frontmatter

`00需求/00_需求确认.md` 顶部加 frontmatter：

```markdown
---
guid: 550e8400-e29b-41d4-a716-446655440000                  # 真实身份（标准 36 字符 UUID v4，工具生成）
seq: 0000                       # 展示序号（4 位）
name: 水印功能                  # 短名
tier: M                         # 规模等级（基础属性）
phase: 方案评审                  # 当前阶段（基础属性）
created: 2026-07-20 14:30       # 创建时间
---

# 需求确认：<一句话需求>
...
```

> **frontmatter 5 字段基础属性**（guid/seq/name/tier/phase/created），所有阶段文档顶部都建议带（实施/审查/总结阶段在文档顶部也带这套，让任何文档都能溯源到需求身份）。

## agent 路径改写规则

所有 agent body 顶部加**路径规则节**：

```markdown
## 路径规则
本 agent 操作的需求 = state.focus_requirement（guid）。
- 文件夹名 = `<seq>-<name>`，**从 state.requirements[].seq + .name 拼出**（不是从 guid）
- 所有 `docs/concord/XX/YY.md` 实际路径 = `docs/concord/<seq>-<name>/XX/YY.md`
- agent 委派、日志、commit 关联——**全部用 guid**（≠ 文件夹名）
```

### 路径映射表

| 老路径 | 新路径 |
|---|---|
| `docs/concord/00需求/00_需求确认.md` | `docs/concord/<seq>-<name>/00需求/00_需求确认.md` |
| `docs/concord/01规划/00_方案评审.md` | `docs/concord/<seq>-<name>/01规划/00_方案评审.md` |
| `docs/concord/01规划/01_意图锁与硬约束.md` | `docs/concord/<seq>-<name>/01规划/01_意图锁与硬约束.md` |
| `docs/concord/01规划/02_提案.md` | `docs/concord/<seq>-<name>/01规划/02_提案.md` |
| `docs/concord/01规划/03_设计.md` | `docs/concord/<seq>-<name>/01规划/03_设计.md` |
| `docs/concord/01规划/04_任务.md` | `docs/concord/<seq>-<name>/01规划/04_任务.md` |
| `docs/concord/02实施/00_实施批次记录.md` | `docs/concord/<seq>-<name>/02实施/00_实施批次记录.md` |
| `docs/concord/02实施/01_单元测试报告.md` | `docs/concord/<seq>-<name>/02实施/01_单元测试报告.md` |
| `docs/concord/03审查/00_YYYY-MM-DD_review.md` | `docs/concord/<seq>-<name>/03审查/00_YYYY-MM-DD_review.md` |
| `docs/concord/04总结/00_YYYY-MM-DD_总结.md` | `docs/concord/<seq>-<name>/04总结/00_YYYY-MM-DD_总结.md` |

> agent body 中所有路径写**带 `<seq>-<name>` 前缀的形式**

## 命令改造

### /concord（主路由）

新语法：
- `/concord` — 走默认 focus（state.focus_requirement = guid）；无 focus 时报错让你选
- `/concord <guid>` — 切换 focus 到指定需求
- `/concord` 检测到多个 active 时，**第一动作**用 AskUserQuestion 让你选

新增第 1.5 步（在读状态后、路由前）：
```
1.5 焦点判定
- 读 state.focus_requirement（guid）
- 若空 → 扫 state.requirements[].guid，让你选一个作为 focus
- 若已设 → 走默认 focus
```

### /concord-list（新命令）

列出所有活跃需求（state.requirements[] + 已归档），交互式让你选：
- 切换 focus（按 guid）
- 新建需求（走 /concord 的 triage 流程）
- 归档某需求
- 查看某个需求的详情

### /concord-resolve（新命令，**自动解决冲突**）

**解决需求文件夹/seq 冲突**（多分支合并后）：

```
/concord-resolve              自动扫描冲突
/conconcord-resolve <guid>    解决指定 guid 的冲突
```

#### 触发场景
- git merge 后多个 `NNNN-XXX` 同名文件夹冲突
- 跨项目复制需求后 seq 重号

#### 解决逻辑
1. 扫 `docs/concord/` 下所有 `NNNN-*` 目录
2. 检测重名/重号（多个目录前 4 段相同）
3. 对每组冲突：
   - 读各目录下的 `00需求/00_需求确认.md` frontmatter 提取 guid
   - 读 state.md 对比 guid 列表
4. **判定真实身份**：guid 不同的视为"不同需求"（即使 seq 重号）
5. **自动操作**：
   - 保留第一个 entry（按 git 合并顺序）
   - 其他 entry 的文件夹**自动 rename**：`<seq>-<name>` → `<new_seq>-<name>`，new_seq = 现有最大 +1
   - **不动 guid 字段**（guid 是真实身份）
   - **不动 state.md 列表**（每个 entry 保持原 guid）
6. **报告**：
   - 哪些文件夹被重命名
   - 哪些 entry 的 seq 字段被同步更新（state.md / index.md）
   - 哪些文档 frontmatter 的 seq 字段被同步更新

#### 关键规则
- **guid 是真实身份**——不动
- **seq 是展示**——冲突时自动重新分配
- **name 是用户友好**——冲突时优先保留较长者
- **不动 git 冲突标记**（`<`/`>`/`=======`）——那是用户的事

#### 输出示例
```
检测到 1 组冲突：
  ⚠️ 0000-水印功能/  在 2 个 entry 中：
     - guid=550e8400-e29b-41d4-a716-446655440000, name=水印功能
     - guid=7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a, name=水印功能
  判定：guid 不同 → 视为不同需求

自动操作：
  ✓ 保留 0000-水印功能/ → guid=550e8400-e29b-41d4-a716-446655440000
  ✓ 重命名 0000-水印功能/ → 0003-水印功能/ → guid=7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a
  ✓ state.md: 7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a 的 seq 字段 0000 → 0003
  ✓ _index.md: 对应行 seq 字段同步
  ✓ 7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a 的需求确认文档 frontmatter seq 字段同步

完成。冲突已解决。
```

### /concord-rollback（路径同步）

回退时归档的目标路径按 `<seq>-<name>/` 嵌套：
- 老：`docs/concord/01规划/04_任务.md` → `.concord/archive/01规划/2026-07-20_1430/04_任务.md`
- 新：`docs/concord/<seq>-<name>/01规划/04_任务.md` → `.concord/archive/<seq>-<name>/01规划/2026-07-20_1430/04_任务.md`

### /concord-summary

读 `<seq>-<name>/04总结/` 目录下所有文件做增量。

## project-init 改造

初始化时（仅当 `docs/concord/` 不存在时）：

1. 建 `docs/concord/` 目录
2. 建 `docs/concord/_index.md`（表头，无数据行）
3. **不预先建 5 个子目录**（按需在 triage 时建 `<seq>-<name>/00需求/` 等）

## 改动文件清单（待实施）

| # | 文件 | 改动 | 工作量 |
|---|---|---|---|
| 1 | `agents/planner-reviewer.md` | 路径改写 + 路径规则节 + 从 state 读 focus | 中 |
| 2 | `agents/implementer.md` | 路径改写 + 路径规则节 | 中 |
| 3 | `agents/code-reviewer.md` | 路径改写 + 路径规则节 | 小 |
| 4 | `agents/summarizer.md` | 路径改写 + 路径规则节 | 小 |
| 5 | `commands/concord.md` | 路由 + 第 1.5 步焦点判定 + 多 active 提示 + triage 后提需求名 | 大 |
| 6 | `commands/concord-rollback.md` | 归档路径按 seq-name 嵌套 | 中 |
| 7 | `commands/concord-list.md` | **新**：列出/切换/新建/归档 | 大 |
| 8 | `commands/concord-resolve.md` | **新**：自动解决 seq 冲突 | 大 |
| 9 | `commands/concord-summary.md` | 路径加 seq-name 前缀 | 小 |
| 10 | `skills/triage/SKILL.md` | **改**：显式新需求门控、Node/PowerShell UUID v4 生成、幂等写入 state | 中 |
| 11 | `skills/project-init/SKILL.md` | 建新结构（`docs/concord/_index.md` 表头） | 中 |
| 12 | `references/workflow-guide.md` | 文档归类表更新 + state schema 引用 + 中文 phase | 中 |
| 13 | `references/state-schema.md` | **新**：state.md 完整 schema 文档 | 中 |
| 14 | `references/confirm-words.md` | 更新 phase 词表（中文） | 小 |
| 15 | `README.md` | 命令表 + 目录树更新 | 小 |
| 16 | `docs/requirement-architecture.md` | **本文档**，已存在 | — |

**共 15 个文件改动 + 4 个新文件**（含本设计文档）

## 实施步骤（建议分阶段）

### 阶段 1：基础设施（不动 agent）
- 改 project-init（建新结构）
- 改 triage（显式 new_requirement 门控、Node/PowerShell UUID v4、幂等写入 state）
- 改 concord.md（路由支持 `<guid>`、focus 判定、显式新建需求）
- 写 concord-list.md
- 写 state-schema.md
- 写 confirm-words.md 更新

### 阶段 2：agent 路径改写
- 改 4 个 agent（加路径规则节、改具体路径）
- 改 concord-rollback.md 归档路径
- 改 concord-summary.md 路径

### 阶段 3：冲突解决工具
- 写 concord-resolve.md（**自动检测 + rename + 同步**）
- 写 workflow-guide.md "冲突解决"小节

### 阶段 4：文档同步
- 改 README.md
- 更新所有 phase 引用为中文

### 阶段 5：测试与试运行
- 重新初始化一个新项目跑完整流程
- 验证多需求并存、guid 生成、index.md 自动维护
- 模拟 seq 冲突跑 /concord-resolve

> 每个阶段完成后**单独提交一次**，便于回退和审阅

## 兼容性

### 老项目（按用户决定"不管"）
- 维持扁平（`docs/concord/00需求/` 等）
- 主会话识别到时给提示"建议用 /concord-rollback 归档后重建"
- 不会破坏老项目的现有文档

### 老 state.md 格式
- 自动迁移（如上"兼容迁移"节所述）
- 仅在主会话首次读到时执行一次

### 跨需求操作
- /concord-rollback 回退：可指定 guid，回退只影响该 guid 的目录
- /concord-summary 总结：默认对 focus 总结，可指定 `<guid>` 总结其他需求

## 关键决策点（用户已确认）

| 决策 | 用户回答 | 落地 |
|---|---|---|
| 是否重构 | 重构 | 实施 |
| 并发策略 | 单需求不并发（一人一需求线），多需求可并存，index 合并 | state.md 多 active 列表 + focus 标识当前 |
| 老项目迁移 | 不管（测试用） | 不写迁移脚本，新结构仅新初始化项目 |
| 需求名提取 | 用户首次对话内容自动提取 | 主会话 LLM 提取 + 用户确认/修改 |
| GUID vs 序号 | **分开**——seq 是序号、guid 是系统命令生成的绝对唯一 UUID v4 | seq 4 位（可重复、仅展示），guid 为 36 字符 UUID v4（绝对唯一、真实身份） |
| phase 字段语言 | **中文** | 状态机全部用中文，英文作兼容别名 |
| 冲突解决 | **自动工具**（不依赖用户手动） | `/concord-resolve` 命令：基于 guid 判定，自动 rename seq，**不动 guid** |
| 序号起始 | 从 0000 开始 | 首个需求 seq=0000 |

## 已知 trade-off

1. **路径变深**：从 `docs/concord/01规划/04_任务.md` 变为 `docs/concord/<seq>-<name>/01规划/04_任务.md`——所有路径写多一截，但 agent 内可用 `<seq>-<name>` 占位符减轻
2. **时间不直观**：文件夹名不含日期，想知道需求哪天提的得查 state.md / index.md / 文档 frontmatter——但换来文件夹名稳定（不随日期变化）
3. **多 active 列表会随时间膨胀**：长期项目可能有几十个活跃需求，index.md 会很长——但 50 行表头可读性还在
4. **seq 无重置**：跨年跨项目，seq 继续递增（即使归档也不会回收 seq）——但这是**展示**，**不是真实身份**（真实身份靠 guid）
5. **name 可能相似但不重复**：seq 全局唯一（同项目内）保证唯一性；同名需求会被分配不同 seq（`0000-水印`、`0001-水印`）——后者代表用户复用名字而非冲突
6. **并发 seq 冲突自动解决**：多人/多分支合并时 seq 可能重号，但 guid 不同 → `/concord-resolve` 自动 rename seq 文件夹，**guid 永远不动**——这是 seq+guid 双标识的核心价值
7. **guid 与 name 解耦的双刃剑**：改名只动文件夹很轻便，但改名历史需自己记（state.md / index.md 不会自动更新需求名——除非主动同步改）
8. **phase 中文化的代价**：国际化场景需要维护中英映射（迁移期双写）；纯中文后英文 locale 的 agent 读不懂——当前用户是中文环境，不影响
