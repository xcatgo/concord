# 需求主文档模板

> 生成本模板时必须读取 `.concord/config.json`。默认 `language: cn`，因此正文、标题和生成文件名使用中文；只有显式设置为 `en` 时才使用英文。

文件名直接使用需求名，例如：

```text
docs/concord/0000_批量导入用户_L/批量导入用户.md
```

```yaml
---
guid: <uuid-v4>
seq: "0000"
name: <需求名>
tier: S/M/L/XL
phase: 需求确认
workflow_type: standard|maintenance_package
requested_assurance: auto|light|strict|null
risk_signals: []
recommended_assurance: light|strict
created_at: YYYY-MM-DD HH:MM
last_updated: YYYY-MM-DD HH:MM
---
```

## 编号约定

阶段文档正文必须使用稳定编号，便于后续计划、实施、审核和总结引用：

- `REQ-001`：需求项
- `SCOPE-001`：范围项
- `NONGOAL-001`：非目标
- `CONSTRAINT-001`：硬约束
- `AC-001`：验收标准
- `RISK-001`：风险
- `TASK-001`：实施任务
- `Q-001`：开放问题
- `FINDING-001`：审核发现

## 目录

- [原始需求](#原始需求)
- [当前状态](#当前状态)
- [意图锁](#意图锁)
- [保障建议](#保障建议)
- [维护型工作包](#维护型工作包)
- [阶段文档](#阶段文档)
- [用户确认记录](#用户确认记录)
- [Git 记录](#git-记录)
- [阶段历史](#阶段历史)
- [备注](#备注)

## 原始需求

<用户最初提出的需求>

## 当前状态

- 当前阶段：
- 待确认事项：
- 下一步：

## 意图锁

<一句话说明本需求只做什么、不做什么、必须保持什么不变。>

## 保障建议

- requested_assurance: <用户显式要求的 auto/light/strict；未说明时为 null>
- risk_signals:
  - <基于需求、代码现状、项目约束或开放问题的风险信号>
- recommended_assurance: <planner 建议的 light 或 strict>
- 说明：planner 只给建议，主会话必须调用 runtime `state assurance decide`，最终以 runtime 写入 `.concord/state.md` 的结果为准。

## 维护型工作包

> 仅当 `workflow_type: maintenance_package` 时填写。普通单点需求保留本节为空或写“不适用”。

### 边界

- 做：
- 不做：
- 停止条件：
- 升级或拆分规则：

### Backlog

| ID | 类型 | 严重度 | 风险 | 来源 | 摘要 | 影响文件 | 需要测试 | 状态 |
|---|---|---|---|---|---|---|---|---|

### Batch 历史

| Batch | Items | 状态 | 冻结原因 | 完成摘要 |
|---|---|---|---|---|

维护型工作包必须先建立 bounded backlog，再 freeze the batch 后实施。用户、implementer 或 reviewer 新发现的问题先进入 backlog；除非用户明确确认，否则 must not silently expand 当前 batch。

## 阶段文档

| 阶段 | 文档 |
|---|---|
| 需求 | `00需求/02需求确认.md` |
| 技术方案 | `01技术方案/00技术计划书.md` |
| 计划审核 | `02计划审核/00计划审核报告.md` |
| 实施 | `03实施/00实施记录.md` |
| 代码审核 | `04代码审核/00代码审核报告.md` |
| 总结 | `05总结/00需求总结.md` |

## 用户确认记录

| 时间 | 决策点 | 确认内容 |
|---|---|---|

## Git 记录

| 时间 | Commit | 说明 |
|---|---|---|

## 阶段历史

| 时间 | 阶段 | 动作 |
|---|---|---|

## 备注

需求主文档不记录外部项目路径或项目级外部引用。需要读取外部上下文时，在技术计划书中引用 `docs/concord/CONCORD.md` 里的项目级外部项目名称。
