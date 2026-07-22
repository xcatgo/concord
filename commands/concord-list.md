列出/管理所有需求（活跃 + 已归档）。支持切换 focus、新建、归档、查看详情。

用法：
  /concord-list                  列出所有需求（活跃 + 已归档），按 seq 排序
  /concord-list active           只列活跃需求
  /concord-list archived         只列已归档需求
  /concord-list <guid>           查看指定需求的详情（路径、phase、日志摘要）
  /concord-list focus <guid>     切换 focus 到指定需求
  /concord-list new              新建需求（走 triage 流程）

# 你是主 agent，请逐步执行

## 1. 读 state.md 和元数据文档
- 读 `.concord/state.md` 的 `requirements[]` 和 `docs/concord/CONCORD.md` 需求索引
- **v0.4.0+**：合并两边数据（state 是路由源，`<name>.md` 元数据文档是详细可信源）
- 合并逻辑：
  - state 给出快速索引（guid / seq / name / phase / last_updated）
  - 元数据文档给出完整信息（阶段流转历史、Git 记录、决策记录）
  - 健康检查时若两者不一致（如 state 还在"方案评审"但元数据文档已经"已完成"），标红提示

## 2. 解析参数
- 无参 → 默认 `active`（列活跃需求）
- `active` / `archived` → 过滤
- `<guid>` → 跳到第 4 步详情
- `focus <guid>` → 跳到第 5 步切换
- `new` → 跳到第 6 步新建

## 3. 列表展示

按 seq 升序展示（活跃在上、已归档在下）：

```
📋 需求列表（活跃 N 个，已归档 M 个）

活跃：
  [seq 0000] guid=550e8400-e29b-41d4-a716-446655440000  name=水印功能      tier=M  phase=方案评审  最后更新 2026-07-22 10:15  🔄
  [seq 0001] guid=7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a  name=版本号参数    tier=S  phase=需求确认  最后更新 2026-07-22 09:00  📝 ← FOCUS
  [seq 0002] guid=9f1c2b3a-4d5e-4f60-8a7b-1c2d3e4f5a6b  name=接口重构      tier=XL phase=实施中    最后更新 2026-07-22 14:30  🔄

已归档：
  [seq 0003] guid=c2a1b0f9-8e7d-4c6b-a5f4-3210fedcba98  name=初版架构      tier=L  phase=已归档    完成 2026-07-18 18:00     📦
```

**FOCUS 标记**：当前 focus 的需求后面加 `← FOCUS`。

## 4. 查看详情（`<guid>`）
对指定 guid 输出（v0.4.0+ 同时读 `<name>.md` 元数据文档）：

```
需求详情：550e8400-e29b-41d4-a716-446655440000
  名称：水印功能
  序号：0000
  tier：M
  阶段：方案评审
   文件夹：docs/concord/0000_水印功能_M/
   元数据文档：docs/concord/0000_水印功能_M/水印功能.md
  文档清单：
    00需求/00_需求确认.md  (frontmatter 完整)
    01规划/00_方案评审.md
    01规划/02_提案.md
    01规划/04_任务.md
  started_at：2026-07-20 14:30
  last_updated：2026-07-22 10:15
  状态：DONE 不一致 ❌（元数据文档标"已完成"但 state 还在"方案评审"）

  阶段流转历史（来自 <name>.md）：
    2026-07-20 14:30 初始化
    2026-07-20 14:35 需求确认
    2026-07-22 10:15 进入方案评审

  Git 提交记录（来自 <name>.md）：
    2026-07-20 17:00 def5678 实施中 feat: 完成水印主体

  关联文档链接：见 <name>.md "关联文档" 章节
```

**健康检查**：自动检测 state.md / `CONCORD.md#需求索引` / `<name>.md` 元数据文档是否一致，不一致时标红提示。

## 5. 切换 focus（`focus <guid>`）
- 校验 guid 在 requirements[] 里
- 更新 state.md `focus_requirement`
- 报告：新 focus = `<name>` (seq `<seq>`), phase = `<phase>`

## 6. 新建需求（`new`）
- 这是允许生成 UUID 的显式入口：调用 `triage(new_requirement=true)`。
- triage 必须先读 state 并执行幂等检查：若目标需求 entry 已存在则复用；只有不存在时才生成一次完整 UUID v4、分配 seq、提取 name、建文件夹并立即写入 state。
- 报告：新需求 `<name>` (guid `<guid>`, seq `<seq>`)，已自动设为 focus。
- 除本入口和 `/concord` 明确选择“新建需求”外，其他任何 triage 调用都必须使用 `new_requirement=false`。

# 注意事项
- 列表展示的"最后更新"从 state.md `last_updated` 读（不是文件系统 mtime——文件系统时间不准）
- 状态 emoji 对应：🔄 进行中 / 📝 讨论中 / ✅ 已完成 / 📦 已归档
- **不修改任何文件**（除非用 `focus` 或 `new` 子命令）
- 多需求并存时，列所有活跃让用户自由切换
