# 多 Agent 与模型路由

## 目标

Concord 使用 Codex multi-agent 能力，让不同角色承担不同阶段职责。模型选择不写在角色文件里，而是在 spawn 时按角色解析。

## JSON 配置

默认路由定义在 `references/codex-model-routing.json`，用户覆盖定义在 `~/.codex/concord/models.json`。

```json
{
  "version": 1,
  "roles": {
    "planner": {
      "model": "gpt-5.6-terra",
      "reasoning_effort": "medium"
    },
    "implementer": {
      "model": "gpt-5.5",
      "reasoning_effort": "medium"
    }
  }
}
```

每个角色只支持：

- `model`
- `reasoning_effort`

不支持 `service_tier`、`access`、`permissions`。只读审核是角色纪律，不是 Codex 硬权限字段。

## Apply 行为

`concord model apply` 支持三种输入：

- 严格子命令。
- 用户消息中的 JSON 块。
- 明确自然语言，例如“planner 用 sol high，implementer 用 terra medium”。

如果用户明确要求应用，Concord 校验后写入 `~/.codex/concord/models.json`，写入前备份旧文件。如果用户只是询问配置是否可行，则只预览不写入。

## Spawn 行为

Codex adapter 构造 spawn request 时必须：

1. 根据 role 解析模型配置。
2. 显式传入 `model`。
3. 在存在时传入 `reasoning_effort`。
4. 如果 Codex 暴露了同名 agent type，使用该 role。
5. 如果没有暴露同名 agent type，使用 `default`，并在 message 中注入对应角色提示。

## 并行策略

Codex 可以并行运行多个 agent，但 Concord v1 不把并行作为默认主流程。只有互不依赖的任务才适合并行，例如：

- 多个独立模块的方案审查。
- 多批互不重叠的代码审查。
- 总结和只读资料整理。

需求确认、技术方案定稿、实施和审核之间仍然按阶段推进，避免多个 agent 同时改变需求边界。

## Reviewer 纪律

code-reviewer 是只读角色。它可以读取代码、diff、测试结果、Concord 文档和已解析外部项目，但不能修改文件。发现问题时输出 review findings，由主会话或 implementer 决定是否修复。
