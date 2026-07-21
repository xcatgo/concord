# 模型路由方案对比与 OpenCode 迁移方案

> 日期：2026-07-21
> 范围：Concord 插件的多模型分配机制现状评估、自建路由替代方案、向 OpenCode 迁移的具体做法
> 结论先行：**现状是"角色→三档别名"的静态映射**；Claude Code 体系内最优自建路由是 claude-code-router 或本地网关；**OpenCode 原生支持 per-agent 具体模型（含跨供应商），可以彻底删掉 ccswitch + 物化这一整层**。

---

## 1. 现状确认：是的，目前按"模型角色"分配

Concord 的多模型机制链路如下：

```
agent 文件 frontmatter          Claude Code 内部            cc switch 写入的 env                实际请求
┌─────────────────────┐      ┌──────────────────┐      ┌────────────────────────────┐      ┌──────────┐
│ planner-reviewer:   │      │ 别名解析          │      │ ANTHROPIC_DEFAULT_         │      │ gpt-5.5  │
│   model: opus   ────┼─────▶│  opus    ────────┼─────▶│   OPUS_MODEL=gpt-5.5  ────┼─────▶│ (强档)   │
│ implementer:        │      │  sonnet  ────────┼─────▶│   SONNET_MODEL=gpt-5.5 ───┼─────▶│ (平衡档) │
│   model: sonnet     │      │  haiku   ────────┼─────▶│   HAIKU_MODEL=gpt-5.4-mini├─────▶│ (轻量档) │
│ summarizer:         │      └──────────────────┘      └────────────────────────────┘      └──────────┘
│   model: haiku      │                 所有 agent 共享同一个 ANTHROPIC_BASE_URL（单一供应商）
└─────────────────────┘
```

本质特征：

| 特征 | 说明 |
|---|---|
| **角色分配** | 4 个 agent 按职责绑到 3 个档位（规划/审查→opus、实施→sonnet、总结→haiku） |
| **静态映射** | 档位→具体模型的对应关系写在 env 里，运行时不会变 |
| **单供应商** | 所有角色共享一个 base URL，不能"规划用 Anthropic、总结用本地模型" |
| **别名间接层** | agent 源码写的是 `opus/sonnet/haiku` 别名，不是具体模型名 |

## 2. 为什么"效果一般"——这套机制的五个结构性痛点

| # | 痛点 | 根因 | Concord 现状 |
|---|---|---|---|
| 1 | **codemoss/CC GUI 下 subagent 拿到错误模型**（503） | 封装层不透传 env 给子进程，别名回退到二进制硬编码默认 | 被迫做 **apply 物化**：把具体模型名写进部署态 `~/.claude/agents/*.md`（`scripts/apply-models.py` + `/concord-model apply` + triage 开工自检指纹） |
| 2 | **粒度只有 3 档** | `model` 字段只接受 `opus/sonnet/haiku` 枚举 | planner 和 code-reviewer 只能挤同一档 opus，无法差异化 |
| 3 | **不能跨供应商** | 所有请求走同一个 base URL | 想让 summarizer 用免费本地模型省钱 → 做不到 |
| 4 | **Task 工具不能传具体模型名** | Agent 工具 schema 把 `model` 限死为枚举 | per-invocation 动态选模型这条路被堵死（model-mapping.md §1.3 已实测） |
| 5 | **切 provider 有维护动作** | 物化产物是指纹绑定的 | 每次 ccswitch 切供应商要重跑 `/concord-model apply`（triage 自检兜底，但仍是额外环节） |

一句话：**别名+env 方案是"客户端替你做路由"，而客户端这层恰恰最不可靠**（封装差异、枚举限制、env 透传 bug）。物化方案能用，但它是绕过客户端 bug 的补丁，不是路由架构。

## 3. 自建路由的其他办法（留在 Claude Code 体系内）

如果你不想换客户端，"自建路由"有三条路，按推荐度排序：

### 方案 A：claude-code-router ★★★★（最贴合你的需求）

[musistudio/claude-code-router](https://github.com/musistudio/claude-code-router) 是专为 Claude Code 做的本地路由层，`ANTHROPIC_BASE_URL` 指向它，它再把请求转发给不同上游。

```jsonc
// ~/.claude-code-router/config.json 示意
{
  "Providers": [
    { "name": "geek", "api_base_url": "https://geekspace.cloud/v1/messages", "models": ["gpt-5.5", "gpt-5.4-mini"] },
    { "name": "local", "api_base_url": "http://localhost:11434/v1/messages", "models": ["qwen3:14b"] }
  ],
  "Router": {
    "default":     "geek,gpt-5.5",        // 主会话/implementer
    "think":       "geek,gpt-5.5",        // 带 thinking 的请求（规划/审查）
    "background":  "geek,gpt-5.4-mini",   // haiku 档请求（summarizer/title）
    "longContext": "geek,gpt-5.5"
  }
}
```

- ✅ Concord 角色映射天然契合：`background`（haiku 档请求）→ summarizer，`think` → planner/code-reviewer，`default` → implementer
- ✅ **跨供应商**：每个场景可以指向不同 provider（背景任务甚至可以挂本地 Ollama，零成本）
- ✅ agent 文件完全不用物化，`model: haiku` 这类别名由 router 按请求特征识别
- ⚠️ 路由依据是**请求特征**（是否带 thinking、上下文长度、模型名档位），不是严格的"agent 角色"——两个同为 opus 档的 agent 仍无法区分
- ⚠️ 多一个常驻进程要运维

### 方案 B：通用 LLM 网关（LiteLLM / one-api / new-api）★★★½

把 `ANTHROPIC_BASE_URL` 指向本地网关，网关按 **model 名** 路由到不同上游。

- ✅ 成熟稳定，自带重试/熔断/计费/缓存
- ✅ 跨供应商混用
- ❌ 只认 model 名——`opus` 别名过来就是一个字符串，等价于把 ccswitch 的三档映射搬到网关里，**没有解决粒度问题**，只是换了维护位置
- 适合：你已经要管多个供应商 key、想统一出口时顺带做

### 方案 C：自写 proxy 按请求内容路由 ★★★（灵活，有工程量）

Claude Code 的 subagent 请求，其 system prompt / metadata 里带有 agent 身份信息。自己写一个 100~200 行的 FastAPI/Express 代理，拦截 `/v1/messages`，检查请求体里的 agent 标识或 system prompt 特征，**真正按角色**转发到任意上游模型。

- ✅ 唯一能做到"planner 和 code-reviewer 同为 opus 档但用不同模型"的办法（真·角色路由）
- ✅ 可以叠加自定义逻辑：按任务复杂度、token 预算动态选模型
- ❌ 要自己维护；Claude Code 请求格式升级要跟
- 适合：前两个方案的粒度都不够、且愿意养一个小服务时

### 方案 D：维持物化现状 ★★★

能用，维护点（apply 脚本 + 指纹自检）已经写好。如果供应商常年不换、模型也固定，留着没问题。它的真正问题不是"不工作"，而是**这层复杂度本来不该存在**。

### 四个方案对比

| | 粒度 | 跨供应商 | 运维成本 | 客户端侵入 |
|---|---|---|---|---|
| A. claude-code-router | 场景级（4-5 类） | ✅ | 中（常驻进程） | 无 |
| B. LLM 网关 | 档位级（同现状） | ✅ | 中 | 无 |
| C. 自写 proxy | **真·角色级** | ✅ | 高（自维护） | 无 |
| D. 物化（现状） | 档位级 | ❌ | 低但有维护动作 | agent 文件被改写 |

## 4. OpenCode 方案：路由这一层直接消失

OpenCode 的架构差异决定了它**不需要路由层**：

1. **单进程多 agent**：subagent 不是 fork 子进程，没有 env 透传问题（codemoss bug 这类问题不存在）
2. **agent 配置直写具体模型**：`model: "provider/model-id"`，无别名、无枚举限制、无物化
3. **天然跨供应商**：每个 agent 可指向不同 provider（规划用 Anthropic、实施用 Zen、总结用本地模型）
4. **variants**：同一模型的不同推理档位（如 `reasoningEffort: high/low`）可命名切换

### 4.1 Concord 概念 → OpenCode 映射表

| Concord（Claude Code） | OpenCode | 迁移说明 |
|---|---|---|
| `agents/planner-reviewer.md`（model: opus） | `agent.planner-reviewer`，`model: "anthropic/claude-opus-4-5"` | prompt 正文原样平移 |
| `agents/implementer.md`（model: sonnet） | `agent.implementer`，`model: "openai/gpt-5.1-codex"` | 甚至可换供应商 |
| `agents/code-reviewer.md`（model: opus） | `agent.code-reviewer`，`model: "anthropic/claude-opus-4-5"` | **可与 planner 解耦**，用不同模型 |
| `agents/summarizer.md`（model: haiku） | `agent.summarizer`，`model: "ollama/qwen3:14b"` | 轻量任务可挂本地模型，零成本 |
| `permissionMode: acceptEdits` | `permission: { edit: "allow", bash: "allow" }` | 语义等价 |
| `permissionMode: plan` | `permission: { edit: "deny", bash: "deny" }` | 用权限 deny 实现只读 |
| `tools: Read, Grep, ...` | `permission` 按工具粒度 allow/deny | opencode 的 tools 字段已废弃，走 permission |
| `maxTurns: 30` | `steps: 30` | 字段改名 |
| `skills: test-driven-development` | prompt 内引用 + opencode skills 目录 | opencode 也有 skill 机制（`.opencode/skills/`），superpowers 官方已提供 `.opencode/` 适配（见 `superpowers-main/.opencode/`） |
| `commands/concord.md` | `.opencode/commands/concord.md` | opencode 命令支持 `template` + `agent` + `model` 字段——**命令本身可以钉住用哪个 agent 和模型** |
| triage / project-init 等 skill | 同名平移 | 纯 prompt 层，与客户端无关 |
| `state.md` + `docs/concord/` 文档体系 | **原样保留** | 文件驱动，天然跨客户端 |
| ccswitch 三档 + apply 物化 | **整层删除** | 由 `opencode.json` 的 4 行 `model` 取代 |

### 4.2 迁移后的 opencode.json（可直接使用的骨架）

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  // 主会话默认模型（编排层）
  "model": "anthropic/claude-sonnet-4-5",
  // 轻量任务（标题生成等）
  "small_model": "anthropic/claude-haiku-4-5",

  "agent": {
    "planner-reviewer": {
      "description": "需求规划与方案审核（对应原 opus 档）",
      "mode": "primary",
      "model": "anthropic/claude-opus-4-5",   // ← 具体模型，直写
      "steps": 30,
      "permission": {
        "edit": "allow",     // 对应 acceptEdits（写文档）
        "bash": "ask"
      }
    },
    "implementer": {
      "description": "按 tasks.md 实施代码变更（TDD）",
      "mode": "primary",
      "model": "openai/gpt-5.1-codex",        // ← 可以是另一个供应商
      "steps": 50,
      "permission": {
        "edit": "allow",
        "bash": "allow"
      }
    },
    "code-reviewer": {
      "description": "代码审查，只读",
      "mode": "subagent",
      "model": "anthropic/claude-opus-4-5",   // ← 与 planner 解耦，想换成 gemini 也行
      "permission": {
        "edit": "deny",
        "bash": "deny"
      }
    },
    "summarizer": {
      "description": "阶段总结（增量记忆）",
      "mode": "subagent",
      "model": "anthropic/claude-haiku-4-5",  // ← 或挂本地 ollama 模型，免费
      "permission": {
        "edit": "allow",
        "bash": "deny"
      }
    }
  }
}
```

工作流中的模型切换体验：

| 阶段 | 操作 | 实际模型 |
|---|---|---|
| 规划/审核 | Tab 切到 `planner-reviewer` | claude-opus-4-5 |
| 实施 | Tab 切到 `implementer` | gpt-5.1-codex |
| 审查 | 主 agent 自动调 `@code-reviewer` | claude-opus-4-5（或你配的任何模型） |
| 总结 | `@summarizer` | claude-haiku-4-5（或本地模型） |

**换模型 = 改 4 行配置。没有 ccswitch、没有 env、没有物化、没有指纹自检、没有 503。**

### 4.3 迁移注意点（诚实清单）

1. **prompt 正文 90% 可平移**：4 个 agent 的系统提示词、triage 判定规则、workflow-guide、confirm-words、review-standards 都是纯文本，与客户端无关。
2. **superpowers 官方已带 opencode 适配**：`superpowers-main/.opencode/` 目录就是为 opencode 准备的，TDD/调试/审查技能可直接用。
3. **命令层要重写 frontmatter**：opencode 命令是 `template + agent + model` 结构，`concord.md` 的编排逻辑要嵌进 template 里（正文基本可搬）。
4. **决策点停顿的保障机制变了**：Claude Code 靠 `permissionMode: plan` 强制停顿；opencode 靠 agent 权限 `edit: deny` + Tab 切换 primary agent，语义接近，但 DP2/DP3 的"硬停顿"体验需要实测微调。
5. **`AskUserQuestion` / 选项框交互**：concord.md 里大量使用的交互方式在 opencode 有对应的 `question` 工具，能力等价。
6. **需要实测验证的点**：opencode 的 `skill` 工具与 Concord 的 `skills:` 预载字段语义不同（opencode 是按需调用，不是预载），implementer 预载 TDD 技能这个设计要在 opencode 里改成 prompt 引用。
7. **可以双轨运行**：Concord 的 `state.md` / `docs/concord/` 体系是文件驱动的，同一项目可以既装 Claude Code 版又装 OpenCode 版，状态文件共享。

## 5. 决策建议

| 你的情况 | 建议 |
|---|---|
| 供应商固定、模型常年不换、CC GUI 用惯了 | 维持现状（方案 D），物化层已经能工作 |
| 想让 summarizer 之类轻量角色走免费/本地模型，但不换客户端 | 上 **claude-code-router**（方案 A）， background 场景挂本地模型 |
| 想要真正的"按角色路由"且留在 Claude Code | 自写 proxy（方案 C），200 行代码 |
| **愿意评估新客户端，想一劳永逸删掉路由层** | **迁 OpenCode**（第 4 节），4 行 model 配置替代整个物化体系，还白赚跨供应商能力 |
| 长期 | Concord 的核心资产是**方法论**（契约桥接、决策点、分级路由、可追溯元数据），这些与客户端无关。建议把插件架构往"核心方法论 + 客户端适配层"方向演进，Claude Code 和 OpenCode 各出一层薄适配 |

---

> 相关文档：`../planning/配置与测试实操指南.md`（ccswitch 现行配法）、`../../concord/docs/model-mapping.md`（物化方案根因分析）
