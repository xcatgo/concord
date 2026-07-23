# Codex 主线架构

## 目标

Concord vNext 只面向 Codex。它不再维护多宿主运行逻辑，也不再把模型绑定写进角色文件。核心设计是：

- 五角色工作流保持不变。
- 角色提示词只描述职责。
- 模型由 Codex runtime model router 在 spawn 时决定。
- 安装目标固定为 `~/.codex/`。
- 决策点采用软停顿协议。

## 分层

| 层 | 内容 | 文件 |
|---|---|---|
| Core Workflow | S/M/L/XL、状态机、需求文档、意图锁、硬约束、审查规范 | `commands/`, `skills/`, `references/` |
| Role Registry | 五个角色的职责定义 | `agents/*.md` |
| Codex Adapter | 解析模型路由并构造 spawn request | `scripts/codex_model_router.py` |

## 角色

| Role | 主要职责 | 默认 profile |
|---|---|---|
| `planner` | 澄清需求、锁定边界、产出规划 | `strong` |
| `plan-reviewer` | 审查规划、指出漏洞、给出修改意见 | `strong` |
| `implementer` | 按规划实施、测试优先、对照约束 | `balanced` |
| `code-reviewer` | 只读审查代码变更 | `strong` |
| `summarizer` | 增量总结和归档 | `fast` |

## Spawn 行为

Codex adapter 提供统一入口：

```text
build_spawn_request(role, task, available_agent_types)
```

规则：

1. 查 `~/.codex/concord/models.toml`，不存在则用 `references/codex-model-routing.toml`。
2. 角色映射到 profile，profile 提供 `model`、`reasoning_effort`、`service_tier`。
3. `available_agent_types` 包含该 role 时，spawn request 使用该 role。
4. 不包含该 role 时，spawn request 使用 `default`，并在 message 中注入角色标记。
5. 每次 spawn request 显式携带模型字段。

## 非目标

- v1 不做多个模型同时审同一产物的联合审查。
- v1 不实现硬权限隔离；审查只读由角色纪律、工作流和测试约束保证。
- v1 不维护其他宿主的安装路径、配置路径或运行逻辑。
