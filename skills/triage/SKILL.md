---
name: triage
description: 需求分级判定。收到开发需求时使用，按影响范围判定 S/M/L/XL 级别，决定走哪条工作流路径。主 agent 收到需求后首先加载本 skill。
---

# 需求分级判定 skill

## 触发条件
收到任何开发需求时，主 agent 首先加载本 skill 做分级判定，再决定委派哪个 agent、走哪条流程。

## 判定规则
按以下顺序判断（满足任一即归入对应级别，取最高级别）：

### XL（架构级）
- 涉及核心架构调整
- 改动公共接口（被 3+ 模块依赖）
- 大范围重构（影响 10+ 文件）
→ 完整流程 + 多轮迭代 + 强制阶段总结

### L（跨模块）
- 跨模块功能或新增模块
- 影响 6-10 个文件
- 新增对外接口
→ 完整流程（4 决策点 DP1-DP4 + 双审核）

### M（单模块功能）
- 单个功能点或中等 bug
- 影响 2-5 个文件，限定在单模块内
- 不改对外接口
→ 轻量流程：DP1 需求确认 → planner-reviewer(规划) → implementer → code-reviewer

### S（小改动）
- typo、单行修复、配置微调
- 影响 ≤1 个文件，无接口变更
→ 最轻：implementer → code-reviewer → 完成

## 判定步骤
0. **开工前模型自检（codemoss 环境）**
   - 若 `~/.codemoss/config.json`存在（codemoss/cc switch 环境）：
     - 读 `claude.current` 与该 provider 的 `ANTHROPIC_DEFAULT_OPUS/SONNET/HAIKU_MODEL`。
     - 读指纹 `~/.claude/.concord-model-sync.json`。
     - **一致**（providerId 与三档都相同）→ 跳过，不重写。
     - **不一致**（切了 provider，或首次无指纹）→ 重跑模型物化：
       用 Edit 把 `~/.claude/agents/` 下 4 个 agent 的 `model:` 改成当前 provider 的具体名（planner/code-reviewer→opus 档、implementer→sonnet 档、summarizer→haiku 档），并重写指纹文件。
       改完提示用户重启 CC GUI（若当前会话已加载旧 agent）。
   - 若 `~/.codemoss/config.json` 不存在（官方 CLI）→ 跳过，别名经 env 已正常解析。
   - 目的：切 provider 后自动把模型刷对，避免 subagent 仍请求旧模型致 503。
1. **生成 GUID 与 seq（**新需求**架构）**
   - **生成 GUID**（真实身份，绝对唯一，工具生成）：
     - 按优先级探测命令，第一个成功即用：
       1. `node -e "console.log(crypto.randomUUID())"`（CC GUI 必可用）
       2. `powershell -NoProfile -Command "[guid]::NewGuid().ToString()"`（Windows 兼容）
       3. AI 兜底（`ai-<date +%s%N 后 13 位>`，仅极端环境）
     - 验证输出符合 `^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`
   - **分配 seq**（4 位展示序号，**预防式避让重号**）：
     - 扫 `docs/concord/` 下所有 `NNNN-*` 目录
     - 取**第一个未使用**的 seq（不是 max+1，是找空位）
     - 例：现有 `0000`, `0001`, `0003` → 下一个用 `0002`（不是 `0004`）
   - **提取需求名**（4-8 字短关键字）：
     - 读用户在**本需求首次输入**的真实需求描述
     - 用 LLM 提取 4-8 字关键字（如"为图片加个水印功能" → "水印功能"）
     - fallback：用需求文档标题 / "未命名需求"占位
     - 让你确认/修改（选项框）
   - **写 state.md 新条目**：
     ```yaml
     - guid: <生成>
       seq: <分配>
       name: <提取>
       tier: <本步骤判定>
       phase: 需求确认
       started_at: <当前 ISO 时间>
       last_updated: <同上>
     ```
   - **建需求文件夹**：`docs/concord/<seq>-<name>/`（5 个子目录按需创建）
2. 读需求描述
3. 用 Grep/Glob 扫描可能涉及的文件和模块（看 import/依赖关系）
4. 估算影响范围：文件数、是否跨模块、是否动对外接口
5. 给出级别 + 理由，例如："判定为 L 级，因为涉及 auth 和 pdf 两个模块，影响 7 个文件"
6. 告知用户将走的流程路径（用到的决策点和 agent）
7. 用户无异议 → 按级别委派对应 agent

## 委派对应关系
- S → implementer → code-reviewer
- M → planner-reviewer(规划) → implementer → code-reviewer
- L/XL → planner-reviewer(规划+审核) → [DP2终审] → planner-reviewer(实施方案+审核) → [DP3确认] → implementer(含DP4批次) → code-reviewer → summarizer

## 注意
- 判定靠主 agent 自动，不强制用户确认（跑两周若频繁判错再加确认环节）
- 边界模糊时取较高级别（保守，宁重勿轻）
- 判定结果保留在本次会话上下文，供后续 agent 参考
- S 级可跳过 DP1 需求确认（改 typo 不需要确认理解）
