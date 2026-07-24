# Concord 状态结构

## 唯一状态源

活动状态固定为 `.concord/state.md`。文件由两部分组成：

1. YAML frontmatter：唯一机器可读源，runtime 只从这里读取和校验状态。
2. Markdown 正文：由 runtime 根据 frontmatter 重新生成的人类可读投影，不参与状态判断。

主会话和 agent 都不得手工编辑该文件。所有状态变更必须经过 runtime 原子写入，并携带最近一次读取到的 `expected_revision`。agent 只返回产物或 findings，只有主会话可以写状态。

`.concord/state.json` 仅是旧版本迁移源。迁移完成后改名为带时间戳的 `state.json.migrated-*` 备份；不得继续作为活动状态。若 `state.md` 与 `state.json` 同时存在，应停止并处理双源冲突。

## Frontmatter 结构

```yaml
---
version: 2
revision: 12
focus_requirement: 550e8400-e29b-41d4-a716-446655440000
operation_lock: null
requirements:
  - guid: 550e8400-e29b-41d4-a716-446655440000
    seq: "0000"
    name: 批量导入用户
    tier: L
    phase: TECHNICAL_PLAN
    directory: docs/concord/0000_批量导入用户_L
    workflow_type: standard
    maintenance: null
    assurance:
      mode: strict
      source: auto
      reason: "涉及权限与数据一致性"
    pending: null
    created_at: 2026-07-24T10:00:00+08:00
    last_updated: 2026-07-24T10:30:00+08:00
events: []
---
```

顶层字段：

| 字段 | 规则 |
|---|---|
| `version` | 当前为 `2`。 |
| `revision` | 非负整数，每次原子写入递增。 |
| `focus_requirement` | 当前需求 GUID 或 `null`，不保存目录名。 |
| `operation_lock` | 当前 spawn 事务锁或 `null`。全项目同一时间只允许一个活动操作。 |
| `requirements` | 需求条目列表。GUID 和 seq 均不得重复。 |
| `events` | 结构化事件日志。 |

## 需求条目

- `guid`：标准 UUID，需求真实且不可变的身份。委派、事件、状态和 commit 关联均使用 GUID。
- `seq`：四位展示序号，由 `state requirement next-seq` 分配；空项目首个需求为 `0000`，后续需求递增。已有状态迁移时保留原序号，不自动重排。
- `name`：展示名称。
- `tier`：首次注册允许 `UNCLASSIFIED`，且此时只能处于 `REQUIREMENT_CLARIFICATION`；planner 分类后必须更新为 `S/M/L/XL`。
- `phase`：当前 runtime 阶段。
- `directory`：`docs/concord/<four-digit-seq>_<localized-name>_<tier>`；可随展示字段调整，不等同于身份。序号必须是四位，例如 `0001`。目录展示名必须遵循 `.concord/config.json` 的 `language`；`cn` 下使用中文需求名和中文目录展示名，允许保留真实技术 token（如 `Java`、`API`、`OFD`、`SDK`）。
- `workflow_type`：`standard` 或 `maintenance_package`。旧状态缺省按 `standard` 处理。
- `maintenance`：维护型工作包状态；`standard` 时必须为 `null`。
- `assurance`：当前需求实际保障级别；未判定时为 `null`。判定后包含 `mode`（`light/strict`）、`source`（`auto/user/config`）和简短 `reason`。
- `pending`：等待用户决策、阻塞或回退信息；无待处理事项时为 `null`。
- `review_gate`：代码审核通过门禁；保存全部预期/已完成 reviewer、审核 diff 指纹和时间。进入 `CODE_REVIEW` 时清空，只有 `state review record` 可写入 pass。
- `created_at`、`last_updated`：ISO 8601 时间戳。

## 阶段与角色

| 阶段 | `state next-action` 的职责 |
|---|---|
| `REQUIREMENT_CLARIFICATION` | spawn `planner` |
| `REQUIREMENT_CONFIRMED` | spawn `plan-reviewer` |
| `TECHNICAL_PLAN` | spawn `plan-reviewer` |
| `PLAN_REVIEW` | spawn `plan-reviewer` |
| `READY_TO_IMPLEMENT` | 等待 DP3 |
| `IMPLEMENTING` | spawn `implementer` |
| `CODE_REVIEW` | spawn `code-reviewer` |
| `COMPLETED` | spawn `summarizer` |
| `ARCHIVED` | complete |

具体 tier 可跳过部分阶段，合法相邻转换以 runtime 的 tier path 为准。

保障级别会影响 M 级需求的有效路径：`M + light` 保持 `TECHNICAL_PLAN -> READY_TO_IMPLEMENT`，`M + strict` 必须经过 `PLAN_REVIEW`。L/XL 本身已经包含 `PLAN_REVIEW`；S 继续保持短路径。

`state next-action` 返回当前需求的 `assurance` 以及 `assurance_policy`。`assurance_policy` 包含 `report_style`、`reviewer_pool`、`plan_review_required` 和 `dp4_batches`，主会话用它决定汇报密度和 reviewer pool 展开方式。

团队配置可通过 `strict_paths`、`strict_keywords` 和 `light_max_tier` 影响 `state assurance decide`。这些策略来自共享配置，命中后必须升级为 `strict`，不得被本机配置或用户轻量请求覆盖。

## 维护型工作包

维护型需求使用 `workflow_type: standard|maintenance_package` 区分。`maintenance_package` 表示一个 bounded backlog 加 batch workflow，不代表新增用户生命周期子命令。

```yaml
workflow_type: maintenance_package
maintenance:
  boundary:
    include:
      - "订单模块低风险清理"
    exclude:
      - "支付流程"
      - "数据迁移"
    stop_condition: "backlog 清空或用户决定停止"
  backlog:
    - id: item-001
      type: bug
      severity: low
      risk: low
      source: planner
      summary: "订单列表空状态文案不一致"
      affected_files:
        - src/orders/list.ts
      requires_test: true
      suggested_action: "修正文案并补充空列表用例"
      status: open
  batches:
    - id: B1
      items:
        - item-001
      frozen: true
      status: planned
      reason: "同属订单列表低风险修复"
      created_at: 2026-07-24T10:31:00+08:00
      completed_at: null
      summary: null
```

Backlog item 规则：

- `id` 在当前需求内唯一，格式如 `item-001`。
- `type` 为 `bug|cleanup|refactor|docs|test`。
- `severity` 和 `risk` 为 `low|medium|high`。
- `source` 为 `user|planner|implementer|reviewer`。
- `status` 为 `open|batched|done|deferred|split`。

Batch 规则：

- 同一时间最多一个 active frozen batch。
- frozen batch 不允许被静默改写。
- 新发现 item 默认进入 backlog，不能自动进入当前 batch。
- batch 完成后 item 置为 `done`，batch 置为 `done`，需求回到继续下一批、补充发现或总结的等待态。

## Pending

`pending.type` 支持：

- `decision`：必须包含 `decision_point` 和 `question`。标准阶段允许 `DP1` 至 `DP4`；维护型工作包还允许 `BATCH_FREEZE` 和 `MAINTENANCE_COMPLETE_OR_CONTINUE`。
- `blocked`：必须包含 `reason`，可带 `required_action`。
- `rollback`：记录 `from`、`to` 和 `reason`。
- `git_commit`：代码审核通过后保存 `language`、Conventional Commit `message`、A/M/D/R `files`、`diff_fingerprint`、`generated_at` 和本地化 `question`。确认、修改或跳过前不得清除。

决策点必须写入结构化 pending。用户后续普通自然语言答复由主会话解释并清除 pending，再通过合法 transition 推进；不得要求用户再次调用 Concord。

## Operation Lock

活动锁字段包括：`id`、`owner`、`role`、`requirement_guid`、`phase`、`command`、`created_at`、`expires_at`。

每次 spawn 前必须先 acquire。agent 返回后，主会话校验结果，依次持久化 event，以及适用的 pending/transition；这些持锁写入都必须传 `--operation-id <OPERATION_ID>`。全部成功后才 release 对应 ID。spawn 失败也必须记录原因并释放锁。不得覆盖未过期锁、无 ID 写入或释放其他操作的锁；过期锁恢复必须显式记录事件。

## Events

事件至少记录：

```yaml
- at: 2026-07-24T10:31:00+08:00
  requirement_guid: 550e8400-e29b-41d4-a716-446655440000
  actor: planner
  phase: REQUIREMENT_CLARIFICATION
  action: requirement-drafted
  summary: 已生成需求确认文档
  artifacts:
    - docs/concord/0000_批量导入用户_L/00需求/02_需求确认.md
```

事件是审计记录，不替代需求条目当前状态。

## Runtime 操作

```text
python <runtime> state init .concord/state.md
python <runtime> state requirement next-seq .concord/state.md
python <runtime> state requirement add .concord/state.md --expected-revision <REV> --name "<name>" --directory "docs/concord/<four-digit-seq>_<localized-name>_UNCLASSIFIED"
python <runtime> state requirement tier .concord/state.md <GUID> --expected-revision <REV> --tier <S|M|L|XL> --directory "docs/concord/<same-four-digit-seq>_<localized-name>_<tier>" --operation-id <OPERATION_ID>
python <runtime> state assurance decide .concord/state.md <GUID> --expected-revision <REV> --input <context.json> --operation-id <OPERATION_ID>
python <runtime> state assurance set .concord/state.md <GUID> --expected-revision <REV> --mode light|strict --source auto|user|config --reason "<reason>" --operation-id <OPERATION_ID>
python <runtime> state maintenance init .concord/state.md <GUID> --expected-revision <REV> --input <boundary.json> --operation-id <OPERATION_ID>
python <runtime> state maintenance discover .concord/state.md <GUID> --expected-revision <REV> --project-root <PROJECT_ROOT> --operation-id <OPERATION_ID>
python <runtime> state maintenance item add .concord/state.md <GUID> --expected-revision <REV> --input <item.json> --operation-id <OPERATION_ID>
python <runtime> state maintenance item update .concord/state.md <GUID> item-001 --expected-revision <REV> --status deferred --operation-id <OPERATION_ID>
python <runtime> state maintenance item split .concord/state.md <GUID> item-001 --expected-revision <REV> --name "<name>" --tier <S|M|L|XL> --directory "docs/concord/<four-digit-seq>_<localized-name>_<tier>" --operation-id <OPERATION_ID>
python <runtime> state maintenance batch propose .concord/state.md <GUID> --max-items 3
python <runtime> state maintenance batch freeze .concord/state.md <GUID> --expected-revision <REV> --batch-id B1 --item item-001 --reason "<reason>" --operation-id <OPERATION_ID>
python <runtime> state maintenance batch complete .concord/state.md <GUID> --expected-revision <REV> --batch-id B1 --summary "<summary>" --operation-id <OPERATION_ID>
python <runtime> state maintenance backlog list .concord/state.md <GUID>
python <runtime> state read .concord/state.md
python <runtime> state next-action .concord/state.md
python <runtime> state lock acquire .concord/state.md <GUID> --expected-revision <REV> --owner main-session --role <ROLE> --command "<summary>"
python <runtime> state event append .concord/state.md <GUID> --expected-revision <REV> --actor <ACTOR> --action <ACTION> --summary "<summary>" --artifact <PATH> --operation-id <OPERATION_ID>
python <runtime> state pending set .concord/state.md <GUID> --expected-revision <REV> --type decision --decision-point DP1 --question "<question>" --operation-id <OPERATION_ID>
python <runtime> state pending clear .concord/state.md <GUID> --expected-revision <REV>
python <runtime> state transition .concord/state.md <GUID> <PHASE> --expected-revision <REV> --operation-id <OPERATION_ID>
python <runtime> state lock release .concord/state.md <OPERATION_ID> --expected-revision <REV>
python <runtime> state lock recover .concord/state.md <OPERATION_ID> --expected-revision <REV> --reason "<reason>"
python <runtime> state review record .concord/state.md <GUID> --expected-revision <REV> --input <aggregate.json> --expected-reviewer <ID> --diff-fingerprint <SHA256> --operation-id <OPERATION_ID>
python <runtime> state commit propose .concord/state.md <GUID> --expected-revision <REV> --input <proposal.json> --operation-id <OPERATION_ID>
python <runtime> state commit record .concord/state.md <GUID> --expected-revision <REV> --commit-hash <HASH>
python <runtime> state commit skip .concord/state.md <GUID> --expected-revision <REV> --reason "<reason>"
python <runtime> review aggregate --input <reviews.json> --expected-reviewer <ID> [--expected-reviewer <ID> ...]
python <runtime> git inspect <project-root> --file <PATH>
python <runtime> git execute <project-root> --message "<message>" --expected-fingerprint <SHA256> --file <PATH>
```

每一步都使用上一步返回的新 revision。冲突时重新读取并计算下一动作，不得强行覆盖。
