# 多 Agent 与模型路由

## 角色调度

Concord 的固定角色链是：

```text
planner -> plan-reviewer -> implementer -> code-reviewer -> summarizer
```

角色提示词描述职责，不绑定模型。主会话每次先调用 `state next-action` 获得确定性 role，再解析模型配置并构造 `spawn_agent`。不得根据用户措辞临时跳过角色，也不得要求 agent 直接推进 state。

首次 `concord <自然语言需求>` 必须立即走 next-action 并 spawn `planner`。后续普通自然语言用于解决 DP pending 或修正当前阶段，不要求再次调用 Concord。

## 模型配置

默认路由来自 `references/codex-model-routing.json`，个人覆盖来自 `~/.codex/concord/models.json`：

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

每个角色只支持 `model` 和可选 `reasoning_effort`。`service_tier`、`access`、`permissions` 不是支持字段；只读审核是角色纪律，不是模型权限配置。

## Spawn 前置锁

任何 role 的 spawn 都必须处于主会话拥有的 operation lock 内：

1. runtime read/next-action 返回 GUID、phase、role 和 revision。
2. 主会话用 GUID、role、owner 和 command acquire lock。
3. acquire 成功后才能调用 `spawn_agent`。
4. 委派消息包含 GUID、需求目录、意图锁、硬约束、写范围、预期产物和验收条件。
5. agent 只返回产物/findings，不写 `.concord/state.md`。
6. 主会话校验结果，写 event，并执行适用的 pending/transition。
7. 所有结果持久化后 release 精确 operation ID，再次 next-action。

并行 agent 只有在任务互不依赖、写范围不重叠且状态仍由单一主会话串行提交时才可使用。全项目 operation lock 默认阻止生命周期角色并行推进。

多模型审核默认只在高保障模式或显式模型数组配置时启用。轻量模式保持单 reviewer，以控制 token 消耗和等待时间。

## Reviewer 纪律

`code-reviewer` 只读代码、diff、测试结果、Concord 文档和已解析外部源码，按严重度返回可定位 findings。它不能修改文件、提交代码或写状态。主会话负责记录 event 并决定回到 implementer 修复还是进入总结。

`plan-reviewer` 可以写委派范围内的方案产物，但同样不能写 state。所有角色的状态结果都由主会话在持锁期间处理。

## 决策点交互

DP1-DP4 由主会话写为 structured pending。用户的普通自然语言回复解决 pending，主会话清除/更新 pending、执行合法 transition，再按 next-action 调度下一角色。维护子命令与生命周期确认是两类不同意图，不应混淆。
