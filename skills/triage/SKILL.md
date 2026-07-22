---
name: triage
description: 需求分级判定。收到开发需求时使用，按影响范围判定 S/M/L/XL 级别，决定走哪条工作流路径。主 agent 收到需求后首先加载本 skill。
---

# 需求分级判定 skill

## 触发条件
收到开发需求时，主 agent 可加载本 skill 做分级判定。调用方必须明确传入初始化语义：
- `new_requirement=true`：用户明确选择“新建需求”，允许初始化一次新需求。
- `new_requirement=false`：已有需求的补充、讨论、重新分级；只做影响范围判定，**禁止生成 GUID、seq 或新目录**。

> **禁止推断**：不能因为 `tier=未判定`、用户补充了一句话或重新进入对话，就推断成新需求。是否新建只由主路由显式决定。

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
→ 轻量流程：DP1 需求确认 → planner(规划) → plan-reviewer(审核) → implementer → code-reviewer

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
               用 Edit 把 `~/.claude/agents/` 下 5 个 agent 的 `model:` 改成当前 provider 的具体名（planner/code-reviewer→opus 档、plan-reviewer/implementer→sonnet 档、summarizer→haiku 档），并重写指纹文件。
       改完提示用户重启 CC GUI（若当前会话已加载旧 agent）。
   - 若 `~/.codemoss/config.json` 不存在（官方 CLI）→ 跳过，别名经 env 已正常解析。
   - 目的：切 provider 后自动把模型刷对，避免 subagent 仍请求旧模型致 503。
1. **新需求初始化门（严格幂等）**
   - 第一个动作必须读 `.concord/state.md`，检查 `focus_requirement` 和 `requirements[]`。
   - **已有需求**：若 `focus_requirement` 非空且能在 `requirements[].guid` 找到对应 entry：
     - 复用该 entry 的 `guid` / `seq` / `name`。
     - **禁止执行** Node、PowerShell、`date` 等 GUID 生成命令。
     - **禁止创建**新需求目录或追加新的 requirements entry。
     - 直接进入第 2 步做需求分级。
   - **不是显式新建**：若调用方未传 `new_requirement=true`，即使 focus 为空，也不得生成 GUID；返回主路由让用户选择已有需求或“新建需求”。
   - **只有显式新建且不存在 entry**：`new_requirement=true` 且当前没有对应 entry 时，才执行以下初始化；一个需求只允许执行一次：
     1. **提取并确认需求名**：
        - **保留用户输入语言**：从本需求首次输入提取短关键字，**语言随用户输入**——中文输入用中文（如"统一签名"），英文输入用英文 kebab-case（如 `unified-signature`）。fallback 为"未命名需求"。
        - **语言判定规则**：
          - 输入含中文字符（Unicode 范围 U+4E00–U+9FFF）→ 中文命名（4–8 个汉字，可含数字/英文词如"统一签名Java"）
          - 纯 ASCII 输入 → 英文 kebab-case（4–8 词，全小写、连字符分隔）
          - 中英混合 → 以主导语言为准（汉字数 ≥ 英文词数 → 中文；否则英文）
        - **让用户确认/修改**：生成后展示 `需求名: <name>` 让用户确认或指定别的名字，再继续后续步骤。
     2. **分配 seq（严格递增，从 0000 开始）**：
        ```python
         def alloc_seq():
            # 严格正则：只匹配 \d{4}_ 格式（4 位数字 + 下划线），非此格式的目录不计入 used
            used = scan_used_seqs()  # 扫 docs/concord/ 下所有 NNNN_* 的 4 位数字
            if not used:
                return "0000"          # 首次跑必须是 0000
            return f"{max(used) + 1:04d}"  # 否则 max + 1（严格递增，不补 gap）
        ```
        - **首次**：`docs/concord/` 下无任何 `NNNN_*` 目录 → seq = `0000`
        - **后续**：seq = `max(已用) + 1`，4 位 0-pad 格式化（如 `0000`、`0001`、`0002`...）
        - **不补中间 gap**：已用 `[0000, 0002]` → 新需求 = `0003`（不补 `0001`）
        - **seq 不唯一**——以 `guid` 为真实身份，seq 只是展示序号，冲突由 `/concord-resolve` 处理
     3. **生成完整 UUID v4**：
        - 优先：`node -e "console.log(require('crypto').randomUUID())"`。
        - Windows fallback：`powershell -NoProfile -Command "[guid]::NewGuid().ToString()"`。
        - 验证必须符合 UUID v4：`^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`（不区分大小写）。
        - 两个命令都不可用时：**停止并向用户报告**，不得由 AI 自造 GUID，也不得用时间戳伪装 UUID。
     4. **立即持久化**：在执行任何后续分析前，一次性完成：
        - 向 `requirements[]` 追加唯一 entry（`tier: 未判定`、`phase: 需求确认`）。
        - 将 `focus_requirement` 设为新 UUID，将 `focus_phase` 设为 `需求确认`。
         - 创建 `docs/concord/<seq>_<name>/`（临时目录，不含 tier——tier 尚未判定）。
        - 更新 `docs/concord/CONCORD.md` 需求索引节（追加一行：seq / name / tier / phase / guid）。
        - **创建需求元数据文档 `docs/concord/<seq>_<name>/<name>.md`**：
          - 按 `references/requirement-doc-template.md` 模板填充
          - frontmatter 必填：guid / seq / name / tier=未判定 / phase=需求确认 / created_at / last_updated
          - 章节：来源 / 当前状态 / 阶段流转历史（首行） / 关联文档 / [Git/决策/待办留空]
      5. **写后校验**：重新读取 `.concord/state.md`，确认新 UUID 只出现一次。若后续重试，再次命中"已有需求"分支，绝不重复生成。
      6. **元数据文档强校验**（必须执行）：读取 `docs/concord/<seq>_<name>/<name>.md`，若不存在 → 按 `references/requirement-doc-template.md` 模板立即创建。**此步骤不得跳过**——元数据文档是需求的单一可信源。
   - **时间字段规则**：`started_at` / `last_updated` 优先使用主会话上下文已经提供的当前时间；不得为这两个元数据字段单独执行 Node、PowerShell 或 `date`。若宿主只提供当前日期，则记录日期，不为了补分钟触发 shell 命令。
2. 读需求描述
3. 用 Grep/Glob 扫描可能涉及的文件和模块（看 import/依赖关系）
4. 估算影响范围：文件数、是否跨模块、是否动对外接口
 5. 给出级别 + 理由，例如："判定为 L 级，因为涉及 auth 和 pdf 两个模块，影响 7 个文件"
 5.5. **目录重命名**：tier 判定后，将 `docs/concord/<seq>_<name>/` 重命名为 `docs/concord/<seq>_<name>_<tier>/`（如 `0000_水印功能/` → `0000_水印功能_L/`）。同步更新 `state.md`、`CONCORD.md#需求索引` 中的目录引用。
 6. 告知用户将走的流程路径（用到的决策点和 agent）
7. 用户无异议 → 按级别委派对应 agent

## 委派对应关系
- S → implementer → code-reviewer
- M → planner(规划) → plan-reviewer(审核) → implementer → code-reviewer
- L/XL → planner(规划) → plan-reviewer(审核) → [DP2终审] → plan-reviewer(实施方案) → [DP3确认] → implementer(含DP4批次) → code-reviewer → summarizer

## 注意
- 判定靠主 agent 自动，不强制用户确认（跑两周若频繁判错再加确认环节）
- 边界模糊时取较高级别（保守，宁重勿轻）
- 判定结果保留在本次会话上下文，供后续 agent 参考
- S 级可跳过 DP1 需求确认（改 typo 不需要确认理解）
