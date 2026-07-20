# Concord 生命周期架构（v0.4.0+）

> **状态**：设计蓝图（2026-07-20）—— 待用户审阅后分阶段实施
> **覆盖范围**：多需求并存、状态机、对话优先、沟通原则、提交检查点、自动 workspace 检测

---

## 1. 背景与目标

### 1.1 当前架构痛点

| 痛点 | 表现 |
|---|---|
| 多需求历史隔离 | `docs/concord/00需求/` 等 5 个目录是全局共享的，新需求覆盖旧需求 |
| 回退粒度粗 | 只能按"目录级"回退，不能按"需求级" |
| 状态信息分散 | state.md 既管路由又存详细历史，难以维护 |
| 缺乏沟通缓冲 | agent 被委派就写文档，没有"先沟通后落档"环节 |
| 路径个人化 | linked-projects.md 写绝对路径，团队共享困难 |
| 缺乏提交钩子 | 不知道某个 commit 属于哪个需求 |

### 1.2 设计目标

1. **多需求并存**：每个需求独立目录、独立历史、独立 git 关联
2. **状态分层**：state.md 做路由，元数据文档做详细记录
3. **对话优先**：每个阶段先充分沟通，用户明确"写"才落档
4. **沟通原则**：agent 是技术顾问，不是命令执行器
5. **零配置 linked**：自动检测 workspace_root，团队成员零配置使用
6. **完整生命周期**：从需求提出到归档，全程可追溯

### 1.3 核心设计原则

- **单一可信源**（Single Source of Truth）：每个信息只有一个权威位置
- **不盲从**（Question Everything）：agent 必须思考合理性，不假装同意
- **零配置优先**：能自动检测就不让用户配置
- **git 友好**：state.md 极少变化，详细状态独立维护
- **跨平台**：路径用 POSIX 风格（`/`），内部自动转换

---

## 2. 多需求并存架构

### 2.1 GUID + seq 双标识

| 标识 | 格式 | 用途 | 进文件夹名？ |
|---|---|---|---|
| **guid** | 标准 UUID v4（36 字符） | 真实身份，绝对唯一，state.md 索引、agent 委派、commit 关联 | ❌ |
| **seq** | 4 位全局序号（`0000`-`9999`） | 展示、字典序排序、人类阅读 | ✅ |
| **name** | 4-8 字短关键字 | 文件夹名后缀、显示 | ✅ |

**示例**：

```yaml
- guid: 550e8400-e29b-41d4-a716-446655440000  # 真实身份
  seq: 0000                                     # 展示
  name: 水印功能                                 # 短名
```

**GUID 生成工具优先级**：

1. `node -e "console.log(crypto.randomUUID())"`（CC GUI 必可用）
2. `powershell -NoProfile -Command "[guid]::NewGuid().ToString()"`（Windows 兼容）
3. AI 兜底（`ai-<date +%s%N 后 13 位>`，仅极端环境）

**幂等门控**：

- 只有 `/concord` 明确"新建需求"或 `/concord-list new` 才生成 UUID
- 其他调用统一 `new_requirement=false`，复用现有 GUID
- 已有 entry 不重新生成 UUID，绝不重复执行 Node/PowerShell

### 2.2 需求文件夹结构

```
docs/concord/
├── _requirements.md                 ← master 索引
├── linked-projects.md               ← 项目级 linked（只写名字，MD，团队共享）
├── linked-projects.json             ← 个人级 linked（JSON dict，绝对路径，不进版本库）
├── 0000-水印功能/                   ← 第一个需求
│   ├── 水印功能.md                  ← 【新】元数据文档（单一可信源）
│   ├── 00需求/
│   │   └── 00_需求确认.md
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
│   │   └── 00_YYYY-MM-DD_review.md
│   └── 04总结/
│       └── 00_YYYY-MM-DD_总结.md
└── 0001-版本号参数/                 ← 第二个需求
    ├── 版本号参数.md
    ├── 00需求/
    └── ...
```

**命名规则**：

- 文件夹：`{seq}-{name}/`（带 seq 区分）
- 元数据文档：`{name}.md`（不带 seq，已在文件夹内）

### 2.3 中文 phase 状态机

| 中文 | 英文别名 | 含义 |
|---|---|---|
| 初始化 | INIT | 项目刚 project-init |
| 需求确认 | REQUIREMENT | 需求起草与讨论中 |
| 方案评审 | PLAN_REVIEW | 审核与产出实施文档中 |
| 方案已定 | PLAN_APPROVED | 实施文档已就绪 |
| 实施中 | IMPLEMENTING | implementer 运行中 |
| 已实施 | IMPLEMENTED | 实施完成 |
| 审查中 | REVIEWING | code-reviewer 运行中 |
| 已完成 | DONE | 审查通过 |
| 已归档 | ARCHIVED | 显式归档 |

**完整状态转移**：初始化 → 需求确认 → 方案评审 → 方案已定 → 实施中 → 已实施 → 审查中 → 已完成 → （可归档）已归档

---

## 3. 状态分层（state.md 精简）

### 3.1 最外层 state.md（位置不变）

**路径**：`.concord/state.md`（保持现状）

**精简后内容**：

```yaml
# Concord 路由状态
# 完整状态、历史、git 记录见每个需求的 <name>.md

focus_requirement: 550e8400-e29b-41d4-a716-446655440000  # 当前在做什么

requirements:
  - guid: 550e8400-...
    seq: 0000
    name: 水印功能
    phase: 方案评审
  - guid: 7d444840-...
    seq: 0001
    name: 版本号参数
    phase: 需求确认
```

**只保留**：
- `focus_requirement`：当前 focus 的 guid
- `requirements[]`：所有活跃需求的最小索引（guid/seq/name/phase）

### 3.2 需求元数据文档 `<name>.md`（完整信息）

**位置**：每个需求文件夹根

**完整字段**：

```markdown
---
guid: 550e8400-e29b-41d4-a716-446655440000
seq: 0000
name: 水印功能
tier: M
phase: 方案评审
created_at: 2026-07-20 14:30
last_updated: 2026-07-20 17:00
---

# 水印功能

> [TOC]

## 来源

**用户原始输入**：
> "为图片加个水印功能"

## 当前状态

- 阶段：方案评审
- 负责人：planner-reviewer
- 最后更新：2026-07-20 17:00

## 阶段流转历史

| 时间 | 阶段 | 动作 | 备注 |
|---|---|---|---|
| 2026-07-20 14:30 | 初始化 | 用户提需求 | tier=未判定 |
| 2026-07-20 14:35 | 需求确认 | planner 完成 | tier=M |
| 2026-07-20 15:00 | 方案评审 | 审核中 | |

## Git 提交记录

| 时间 | commit | 阶段 | 信息 |
|---|---|---|---|
| 2026-07-20 17:00 | def5678 | 实施 | feat: 完成水印功能 |

## 决策记录

- **2026-07-20 14:35 选 JNA 而非 JNI**：跨平台
- **2026-07-20 15:30 选 OpenCV 3.4**：与现有项目一致

## 关联文档

- 需求确认：[00需求/00_需求确认.md](./00需求/00_需求确认.md)
- 规划：[01规划/02_提案.md](./01规划/02_提案.md)
- 实施：[02实施/00_实施批次记录.md](./02实施/00_实施批次记录.md)
- 审查：[03审查/00_2026-07-21_review.md](./03审查/00_2026-07-21_review.md)
- 总结：[04总结/00_2026-07-22_总结.md](./04总结/00_2026-07-22_总结.md)

## 关联外部引用

- linked: shared-lib
- linked: project-b

## 遗留 / 待办

- 性能优化（待 v2）
- 已知 issue: ...
```

### 3.3 单一可信源原则

| 信息 | 权威位置 |
|---|---|
| 当前焦点 | state.md `focus_requirement` |
| 当前阶段 | 元数据文档 frontmatter `phase` |
| 阶段历史 | 元数据文档"阶段流转历史" |
| Git 提交 | 元数据文档"Git 提交记录" |
| 决策记录 | 元数据文档"决策记录" |
| 需求原始输入 | 元数据文档"来源" |

**state.md 不再存详细历史**（避免 git 冲突）。

---

## 4. 对话优先模式

### 4.1 流程（每阶段）

```
[阶段开始]
  ↓
主会话进入"对话模式"
  ↓
跟用户讨论（问开放问题、补充信息、确认理解）
  ↓
用户明确说"写到文档"/"写吧"/"沉淀"  → 委派 agent 写
  ↓
agent 写完，返回要点
  ↓
主会话询问"是否进入下一阶段？"
  ↓
[下一阶段，重复]
```

### 4.2 触发词

**写文档触发**：
- 写 / 沉淀 / 写吧 / 写到文档 / 落档

**跳过对话触发**：
- 直接写 / 跳过讨论 / 直接落档

**Escape hatch**：
- S 级（默认走对话，不再跳过）
- 用户主动说"直接写"

### 4.3 agent 被委派时机

- 主会话**已进入对话模式**并和用户充分讨论
- 用户**明确触发**写文档词
- **不记录对话过程**（state.md 不存对话历史）
- agent 被委派时 = 用户已确认要写

---

## 5. 沟通原则

### 5.1 单一可信源文档

**文件**：`references/communication-principles.md`（所有 agent 共享引用）

**引用方式**：每个 agent 顶部加 1 行引用，详细原则集中在 references 文档（避免重复维护）

```markdown
## 沟通原则（必读）
你不是命令执行器，而是技术顾问。详见 `references/communication-principles.md`。
要点：
- 不盲从用户提议，思考合理性
- 拒绝/调整时给理由 + 替代方案
- 主动提醒风险，不压制用户决定
```

### 5.2 6 节核心原则

```markdown
# 沟通原则

> 所有 agent 必读。每个建议要有理由，每个决定要知情。

## 1. 你是技术顾问，不是命令执行器

用户提议 ≠ 必须照做。思考：
- 是否符合设计原则？
- 是否有副作用？
- 是否有更好方案？

## 2. 同意时明确说

不要假装同意。**"OK，我接受 X 因为 Y"** 比沉默更专业。

## 3. 不同意/调整时

- **明确说"我建议调整"**（不是委婉暗示）
- 给出理由（不是借口）
- 提供至少 1 个替代方案
- 不全盘否定，肯定合理部分

## 4. 讨论而非争论

不确定时主动问：
- "我看到 A 和 B 两种可能，你倾向哪种？"
- "X 方案会有副作用 Y，你能接受吗？"

## 5. 主动提醒风险

- 用户提议有副作用时，主动提醒
- 不压制用户决定，但必须知情同意

## 6. 给出建议要具体

不要说"这不好"，要说：
- ❌ "不推荐"
- ✅ "不推荐 X 因为 Y，建议 Z 因为 W"
```

---

## 6. 提交检查点机制

### 6.1 触发时机

| 时机 | 是否提示 |
|---|---|
| 需求文档确认完成 | 可提示，优先级较低 |
| 规划文档确认完成 | 可提示 |
| L/XL 实施批次完成 | **提示** |
| M/S 实施完成并通过审查 | **提示** |
| 审查阶段通过 | **重点提示** |
| 用户主动说"提交/保存当前进度" | **立即提示** |
| 普通沟通过程中 | 不提示 |

**规则**：
- 用户确认提交 → 才执行 commit
- 用户说"算了/暂不提交/自己提交" → 不 commit
- 用户直接进入下个问题 → 不 commit，只继续

### 6.2 提示内容

```text
📦 提交检查点

当前需求：0000-水印功能
GUID：550e8400-e29b-41d4-a716-446655440000
当前阶段：审查通过

本次修改文件：
  M src/...
  A docs/concord/0000-水印功能/03审查/...

未跟踪文件：
  ...

建议检查是否加入 .gitignore：
  - build/
  - 临时日志
  - 本地配置

拟定提交信息：
  feat: 完成水印功能并通过代码审查

请选择：
  1. 确认提交
  2. 我自己提交
  3. 暂不提交，继续下一阶段
```

### 6.3 元数据文档 Git 章节

**自动维护时机**：
- 每次 commit 后写入元数据文档
- 记录 commit hash、阶段、commit message（不含修改文件列表）

**两阶段记录**（因为 hash 不能在 commit 内提前写入）：

1. **commit 前**：记录 `committed_to` 字段 + 提交信息
2. **commit 后**：从 git log 读 hash，回填到元数据文档

### 6.4 commit message 模板

**推荐格式**：

```text
<type>: <subject>

Requirement-GUID: 550e8400-e29b-41d4-a716-446655440000
Requirement-Seq: 0000
Requirement-Name: 水印功能
Phase: 实施中

<body>
```

**作用**：通过 git log 反查某个需求的所有 commit。

---

## 7. linked-projects 自动扫描

### 7.1 双层配置（v0.4.0+）

**核心思路**：linked 文件只写项目名，路径自动检测；个人级配置走 JSON。

**配置文件位置**：
- **项目级**：`docs/concord/linked-projects.md`（只写名字 + 用途，进版本库，团队共享）
- **个人级**：`.concord/linked-projects.json`（JSON dict，key=项目名，绝对路径，不进版本库）
- **workspace_root**：`.concord/state.md` frontmatter（个人全局配置，首次 scan 写入）

**优先级**：个人级（JSON） > 项目级（MD） > 警告未找到

**项目级 MD 格式**：

```markdown
# 外部项目引用

> [TOC]
> 自动维护——由 /concord-link 写入
> 路径解析：workspace_root + 项目名（来自 .concord/state.md frontmatter）

## 项目清单（团队共享）

- name: project-b
  purpose: 兄弟项目，提供 foo 接口
- name: shared-lib
  purpose: 共享代码库

## 备注

- 项目名是相对于 workspace_root 的目录名
- workspace_root 优先读 state.md frontmatter，没有才自动检测
- 跨平台用 `/` 分隔，Concord 内部转换
```

**个人级 JSON 格式**（dict，key=项目名）：

```json
{
  "shared-lib": {
    "path": "C:/Users/im_xlq/projects/shared-lib",
    "type": "源码参考",
    "description": "共享代码库",
    "keywords": ["string", "log", "file"]
  },
  "my-temp": {
    "path": "C:/Users/me/sandbox/temp",
    "type": "源码参考",
    "description": "临时调试",
    "keywords": ["debug"]
  }
}
```

**为什么个人级用 JSON**：dict 形式（key=项目名）天然去重，机器读/写/合并都方便。

**为什么 workspace_root 在 state.md**：个人配置统一集中，避免 `.concord/` 下文件碎片化。

### 7.2 workspace_root 自动检测算法

```python
def detect_workspace_root(current_dir):
    """从当前项目往上找最近的 workspace 根"""
    current = current_dir
    while current.parent != current:  # 没到根目录
        parent = current.parent
        # 数 parent 下 git 项目数
        git_count = count_git_repos(parent)
        if git_count >= 2:
            return parent
        current = parent
    return None  # 没找到
```

**关键判断**：父目录下 ≥2 个 git 项目才算 workspace（避免单项目误判为 workspace）。

### 7.3 失败处理

| 场景 | 行为 |
|---|---|
| 找不到 workspace_root（< 2 个 git 项目） | **三个兜底**：移到多项目 workspace / `/concord-link <绝对路径>` / **手动编辑 state.md frontmatter 写 workspace_root** |
| 项目名在扫描范围找不到 | 警告"未找到，可能未 clone"，不报错 |
| 多个候选 workspace | 取最近的（最小深度） |

**手动配置 workspace_root**（适合固定 workspace 的用户）：

```markdown
---
workspace_root: C:/Users/im_xlq/projects
focus_requirement: ...
requirements: [...]
---
```

### 7.4 `/concord-link` 命令（v0.4.0+ 默认 scan）

```text
/concord-link

workspace_root: C:/Users/im_xlq/projects（首次从 state.md frontmatter 读取，未找到则自动检测）

扫描找到 7 个 git 项目：
  [✓] project-a        C:/Users/im_xlq/projects/project-a
  [ ] project-b        C:/Users/im_xlq/projects/project-b
  [✓] shared-lib       C:/Users/im_xlq/projects/shared-lib
  [ ] tools/codegen    C:/Users/im_xlq/projects/tools/codegen
  ...

选择要加入 linked-projects 的项目（多选）：
> shared-lib, project-b

✓ workspace_root: C:/Users/im_xlq/projects
✓ state.md frontmatter 已更新（首次写入 workspace_root）
✓ docs/concord/linked-projects.md 已更新（新增 2 个项目）
✓ .concord/linked-projects.json 已更新（新增 2 个项目 + 路径）
```

---

## 8. master 索引 `_requirements.md`

**位置**：`docs/concord/_requirements.md`（原 `_index.md` 改名）

**格式**：

```markdown
# 需求 master 索引

> [TOC]
> 自动维护——由 /concord 工作流在状态推进时更新

| GUID | seq | 需求名 | tier | 当前阶段 | 开始 | 最后更新 | 状态 |
|---|---|---|---|---|---|---|---|
| 550e8400-... | 0000 | 水印功能 | M | 方案评审 | 2026-07-20 14:30 | 2026-07-20 17:00 | 🔄 |
| 7d444840-... | 0001 | 版本号参数 | S | 需求确认 | 2026-07-22 09:00 | 2026-07-22 09:00 | 📝 |

## 状态图例

- 🔄 进行中
- 📝 讨论中
- ✅ 已完成
- 📦 已归档
- ⏸️ 已暂停
```

**改名理由**：`_index.md` 不明确（任何文件都可以叫 index），`_requirements.md` 一眼看出是"需求相关"。

---

## 9. README 文档索引 + TOC

**位置**：项目根 `README.md`

**TOC**：长文档（> 100 行）必须加 TOC，短文档不加。

**文档索引小节**：

```markdown
## 项目文档

| 文档 | 用途 |
|---|---|
| [docs/concord/_requirements.md](./docs/concord/_requirements.md) | 需求 master 索引 |
| [docs/concord/linked-projects.md](./docs/concord/linked-projects.md) | 外部项目引用 |
| [docs/concord/0000-水印功能/水印功能.md](./docs/concord/0000-水印功能/水印功能.md) | 需求元数据示例 |
| [docs/requirement-architecture.md](./docs/requirement-architecture.md) | 需求级架构设计 |
| [docs/lifecycle-architecture.md](./docs/lifecycle-architecture.md) | 生命周期架构（本文档） |
```

**不列所有需求**（避免和 `_requirements.md` 重复维护）。

---

## 10. 文件结构总览

```
项目根/
├── README.md                            ← 项目 README（带 TOC + 文档索引）
├── .concord/                            ← 【隐藏】运行时配置（不进版本库）
│   ├── state.md                         ← 路由状态（精简：focus + requirements + frontmatter workspace_root）
│   ├── archive/                         ← 归档目录
│   └── linked-projects.json             ← 【个人级】linked（JSON dict，绝对路径）
└── docs/
    └── concord/                         ← 项目文档（进版本库）
        ├── _requirements.md             ← master 需求索引
        ├── linked-projects.md           ← 【项目级】linked（只写名字）
        ├── 0000-水印功能/               ← 第一个需求
        │   ├── 水印功能.md              ← 元数据文档（单一可信源）
        │   ├── 00需求/
        │   ├── 01规划/
        │   ├── 02实施/
        │   ├── 03审查/
        │   └── 04总结/
        ├── 0001-版本号参数/
        │   ├── 版本号参数.md
        │   ├── 00需求/
        │   └── ...
        └── _archive/                    ← 已归档需求（重命名 + 加时间戳）
```

---

## 11. 实施分阶段

### 阶段 1：基础设施（4 个文件 + 1 重命名）

**新建**：
- `references/communication-principles.md`
- `references/requirement-doc-template.md`

**修改**：
- 4 agents 加"沟通原则"引用节

**重命名**：
- `docs/concord/_index.md` → `docs/concord/_requirements.md`

**commit message 候选**：
- A：`feat: 沟通原则 + 元数据模板 + _requirements 改名`
- B：`feat: v0.4.0 基础设施（沟通 + 元数据 + 索引改名）`

### 阶段 2：元数据文档集成（6 个文件）

**修改**：
- `commands/concord.md` —— 加 git 提交检查点提示
- `commands/concord-rollback.md` —— 同步更新 `<name>.md`
- `commands/concord-summary.md` —— 同步更新 `<name>.md`
- `commands/concord-list.md` —— 读 `<name>.md` 拿完整信息
- `skills/project-init/SKILL.md` —— 建 `<name>.md` 模板
- `skills/triage/SKILL.md` —— 写 `<name>.md` 初始内容

**commit message 候选**：
- A：`feat: 元数据文档集成（commands + skills 读写 <name>.md）`

### 阶段 3：linked-projects 自动扫描（1 个文件）

**修改**：
- `commands/concord-link.md` —— `/concord-link` 默认 scan（去掉单独 scan 子命令）

**新增逻辑**：
- workspace_root 自动检测算法 + 优先读 state.md frontmatter
- 失败时三个兜底（移 workspace / 绝对路径 / 手动编辑 state.md）
- 个人级 `.concord/linked-projects.json`（dict 形式）+ 项目级 `.concord/linked-projects.md` 双层

**commit message 候选**：
- A：`feat: linked-projects 自动扫描 + workspace 自动检测`

### 阶段 4：文档同步（3 个文件）

**修改**：
- `references/state-schema.md` —— 精简到路由 + 最小索引
- `references/workflow-guide.md` —— 加元数据文档结构说明
- `README.md` —— 加 TOC + 文档索引

**commit message 候选**：
- A：`docs: README 加 TOC + 文档索引 + workflow 更新`

### 阶段 5：合并 commit

**操作**：
- 把 4 个新设计 commit 列出
- 之前已改未提交的 13 个 UUID 修复文件 → 单独 1 个 commit

**commit message 候选**：
- A：`fix: UUID 幂等门控 + 完整 UUID v4 统一`

---

## 12. 已知 trade-off

### 12.1 state.md 位置不变

**选择**：`.concord/state.md`（保持现状）

**理由**：
- 隐藏目录，默认不可见，项目根不杂乱
- 状态 ≠ 文档，性质不同
- 跨工具兼容性（CC GUI 等默认扫项目根）

**trade-off**：
- 隐藏目录对纯命令行用户不友好（要 `ls -a` 看到）
- 项目根仍有隐藏目录（部分用户感觉"杂乱"）

### 12.2 不取消 `.concord/` 目录

**选择**：保持 `.concord/` 目录，名字不变

**理由**：
- 行业惯例（类似 `.git/`、`.vscode/`、`.idea/`）
- 隐藏目录机制已经解决"项目根杂乱"问题
- 跨工具兼容性

**trade-off**：
- 用户可能觉得项目根不干净（但实际默认不可见）

### 12.3 GUID 工具链依赖 Node

**选择**：UUID v4 生成首选 `node -e "crypto.randomUUID()"`

**理由**：
- CC GUI 基于 Node 写（100% 可用）
- 标准 UUID v4，绝对唯一

**trade-off**：
- 依赖 Node 运行时
- 不支持纯 Python 用户（但本项目用户是 CC GUI）

### 12.4 元数据文档 `<name>.md` 自动维护

**选择**：所有阶段推进、git commit 都自动更新元数据文档

**理由**：
- 单一可信源，状态可追溯
- 用户能回看"为什么有这个决定"

**trade-off**：
- 写入频繁，git diff 较多（但比 state.md 全量改好）
- agent 实现复杂度上升

### 12.5 对话优先模式可能拖慢节奏

**选择**：每阶段默认先沟通后写文档

**理由**：
- 沟通充分再文档化，避免来回改
- 用户掌控节奏

**trade-off**：
- 工作流变长（增加沟通步）
- 用户必须主动（增加了用户的负担）

### 12.6 linked-projects 零配置依赖项目布局

**选择**：自动检测 workspace_root（同级往上扫 ≥2 个 git 项目）

**理由**：
- 零配置，团队成员 clone 后直接可用
- 不需要手动维护配置文件

**trade-off**：
- 项目必须集中在同一父目录下
- 分散项目需要手动编辑 `.concord/state.md` frontmatter 写 `workspace_root`，或用 `/concord-link <绝对路径>` 注册个人级

---

## 13. 决策点汇总（已拍板）

| 决策 | 选择 | 拍板时间 |
|---|---|---|
| GUID 格式 | 标准 UUID v4（36 字符） | 2026-07-20 |
| seq 格式 | 4 位全局连续（0000-9999） | 2026-07-20 |
| phase 语言 | 中文 | 2026-07-20 |
| GUID 生成优先级 | Node → PowerShell → AI 兜底 | 2026-07-20 |
| 对话模式默认范围 | 全局（S 级也走） | 2026-07-20 |
| agent 在对话模式角色 | 主会话自己聊 | 2026-07-20 |
| 沟通文档 | 单一可信源 + agent 顶部引用 | 2026-07-20 |
| state.md 位置 | 保留 `.concord/state.md` | 2026-07-20 |
| 元数据文档命名 | `<name>.md`（不带 seq） | 2026-07-20 |
| master 索引命名 | `_requirements.md` | 2026-07-20 |
| linked-projects 位置 | `docs/concord/`（项目级）+ `.concord/`（可选） | 2026-07-20 |
| linked 路径方案 | 自动扫描 workspace_root + 只写名字 | 2026-07-20 |
| workspace_root 检测 | 同级往上扫 ≥2 个 git 项目 | 2026-07-20 |
| 失败处理 | 提示用户手动添加路径 | 2026-07-20 |

---

## 14. 文件改动清单（累计）

### 14.1 已改未提交（13 个 UUID 修复文件）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `skills/triage/SKILL.md` | new_requirement 门控 + UUID v4 |
| 2 | `commands/concord.md` | 默认对话 + new_requirement 路由 |
| 3 | `commands/concord-list.md` | 显式 new 入口 |
| 4 | `commands/concord-resolve.md` | 标准 UUID 例子 |
| 5 | `commands/concord-rollback.md` | 标准 UUID 例子 |
| 6 | `agents/planner-reviewer.md` | 对话模式 + 路径规则 |
| 7 | `agents/implementer.md` | 对话模式 + 路径规则 |
| 8 | `agents/code-reviewer.md` | 对话模式 + 路径规则 |
| 9 | `agents/summarizer.md` | 对话模式 + 路径规则 |
| 10 | `references/state-schema.md` | 标准 UUID |
| 11 | `references/workflow-guide.md` | 多需求并存描述 |
| 12 | `README.md` | 多需求并存描述 |
| 13 | `docs/requirement-architecture.md` | 全文 |

### 14.2 待实施（本轮新设计）

**新建（2）**：
- `references/communication-principles.md`
- `references/requirement-doc-template.md`

**修改（约 12）**：
- 4 agents 加"沟通原则"引用
- `commands/concord.md` —— git 提交检查点
- `commands/concord-rollback.md` —— 同步 `<name>.md`
- `commands/concord-summary.md` —— 同步 `<name>.md`
- `commands/concord-list.md` —— 读 `<name>.md`
- `commands/concord-link.md` —— 自动扫描
- `skills/project-init/SKILL.md` —— 建 `<name>.md`
- `skills/triage/SKILL.md` —— 写 `<name>.md` 初始
- `references/state-schema.md` —— 精简
- `references/workflow-guide.md` —— 加新结构
- `README.md` —— TOC + 文档索引
- `docs/lifecycle-architecture.md`（本文档，已写）

**重命名（1）**：
- `docs/concord/_index.md` → `_requirements.md`

**运行时生成**（不在源码中）：
- 每个需求文件夹下 `<name>.md`
- 可选 `.concord/linked-projects.json`（个人级，dict）+ `docs/concord/linked-projects.md`（项目级，团队共享）
- 可选 `.concord/state.md` frontmatter `workspace_root` 字段

---

## 15. 下一步

按用户授权"开始实现"，按 5 阶段分批实施，每阶段完成停下让你过目 commit message。

当前已生成本文档，待你审阅后开干。
