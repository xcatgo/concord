# Concord 状态结构

位置：`.concord/state.md`

`state.md` 只保存路由状态。详细历史写入每个需求的主文档和阶段文档。

## 结构

```yaml
focus_requirement: ""
focus_phase: 初始化
requirements: []
log: []
pending: ""
```

## 需求条目

```yaml
- guid: 550e8400-e29b-41d4-a716-446655440000
  seq: "0001"
  name: 批量导入用户
  tier: L
  phase: 需求确认
  directory: docs/concord/0001_批量导入用户_L
  started_at: 2026-07-23 10:00
  last_updated: 2026-07-23 10:00
```

## 阶段枚举

- 初始化
- 需求澄清
- 需求确认
- 技术方案
- 计划审核
- 待实施
- 实施中
- 代码审核
- 已完成
- 已归档

## 规则

- `guid` 不可变，作为需求稳定身份。
- `seq`、`name`、`tier` 组成展示目录名。
- `tier` 只允许 `S/M/L/XL`。
- `focus_requirement` 保存 GUID，不保存目录名。
- `focus_phase` 使用中文生命周期阶段。
- 默认只更新当前 focus 的需求，除非用户明确切换 focus。
- `log` 只记录路由事件，不保存完整对话历史。
- 外部项目路径不写入 `state.md`，统一由 `.concord/links.local.json` 或 `~/.codex/concord/links.json` 解析。
