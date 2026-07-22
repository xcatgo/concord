# state.md Schema 完整文档

> [TOC]
> 位置：`.concord/state.md`
> 写入者：主会话（每次状态推进时）
> 读取者：所有 agent + 主会话路由

## v0.4.0+ 精简定位（重要）

state.md **只做"路由"**，**不做"详细状态记录"**：

| 维度 | state.md | 需求元数据文档 `<name>.md` |
|---|---|---|
| **职责** | 全局路由 + 最小索引 | 该需求详细状态 + 历史 + Git + 决策 |
| **内容** | `focus_requirement` + `requirements[]`（最小字段） | frontmatter + 7 个章节 |
| **变化频次** | 低（每次状态推进） | 中（每个 agent 动作都更新） |
| **进版本库** | ❌（`.concord/`） | ✅（`docs/concord/<seq>_<name>_<tier>/`） |
| **冲突风险** | 低（极简） | 中（但 git diff 友好） |

**单一可信源原则**：详细状态/历史/Git 记录/决策都到 `<name>.md`，state.md 不重复存储。

> **为什么这样切分**：
> - state.md 频繁变化会污染 git diff（多分支冲突）
> - 元数据文档独立 → 每个需求"自治"、跨分支友好
> - state.md 极简 → 启动时一次 Read 完整加载，不卡顿

**字段保持不变**——下面所有 schema 仍适用，只是职责边界明确了：state.md 的字段是"路由必需"，**详细属性查询走 `<name>.md`**。

## 完整示例

## 完整示例

```markdown
# Concord 状态

# === 当前焦点（/concord 上下文） ===
focus_requirement: 550e8400-e29b-41d4-a716-446655440000                       # 纯 guid（≠ 文件夹名）
focus_phase: 方案评审                              # 中文 phase

# === 活跃需求（多需求并存，按最后更新时间倒序） ===
# guid 是真实身份，seq 是展示序号，name 是短名
# 文件夹名 = <seq>_<name>_<tier>，不含 guid
requirements:
  - guid: 550e8400-e29b-41d4-a716-446655440000                                # 标准 36 字符 UUID v4（绝对唯一，工具生成）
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
  - 2026-07-20 14:30 初始化完成
  - 2026-07-20 14:35 需求确认完成
  - 2026-07-22 10:15 进入方案评审

# === 快捷 ===
pending: 请阅读需求文档并讨论开放问题，确认后说 ok
```

## 字段说明

### 焦点段

| 字段 | 类型 | 含义 | 写入者 |
|---|---|---|---|
| `focus_requirement` | string | 当前 focus 的 **guid**（标准 36 字符 UUID v4，**≠ 文件夹名 ≠ seq**） | /concord 路由 |
| `focus_phase` | string | 当前 focus 的 phase（**中文**） | /concord 路由 |

### 个人配置段（v0.4.0+ 新增）

| 字段 | 类型 | 含义 | 写入者 |
|---|---|---|---|
| `workspace_root` | string（绝对路径） | 工作区根目录（≥2 个 git 项目的父目录），用于解析 `docs/concord/linked-projects.md` 中的项目名 → 路径 | `/concord-link` 默认 scan 时自动检测或用户手动指定 |

**为什么在 state.md**：
- `.concord/` 下其他文件都是机器消费（state.md 路由、`linked-projects.json` 项目字典）
- workspace_root 是个人的全局配置，放在 state.md 跟其他路由信息一起最自洽
- **不要单独再开一个 JSON**——避免文件碎片化

### 活跃需求列表段

`requirements` 是一个 YAML 列表，每项包含：

| 字段 | 类型 | 含义 | 写入者 | 备注 |
|---|---|---|---|---|
| `guid` | string (36 字符 UUID v4) | **真实身份**（绝对唯一，工具生成） | triage 时生成 | **永不动** |
| `seq` | string (4 位数字 0-pad) | 展示序号（**可能重复**） | triage 时生成 | 冲突时 /concord-resolve 改 |
| `name` | string | 短关键字名（4-8 字） | triage 后提取 | **可改** |
| `tier` | enum | 规模等级：`S` / `M` / `L` / `XL` / `未判定` | triage | |
| `phase` | string | 该需求独立的中文 phase | 状态推进时 | |
| `started_at` | string (ISO 8601) | 创建时间 | triage | |
| `last_updated` | string (ISO 8601) | 最后状态推进时间 | 每次状态推进 | |

### 日志段

`log` 是一个时间倒序的列表（旧的在后、新的在前），每项格式：
```
- YYYY-MM-DD HH:MM <动作描述>
```

### 快捷段

| 字段 | 类型 | 含义 |
|---|---|---|
| `pending` | string | 当前 focus 的待办提示，按 `focus_phase` 派生 |

## phase 枚举（中文）

| 中文 | 英文别名 | 含义 | 转移方向 |
|---|---|---|---|
| `初始化` | INIT | 无状态/未初始化 | → 需求确认 |
| `需求确认` | REQUIREMENT | 需求起草与讨论中 | → 方案评审（M/L/XL）/ 实施中（S） |
| `方案评审` | PLAN_REVIEW | 审核与产出实施文档中（仅 M/L/XL） | → 方案已定 |
| `方案已定` | PLAN_APPROVED | 实施文档已就绪 | → 实施中 |
| `实施中` | IMPLEMENTING | implementer 运行中 | → 已实施 |
| `已实施` | IMPLEMENTED | 实施完成 | → 审查中 |
| `审查中` | REVIEWING | code-reviewer 运行中 | → 已完成 |
| `已完成` | DONE | 审查完成 | → 已归档（可选） |
| `已归档` | ARCHIVED | 显式归档 | 终态 |

**严格有序**（不能跳）：`初始化 → 需求确认 → 方案评审 → 方案已定 → 实施中 → 已实施 → 审查中 → 已完成 → 已归档`

## 兼容迁移

老 state.md 格式（`phase: REQUIREMENT` 单字段）：

检测到旧格式时，**主会话自动迁移**：
1. 旧 `phase` → 转为 `focus_phase`（中文化：`REQUIREMENT` → `需求确认`）
2. 旧 `tier` → 派生一个 guid + seq=0000 + name="未命名" 需求
3. 旧 `log` → 转为新 `log`
4. 旧 `pending` → 派生新 `pending`
5. `focus_requirement` 设为新生成的 guid

迁移仅在主会话首次读到老格式时执行一次，迁移过程会在 log 追加一行"YYYY-MM-DD HH:MM 自动迁移自老格式"。

老项目（按用户决定**不迁移**）：维持扁平，主会话识别到时给提示"建议用 /concord-rollback 归档后重建"。

## 双标识关系（关键）

| 标识 | 唯一性 | 进文件夹名？ | 用途 |
|---|---|---|---|
| `guid` | **绝对唯一** | ❌ | state 索引、agent 委派、日志、commit 关联 |
| `seq` | 项目内唯一 | ✅ | 文件夹名、index 排序 |
| `name` | 不唯一 | ✅ | 文件夹名、index 展示 |
| `tier` | 不唯一 | ✅ | 文件夹名、需求等级展示 |

**核心规则**：
- **真实身份 = guid**（永远不变、永远唯一）
- **展示形式 = seq_name_tier**（可改、可能重复）
- seq/name 改了不影响 guid；guid 改了 seq/name 不变
- agent 委派、日志、commit 关联——**全部基于 guid**

## 写入规则

1. **append-only log**：`log` 永远只追加，不删除
2. **聚焦修改**：状态推进只改 focus 对应的 entry（其他活跃需求 entry 不动）
3. **时间戳 ISO 8601**：`YYYY-MM-DD HH:MM` 格式（不要带秒、不要带时区）
4. **中文 phase 优先**：写文件时用中文，英文别名仅用于文档/兼容

## 读取规则

- 主会话用 Read 工具读
- agent 用 Read 工具读
- 解析时容错：字段缺失视为空、未知 phase 视为 `初始化`
- 多需求并存时**不假定顺序**——按 `last_updated` 倒序展示
