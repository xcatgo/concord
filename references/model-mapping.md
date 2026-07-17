# Concord 模型映射（运行时参考）

本文件供 agent / 用户查阅当前模型映射机制。设计背景与完整论证见 `docs/model-mapping.md`。

## 三层职责

| 层 | 位置 | 角色 | 进 git？ |
|---|---|---|---|
| 源（别名） | `concord/agents/*.md` 的 `model: opus/sonnet/haiku` | 可分享、稳定档位 | ✅ |
| 部署态（产物） | `~/.claude/agents/*.md` 的 `model: gpt-5.5` 等 | apply 物化，Claude Code 实际读取 | ❌ |
| 指纹 | `~/.claude/.concord-model-sync.json` | 记录上次 apply 的 provider+三档，供 triage 自检 | ❌ |

## apply 触发点（3 个）

1. **安装/同步末尾**：`scripts/install.sh` 检测到 codemoss 环境自动 apply 一次。
2. **triage 开工自检**：每次工作流 triage 派发 agent 前，读当前 provider 与指纹比对，相同跳过（毫秒级），不同才重写。
3. **手动**：`/concord-model apply`（切 provider 后想立即生效时）。

## 兼容性边界（重要）

| 客户端 | 是否 apply | 原因 |
|---|---|---|
| CC GUI / codemoss | ✅ 必须 | 不把 env 透传给 subagent，别名回退 claude-opus-4-8 崩 |
| 官方 Claude Code CLI + 真 Anthropic | ❌ 不 | env 正常解析别名；误 apply 出 gpt-5.5 反而错 |
| 官方 CLI + 兼容网关 | ❌ 不 | 用户在自己 env 配三档即可 |
| 其他 CC 封装（CodeBuddy 等） | 视检测 | subagent 报 claude-opus-4-8 就走 apply |

**源码永远保持别名**，不写死任何私有网关模型名 → 一套 Concord 跨客户端安全、可分享。

## 故障排查

- subagent 报 `claude-opus-4-8` / 503 → 部署态 agent 仍是别名且 env 未生效 → 跑 `/concord-model apply` 并重启 CC GUI。
- 切 provider 后 agent 仍请求旧模型 → 重跑 `/concord-model apply`。
- 想临时降级不报错 → 把 agent 的 `model:` 改 `inherit`（退回主会话模型）。
