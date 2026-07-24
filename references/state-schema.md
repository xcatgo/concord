# Concord 状态结构

位置：`.concord/state.json`

`state.json` 是唯一机器可读状态源。`docs/concord/CONCORD.md`、需求主文档和阶段文档只作为人类可读投影，不参与状态解析。

## 顶层结构

```json
{
  "version": 1,
  "revision": 0,
  "focus_requirement": null,
  "requirements": [],
  "log": []
}
```

## 需求条目

```json
{
  "guid": "550e8400-e29b-41d4-a716-446655440000",
  "seq": "0001",
  "name": "批量导入用户",
  "tier": "L",
  "phase": "REQUIREMENT_CLARIFICATION",
  "directory": "docs/concord/0001_批量导入用户_L",
  "pending": null,
  "created_at": "2026-07-24T10:00:00+08:00",
  "last_updated": "2026-07-24T10:00:00+08:00"
}
```

## 阶段枚举

- `REQUIREMENT_CLARIFICATION`
- `REQUIREMENT_CONFIRMED`
- `TECHNICAL_PLAN`
- `PLAN_REVIEW`
- `READY_TO_IMPLEMENT`
- `IMPLEMENTING`
- `CODE_REVIEW`
- `COMPLETED`
- `ARCHIVED`

## 规则

- `guid` 不可变，作为需求稳定身份。
- `seq`、`name`、`tier` 组成展示目录名。
- `tier` 只允许 `S/M/L/XL`。
- `focus_requirement` 保存 GUID，不保存目录名。
- 顶层不保存 `focus_phase`，当前阶段从 focus 需求条目的 `phase` 推导。
- 所有写入必须提供读取时看到的 `expected_revision`。
- 写入必须通过 runtime 完成，并使用原子替换。
- 外部项目路径不写入 `state.json`，统一由 `.concord/links.local.json` 或 `~/.codex/concord/links.json` 解析。

## 旧状态迁移

旧 `.concord/state.md` 只作为显式一次性迁移输入。迁移成功后，runtime 把旧文件移动为 `state.md.migrated-*` 备份；迁移失败时不得改动旧文件。
