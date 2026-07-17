# Concord 模型映射方案（设计文档）

> 本文记录「为什么 Concord 的 agent 必须支持分档模型」「为什么在 codemoss/CC GUI 下要走 apply 物化」「改了什么、怎么改」。
> 改动尚未实施，本文供确认。确认后按文末「改动清单」执行。
>
> 状态：设计稿（待用户确认）
> 适用版本：Concord 0.3.x

---

## 1. 问题：subagent 在 CC GUI 下请求了错误的模型

### 1.1 症状

用户在 CC GUI（codemoss 封装的 Claude Code）下跑 Concord 工作流，subagent 实际发出的 API 请求模型是 `claude-opus-4-8`，而不是 cc switch 配置的 `gpt-5.5`，网关（geekspace.cloud）返回 503：`No available channel for model claude-opus-4-8`。

### 1.2 根因（已实测确认）

1. Concord 的 agent 文件 frontmatter 写的是档位别名 `model: opus / sonnet / haiku`，依赖 Claude Code 用环境变量 `ANTHROPIC_DEFAULT_OPUS_MODEL` 等把别名解析成具体模型。
2. **codemoss 在拉起 subagent（claude.exe 子进程）时，没有把 `settings.json` 里的这几个 env 透传进去**（主会话路径透传了，subagent 路径没透传）。
3. 别名拿不到覆盖值，回退到 `claude.exe` 二进制里 **`opus` 别名的硬编码默认 `claude-opus-4-8`**（该字符串在二进制内出现 71 次，是 Anthropic 官方 opus 默认 id）。
4. 网关不认识 `claude-opus-4-8` → 503。

**这是 codemoss 封装层的 bug，不是 Concord 配置错误**（cc switch 的 `settings.json` 写得完全正确）。

### 1.3 关键实测证据

用 3 个一次性 probe agent 在 CC GUI 下验证（`model-probe*` 测试后已删除）：

| # | 探针 frontmatter | 结果 | 结论 |
|---|---|---|---|
| 1 | `model: inherit` | ✅ PROBE-OK（用了主会话 gpt-5.5） | `inherit` 在 codemoss 下可用 → 可作安全网 |
| 2 | `model: gpt-5.5`（具体名） | ✅ PROBE-OK | **frontmatter 写具体名能绕过 alias 解析 bug** |
| 3 | `model: opus` + 主 agent 用 Task 工具传 `model: "gpt-5.5"` | ❌ 主 agent 拒绝执行 | Agent 工具的 `model` 参数是**枚举** `{opus,sonnet,haiku,fable}`，**不接受任何具体模型名** → per-invocation 注入具体名这条路被 Claude Code 客户端 schema 堵死 |

### 1.4 结论

- ❌ 走别名 + 依赖 env 解析 → codemoss 下 subagent 崩。
- ❌ per-invocation 注入具体名 → 客户端枚举限制，做不到。
- ✅ **frontmatter 直接写具体模型名** → codemoss 下 subagent 正常（claude.exe 必读 agent 文件才能 spawn，读到具体名直接用，不查 env）。
- 唯一可行路径：把具体模型名物化进 agent 文件的 `model:` 字段。

---

## 2. 设计目标

| # | 目标 | 说明 |
|---|---|---|
| G1 | **分档（核心）** | 每个 agent 用不同模型（规划/审查用强、总结用弱），这是 Concord 的卖点 |
| G2 | 切 provider 不挂 | 在 cc switch 切到 kimi/DeepSeek 等后，agent 不应继续请求旧 provider 的模型名 |
| G3 | 可分享 | Concord 源码（`concord/agents/*`）进 git，给别人用；**源码里不能写死 `gpt-5.5`** 这类私有网关模型名 |
| G4 | codemoss bug 免疫 | subagent 不依赖 env 别名解析 |
| G5 | 不慢 | apply 不应每次对话都跑、不应每次都重写 |

---

## 3. 方案：映射层为源 + apply 物化 + 三触发点

### 3.1 三层职责

| 层 | 位置 | 角色 | 是否进 git |
|---|---|---|---|
| **源（别名）** | `concord/agents/*.md` 的 `model: opus/sonnet/haiku` | 可分享、稳定档位标记 | ✅ 进（分享给别人） |
| **映射（单一可信源）** | `~/.claude/concord-models.jsonc` | 每个 agent → 该 provider 下的具体模型名 | ❌ 不进（含私有模型名） |
| **部署态（派生产物）** | `~/.claude/agents/*.md` 的 `model: gpt-5.5` 等 | apply 写出，Claude Code 实际读取 | ❌ 不进（本机产物） |

> 概念上仍是「映射层」架构（用户原始设想）：源是别名、映射文件是单一可信源、agent 文件只是 apply 的物化产物，用户日常只维护映射文件。只是为绕开 codemoss bug，产物必须落到 agent 文件里——这是唯一代价。

### 3.2 apply 逻辑（核心命令 `/concord-model`）

```
读取 ~/.codemoss/config.json:
  current = claude.current                      # 激活的 provider id
  env = providers[current].settingsConfig.env   # 该 provider 的 env

交叉校验 ~/.claude/settings.json 的 codemossProviderId / env:
  不一致 → 报警并停下，不盲目写

映射（以 geek 为例）:
  opus   → env.ANTHROPIC_DEFAULT_OPUS_MODEL     # gpt-5.5
  sonnet → env.ANTHROPIC_DEFAULT_SONNET_MODEL   # gpt-5.5
  haiku  → env.ANTHROPIC_DEFAULT_HAIKU_MODEL     # gpt-5.4-mini

按源 agent 的档位，把具体名写入部署态 agent 的 model: 字段
  planner-reviewer(opus)   → gpt-5.5
  implementer(sonnet)      → gpt-5.5
  code-reviewer(opus)      → gpt-5.5
  summarizer(haiku)        → gpt-5.4-mini

写指纹 ~/.claude/.concord-model-sync.json:
  { providerId, opus, sonnet, haiku }  # 用于check-if-stale
```

### 3.3 三触发点（满足 G5 不慢 + 防首次坏）

| 触发点 | 时机 | 行为 |
|---|---|---|
| **安装/同步末尾** | 跑 `scripts/install.sh` 或手动同步后 | 自动 apply 一次 → 首次即用具体名，不挂 |
| **triage 开工自检** | 每次工作流 triage 派发 agent 前 | 读当前 provider → 与指纹比对 → **相同则跳过（毫秒级）；不同才重写** |
| **手动** | 用户随时 `/concord-model apply` | 立即重刷（切 provider 后想立刻生效时用） |

指纹比对保证未切 provider 时零重写开销。

### 3.4 安全网

- agent 文件临时是别名（apply 漏跑/映射坏）时，可用 `model: inherit` 兜底：subagent 退回主会话模型（gpt-5.5，能用），**降级不报错**。
- **删除 `CLAUDE_CODE_SUBAGENT_MODEL`**：该 env 一旦被客户端读取，会把所有 subagent 压成同一模型，**直接抹掉分档（G1）**。当前虽被 codemoss 无视，但留着是定时炸弹，从 `settings.json` env 移除。

---

## 4. 兼容性分析（重点：换客户端会不会坏）

> 用户最关心的问题：**CC GUI 测 OK，用其他插件或 Claude CLI 会有问题吗？**

### 4.1 核心结论

**apply 物化出的具体模型名（如 `gpt-5.5`）只对「当前 provider 的网关」有效。换一个不认识该名的客户端/provider 就会错。** 因此：

- 源码 `concord/agents/*.md` **永远保持别名**（不写死具体名）→ 这是可分享、跨客户端安全的基础。
- apply 是 **codemoss/CC GUI 特有的 workaround**，**不作为默认写死进共享源码、也不对官方 CLI 用户强制**。

### 4.2 分客户端行为

| 客户端 | 行为 | 是否 apply | 结果 |
|---|---|---|---|
| **CC GUI / codemoss（不传 env 给 subagent）** | subagent 走别名会回退 `claude-opus-4-8` 崩 | ✅ 必须 apply | 写具体名 → 正常（已实测 OK） |
| **官方 Claude Code CLI + 真 Anthropic API** | env 正常传给 subagent，别名 `opus` 解析成真 `claude-opus-4-*` | ❌ 不 apply | 保持别名即可；若误 apply 出 `gpt-5.5`，真 Anthropic 不认识会报错 |
| **官方 CLI + 兼容网关** | 用户在自己 env 配 `ANTHROPIC_DEFAULT_OPUS_MODEL` 等 | ❌ 不 apply | 别名 + 用户 env 即可，apply 反而可能覆盖成错的 |
| **其他 CC 封装插件（如 CodeBuddy 等）** | 取决于该封装是否把 env 透传给 subagent（行为未知） | 视检测而定 | 提供检测：若 subagent 报 `claude-opus-4-8`，则走 apply |

### 4.3 分享给别人

Concord 源码（别名版）给别人后：
- 用官方 CLI → 开箱即用（别名 + 自己 env）。
- 用 codemoss 类封装 → 跑一次 `/concord-model apply`（命令会读他的 cc switch provider）即用。
- **没有任何写死的具体模型名进 git**，不会泄露你的私有网关模型。

### 4.4 自动判定是否 apply

`/concord-model apply` 与 `install.sh` 末尾的检测逻辑：

```
若 ~/.codemoss/config.json 存在（即 codemoss/cc switch 环境）→ apply
否则（官方 CLI）→ 跳过 apply，提示用户：别名需自行配置 ANTHROPIC_DEFAULT_*_MODEL
```

这样一套 Concord，官方 CLI 与 CC GUI 都能用，互不干扰。

---

## 5. 改动清单（待确认后实施）

| # | 文件 | 改动 | 同步 ~/.claude/ |
|---|---|---|---|
| 1 | `commands/concord-model.md`（新增） | `/concord-model apply` 命令：读 cc switch provider → 翻译 → 物化部署态 agent → 写指纹 | 是（cp 到 commands/） |
| 2 | `references/model-mapping.md`（新增） | 运行时参考：当前映射状态、如何 apply、兼容性边界 | 是（cp 到 references/） |
| 3 | `scripts/install.sh` | 末尾串一次 apply（带 codemoss 环境检测） | 是（脚本本身在仓库，运行时执行） |
| 4 | `skills/triage/SKILL.md` | 开工前 check-if-stale 自检（读 provider 比对指纹，决定是否重写） | 是 |
| 5 | `README.md` | 命令表加 `/concord-model`；目录树加 `docs/`；新增「模型映射与兼容性」一节 | 是 |
| 6 | `settings.json`（全局 `~/.claude/`） | 移除 `CLAUDE_CODE_SUBAGENT_MODEL`（杀分档雷） | 仅本机，不入仓库 |
| 7 | `.gitignore` | 加 `concord-models.jsonc`（映射含私有模型名，不进仓库） | — |
| 8 | 源码 `concord/agents/*.md` | **保持别名不变**（opus/sonnet/haiku），这是可分享基础 | 是（cp） |

> 注：映射文件 `concord-models.jsonc` 只在用户本机由 apply 生成/维护，不进仓库；仓库提供 `references/model-mapping.md` 说明其格式与默认值。

---

## 6. 已实测验证的事实（确保方案可靠）

- ✅ `model: gpt-5.5` 写进 agent frontmatter → CC GUI 下 subagent 用 gpt-5.5（切档可见，geek 数据看板有 gpt-5.4/gpt-5.4-mini 记录）。
- ✅ `model: inherit` 在 CC GUI 下可用（安全网成立）。
- ✅ 切档（planner=gpt-5.5 / implementer=gpt-5.4-openai-compact / summarizer=gpt-5.4-mini）在网关日志中可区分。
- ❌ Agent 工具 `model` 参数枚举限制 → per-invocation 注入不可行（已排除此路）。
- ❌ codemoss 不传 env 给 subagent → 别名方案在 CC GUI 下不可行（已排除此路）。

---

## 7. 待用户确认的点

1. 方案整体（映射层为源 + apply 物化 + 三触发点）是否认可？
2. 兼容性判定（codemoss 环境才 apply，官方 CLI 跳过）是否认可？
3. 分档默认映射是否就用当前 geek 的实测值：
   - planner-reviewer / code-reviewer → `gpt-5.5`（opus 档）
   - implementer → `gpt-5.5`（sonnet 档，或你想用 `gpt-5.4-openai-compact`）
   - summarizer → `gpt-5.4-mini`（haiku 档）
4. 确认后我按第 5 节清单实施，并同步 `~/.claude/`、给 commit message（不经你确认不提交）。
