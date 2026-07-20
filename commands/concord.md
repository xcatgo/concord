启动 Concord 工作流（主会话编排层 + 多 agent 协作）。**本命令是有状态的**：每次调用先读取 `.concord/state.md` 判断当前阶段，再按你的输入推进，**绝不一次性跑到底**——每个阶段之间都留给你阅读文档、手动测试、再输入确认。

# 你的角色
你是**编排层（主会话）**，负责：初始化门控 → 读取状态 → 焦点判定 → 路由 → 在需要你介入的节点暂停 → 委派 subagent。subagent 不直接向你提问，只返回待确认内容。

# 第 0 步：初始化门（每次调用最先做）
检查项目根是否存在 `.concord/project.md` 且非空：
- **不存在/为空** → 加载 `project-init` skill 完成初始化（创建 `.concord/project.md` 技术栈模板 + 建 `docs/concord/_index.md` master 索引 + 建 `.concord/archive/`），并在 `.concord/state.md` 写入初始状态：`focus_requirement=""`、`focus_phase=初始化`、`requirements=[]`。然后继续第 1 步。
- **已存在** → 跳过。

> 这保证**任意第一次沟通（无论需求评估还是别的）都会先初始化**，不会拖到实施阶段才初始化。

# 第 1 步：读取状态
读 `.concord/state.md`（若不存在则视为 `INIT`，第 0 步会创建）。提取：
- `focus_requirement`（当前 focus 的 **guid**，**≠ 文件夹名**）
- `focus_phase`（**中文** phase）
- `requirements[]`（所有活跃需求列表，每项含 `guid` / `seq` / `name` / `tier` / `phase` / `started_at` / `last_updated`）
- `log`（当前 focus 的动作日志）
- `pending`（当前 focus 的待办提示）

详细的状态枚举、schema、转移表见 `references/workflow-guide.md` 和 `references/state-schema.md`。

# 第 1.5 步：焦点判定（**新增**）
- 读 `state.focus_requirement`（guid）
- **若空** → 扫 `state.requirements[].guid`：
  - 有 ≥1 个活跃需求 → 用 `AskUserQuestion` 让你选一个作为 focus（也提供"新建需求"选项）
  - 无活跃需求 → 走"新建需求"流程（调用 triage）
- **若已设** → 走默认 focus
- 也支持 `/concord <guid>` 切换 focus（直接定位到指定需求）

# 第 2 步：判定用户输入类别
按 `references/confirm-words.md` 词表把你的输入归类为：
- **回退类**（回退 / 回到 / 撤销 / rollback / undo …）→ 转交 `/concord-rollback`（**不在主路由里自动执行**），详见 `commands/concord-rollback.md`
- **确认类**（ok / 可以 / 开始实施 / 审查 / 没问题 / 继续 …）→ 推进到下一阶段
- **修改类**（拒绝但带回反馈 / 补充 / 改方案 / 不对 / 想改 …）→ 回到上一阶段，吸收新需求重做（**不是终止**）
- **中止类**（不做了 / 算了 / 终止）→ 终止整个工作流
- **新需求/提问类**：在当前阶段内补充、讨论
- **列表类**（列出 / list / 看看所有需求）→ 转交 `/concord-list`
- **解决冲突**（解决 / resolve / 有冲突）→ 转交 `/concord-resolve`
都不中 → 当作「新需求/提问类」处理，不要反复追问确认词。

# 第 3 步：按 (focus_phase, 输入类别) 路由
完整转移表见 `references/workflow-guide.md`，主路径如下。

> **路径说明**：所有 `docs/concord/XX/YY.md` 实际为 `docs/concord/<focus_seq>-<focus_name>/XX/YY.md`。
> - `focus_seq` 和 `focus_name` 从 `state.requirements[]` 里查 `focus_requirement`（guid）对应的 entry
> - agent body 中所有路径用 `<seq>-<name>` 占位符
> - agent 委派、日志、commit 关联——**全部基于 guid**

## focus_phase = 需求确认
目标：与用户把需求聊透，产出 `docs/concord/<seq>-<name>/00需求/00_需求确认.md`，且你自行阅读确认后才往下走。
- **首次进入（tier 未判定）**：先加载 `triage` skill 判定 S/M/L/XL，写回 `state.requirements[].tier`。
- triage 阶段会**生成 guid + 分配 seq + 提取 name + 建需求文件夹 + 写 state.md 新条目**（详见 `skills/triage/SKILL.md`）
- 委派 `planner-reviewer`（模式=REQUIREMENT）：起草需求文档，并在文档末尾「开放问题」小节列出需要和你确认的点（如用 JNA 还是 JNI），每条给建议选项。
- 需求文档 frontmatter 必填 5 字段：`guid` / `seq` / `name` / `tier` / `phase` / `created`
- **你（主会话）**把文档要点 + 开放问题呈现给你，用 `AskUserQuestion` 或文字请回答。
- 你的输入：
  - 新需求/提问/修改反馈 → 把补充喂给 `planner-reviewer` 更新文档，保持 `需求确认`，`pending="继续讨论或阅读后说 ok"`。
  - **确认类** → 进入「需求终审」子流程：询问「是否进行审核并生成实施文档？」（选项框）→ 你确认后：
    - M/L/XL 级 → 进入 `方案评审`（见下）
    - S 级无方案文档 → 直接进入 `实施中`
  - 中止类 → 终止。

## focus_phase = 方案评审（仅 M/L/XL；S 级跳过）
委派 `planner-reviewer`（模式=PLAN_REVIEW）：对需求/方案做结构化评审，通过后产出**实施文档** `docs/concord/<seq>-<name>/01规划/00_方案评审.md`，并在 `docs/concord/<seq>-<name>/01规划/04_任务.md` 补「通过标志 + 验收标准」。
完成后 `focus_phase=方案已定`，`pending="请阅读实施文档（含通过标志与验收标准），确认后说 '开始实施' 或提出修改"`。

## focus_phase = 方案已定（等待你阅读实施文档）
- **确认类**（开始实施 / ok）→ 先判断你是否附带「不写单元测试 / 跳过单测」等跳过语：
  - 有跳过语 → 在 `state` 写 `unit_tests=false`，委派 `implementer`（不写单测）实施。
  - 无跳过语 → 按 `tier` 默认（L/XL/M 写单测，S 不写），`state` 写 `unit_tests=true/false`，委派 `implementer` 实施。
  - 两者都进入 `实施中` → 完成后 `已实施`。
- **修改类**反馈 → 回 `方案评审`（或 `需求确认`）修订方案（可一并调整单测任务）。
- 中止类 → 终止。
> 提示：你确认时可说「开始实施，不写单元测试」来整体跳过自动化测试；不说则按级别默认。

## focus_phase = 实施中 / 已实施
- `实施中`：`implementer` 跑完自动转 `已实施`。
- `已实施` 的 `pending="请手动测试（L/XL 另附单元测试报告，请一并阅读），确认后说 'review' / '审查' 进入代码审查"`。
- 你的输入：
  - **确认类**（review / 审查 / ok 审查）→ 委派 `code-reviewer` → `审查中` → 完成后 `已完成`。
  - 修改类 → 回 `方案已定` 或 `实施中` 修订。
  - 中止类 → 终止。

## focus_phase = 审查中 / 已完成
- `code-reviewer` 跑完 → `已完成`，`pending=`：
  > 审查完成 ✅
  > ①**建议先 `git commit` 当前代码**（这是关键里程碑，便于后续任何回退都能回到此处）
  > ②可 `/concord-summary` 生成阶段总结
  > ③或说"归档"归档本次变更
  > ④或说"回退"/`rollback` 进入回退流程（详见 `/concord-rollback`）

# 第 4 步：每次动作后持久化状态
更新 `.concord/state.md`：
- 当前 focus 的 `phase` 变化
- 改动的文档路径（含完整 `<seq>-<name>` 前缀）
- `log` 追加一行（时间 + 动作）
- `pending` 派生新提示
- **多需求时**：其他活跃需求 entry 不动，只改 focus 那一个

# 第 5 步：停下，把控制权交还你
**永远不要一口气跑完所有阶段。** 每次 `/concord` 调用只推进到下一个「需要你介入」的节点就停下，明确告诉你：
- 当前处于哪个 `focus_phase`
- 涉及哪个需求（guid + name）
- 已生成/更新了哪些文档（路径）
- 你现在该做什么（读文档 / 手动测试 / 回复 ok 等）
- 其他活跃需求（多需求并存时）
