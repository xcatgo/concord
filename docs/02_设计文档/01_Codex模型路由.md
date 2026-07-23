# Codex 模型路由

## 配置位置

默认参考文件：

```text
references/codex-model-routing.toml
```

用户覆盖文件：

```text
~/.codex/concord/models.toml
```

安装脚本只在用户覆盖文件不存在时创建它。后续升级不会覆盖用户选择。

## 配置结构

```toml
[roles]
planner = "strong"
plan-reviewer = "strong"
implementer = "balanced"
code-reviewer = "strong"
summarizer = "fast"
default = "balanced"

[profiles.strong]
model = "gpt-5.6-sol"
reasoning_effort = "high"
service_tier = "priority"
```

字段：

| 字段 | 必填 | 说明 |
|---|---|---|
| `model` | 是 | Codex spawn 使用的具体模型 |
| `reasoning_effort` | 否 | 推理强度 |
| `service_tier` | 否 | 服务档位 |

## Fallback

当角色未配置时：

1. 使用 `roles.default`。
2. 如果 `roles.default` 也不可用，使用内置 `balanced`。
3. 返回 warning，便于命令层向用户解释 fallback。

当角色 agent type 不可用时：

1. `agent_type = "default"`。
2. message 开头注入 `Concord role: <role>`。
3. 仍按原 role 解析模型 profile。

## 测试要求

- `planner` 解析到 `strong`。
- `implementer` 解析到 `balanced`。
- `summarizer` 解析到 `fast`。
- 未配置 role 返回明确 warning。
- 用户配置覆盖默认配置。
- spawn request 始终包含模型字段。
