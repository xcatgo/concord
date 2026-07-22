# Concord 工作流指南

> [TOC]

## 核心模型：有状态、非连续
Concord 不是一次性流水线。每次 `/concord` 调用都是一次「状态路由」：读取 `.concord/state.md` → 按当前阶段（phase）与你的输入推进 → 在下一个需要你介入的节点停下。
- 每个阶段之间都留给你：**阅读生成的文档、手动测试、再输入确认**（如 `ok` / `开始实施` / `review`）。
- 状态持久化到 `.concord/state.md`，可跨会话/重启恢复。
- **v0.4.0+ 详细状态在 `docs/concord/<seq>_<name>_<tier>/<name>.md`**（每个需求独立元数据文档，单一可信源）。state.md 只做路由。

## 目录结构（v0.4.0+）

```
项目根/
├── .concord/                              ← 【隐藏】运行时状态（不进版本库）
│   ├── state.md                           ← 路由（focus + requirements 最小索引）
│   ├── project.md                         ← 项目信息
│   ├── archive/                           ← 回退归档
│   ├── linked-projects.json                ← 个人级外部项目引用（JSON dict，可选覆盖）
└── docs/concord/                          ← 项目文档（进版本库）
    ├── CONCORD.md                          ← 项目级信息总览（项目信息/模型配置/外部项目引用/需求索引）
    ├── 0000_水印功能_M/
    │   ├── 水印功能.md                    ← 【元数据】该需求单一可信源
    │   ├── 00需求/
    │   ├── 01规划/
    │   ├── 02实施/
    │   ├── 03审查/
    │   └── 04总结/
    └── 0001_版本号参数_S/
        └── ...
```

## 对话优先模式（v0.4.0+ 默认）

**每个阶段都走"对话 → 写文档 → 确认下一阶段"三步**，不直接从上一个 agent 跳到下一个 agent。

### 三个子状态
每个 phase 内部有两种子状态：
- **对话中**（v0.4.0+ 默认）：主会话跟用户讨论，不委派 agent
- **阶段完成**：agent 已写完文档，等用户确认推进

### 触发词优先级
```
写文档触发词（写/沉淀/写吧/落档）  >  确认类（ok/开始）
直接写触发词（直接写/跳过讨论）     >  写文档触发词
修改类（不对/改一下）              >  写文档触发词（对话中改 ≠ 落档）
```

### 三步流程
1. **进入阶段** → 默认对话模式（`pending="对话模式：讨论 <X>，准备好说 '写' 让我落档"`）
2. **用户说"写"/"沉淀"** → 主会话委派 agent 写文档 → 写完进入"阶段完成"
3. **用户说"ok"** → 推进到下一阶段（重复步骤 1）

### Escape hatch
- 用户说"**直接写**"/"**跳过讨论**" → 跳过对话立即委派
- 用户说"**直接开始**"/"**直接实施**" → 跳过对话立即委派 implementer
- 状态机不区分"对话中" vs "阶段完成"作为独立 phase——用 `pending` 字段描述

### 不记录对话
- `state.md` **不**存对话历史
- 只记"结果"：阶段推进时间、文档路径、agent 委派
- 对话丢失后用户需重述关键决策——但这正是要避免的（用户先想清楚再说"写"）

### 适用范围
**所有阶段**默认走对话模式：
- 需求确认（讨论边界、影响模块）
- 方案评审（讨论可行性、风险）
- 方案已定（讨论实施细节、是否跳单测）
- 实施中（讨论实施计划、风险点——S 级也走）
- 审查中（讨论审查重点、范围）
- 总结（讨论总结范围、重点）

### 完整规范
详见 `commands/concord.md` 第 2-3 步、`references/confirm-words.md`「对话模式触发词」节。

## 初始化门（每次调用最先做）
`/concord` 第一步检查项目根 `.concord/project.md` 是否存在且非空：
- **否** → 自动 `project-init`（创建 `.concord/project.md` 技术栈模板 + 建 `docs/concord/` 文档树 + 建 `.concord/archive/`），并写初始状态 `phase=REQUIREMENT`、`tier=未判定`。
- **是** → 跳过。

> 保证**任意第一次沟通（无论需求评估还是别的）都会先初始化**，不会拖到实施阶段才初始化。

## 阶段（phase）与状态文件
`.concord/state.md` 结构：
```markdown
# Concord 状态
phase: REQUIREMENT        # INIT / REQUIREMENT / PLAN_REVIEW / PLAN_APPROVED / IMPLEMENTING / IMPLEMENTED / REVIEWING / DONE
tier: 未判定              # 未判定 / S / M / L / XL
change: 未创建            # 本次变更名（Concord 自管，无需外部 OpenSpec）
unit_tests: 按级别         # true(写单测) / false(用户选择跳过)；用户「开始实施」时可指定
pending: 请阅读需求文档，确认后说 ok
log:
  - 2026-07-16 14:10 初始化完成
```

### phase 枚举
| phase | 含义 | 等待用户做什么 |
|---|---|---|
| INIT | 无状态/未初始化 | （编排层自动初始化） |
| REQUIREMENT | 需求起草与讨论中 | 阅读需求文档、讨论开放问题、确认说 ok |
| PLAN_REVIEW | 审核与产出实施文档中（仅 M/L/XL） | （planner 运行中） |
| PLAN_APPROVED | 实施文档已就绪 | 阅读实施文档，确认说 开始实施（可加「不写单元测试」跳过） |
| IMPLEMENTING | implementer 运行中 | （自动转 IMPLEMENTED） |
| IMPLEMENTED | 实施完成 | 阅读测试报告 + 手动测试，确认说 review |
| REVIEWING | code-reviewer 运行中 | （自动转 DONE） |
| DONE | 审查完成 | 可 /concord-summary 或 归档 |

## 状态转移表
| 当前 phase | 用户输入类别 | 动作 | 新 phase | 待用户动作 |
|---|---|---|---|---|
| INIT（无 state） | 任意 | project-init → triage → 起草需求 | REQUIREMENT | 阅读需求文档，讨论/补充，确认说 ok |
| REQUIREMENT | 新需求/提问/修改 | planner 更新需求文档（可附开放问题） | REQUIREMENT | 继续讨论或确认 |
| REQUIREMENT | 确认（ok） | 询问是否审核生成实施文档 → 确认后 planner 审核产出实施文档【M/L/XL】；S 级直接实施 | PLAN_APPROVED / IMPLEMENTING(S) | 阅读实施文档，确认说 开始实施 |
| REQUIREMENT | 中止 | 终止 | — | — |
| PLAN_REVIEW | （planner 产出中） | 审核 + 产出实施文档（通过标志 + 验收标准） | PLAN_APPROVED | 阅读实施文档，确认说 开始实施 |
| PLAN_APPROVED | 确认（开始实施） | 按 state.unit_tests 决定 implementer 是否写单测 | IMPLEMENTING → IMPLEMENTED | 阅读（测试报告+）手动测试，确认说 review |
| PLAN_APPROVED | 修改 | 回 PLAN_REVIEW / REQUIREMENT 修订 | REQUIREMENT / PLAN_REVIEW | 修订后确认 |
| IMPLEMENTED | 确认（review） | code-reviewer 审查 | REVIEWING → DONE | 查看审查报告 |
| REVIEWING | 完成 | — | DONE | 可 /concord-summary 或 归档 |

> 输入类别（确认/修改/中止/新需求）由 `references/confirm-words.md` 词表判定；具体解释随 phase 不同而变化（同一句 `ok` 在 REQUIREMENT 表示"需求确认"，在 PLAN_APPROVED 表示"开始实施"）。

## 各级别路径（tier）
| 级别 | phase 路径 | 说明 |
|---|---|---|
| S | REQUIREMENT → IMPLEMENTING → IMPLEMENTED → REVIEWING → DONE | 无方案文档、无单测 |
| M | REQUIREMENT → PLAN_REVIEW → PLAN_APPROVED → IMPLEMENTING → IMPLEMENTED → REVIEWING → DONE | 实施顺带基础单测 |
| L | 完整路径 | 实施含独立单元测试 + DP4 批次确认 + 强制总结 |
| XL | 完整路径 + 多轮迭代 | 同 L，迭代更密 |

## 契约桥接机制
### 意图锁
- planner 在 `docs/concord/01规划/03_设计.md` 顶部写一行 `## 意图锁`
- 一句话锁定本次变更核心意图（例："为PDF添加水印，不改动签名流程"）
- implementer 执行前必读，偏离意图的"顺手改动"必须停下回报
- 防 scope creep（范围蔓延）

### 约束清单
- `docs/concord/01规划/04_任务.md` 每个任务有"硬约束"字段（性能/兼容性/安全）+ **通过标志** + **验收标准**
- implementer 完成每个任务后对照检查，不满足不算完成

## 文档归类（docs/concord/）
各阶段文档统一归类到项目根 `docs/concord/`，**阶段子目录名不带下划线**（如 `00需求`），**文档文件名带 `00_` 前缀便于排序**（如 `00_需求确认.md`）：

| 目录 | 内容 | 写入者 | 文件示例 |
|---|---|---|---|
| `00需求/` | 需求确认 + triage 分级 | planner | `00_需求确认.md` |
| `01规划/` | 方案评审 + 提案/设计/任务/意图锁 | planner(设计) + plan-reviewer(审核) | `00_方案评审.md`、`01_意图锁与硬约束.md`、`02_提案.md`、`03_设计.md`、`04_任务.md` |
| `02实施/` | 批次确认记录 + 单元测试报告 | implementer | `00_实施批次记录.md`、`01_单元测试报告.md` |
| `03审查/` | 代码审查结果 | code-reviewer | `00_YYYY-MM-DD_review.md` |
| `04总结/` | 阶段总结（增量） | summarizer | `00_YYYY-MM-DD_总结.md` |

> `02_提案.md` / `03_设计.md` / `04_任务.md` 由 Concord 自管，存放在 `docs/concord/01规划/`，不再使用外部 OpenSpec 的 `openspec/changes/<change>/` 结构。
> 项目根另有 `.concord/`（插件内部文件：`state.md` 状态机、`project.md` 技术栈、`archive/` 变更归档），为隐藏目录，不纳入上述文档树。
> 目录在 `project-init` 时创建；各 agent 首次写入也会自动建目录。

## 外部项目引用（linked-projects）
`/concord-link` 命令可注册本项目需要参考的外部项目（如共享静态库、工具库），写入 `docs/concord/CONCORD.md#外部项目引用`（项目级，团队共享）。
- 文件格式：项目级用 CONCORD.md 表格，个人级用 `.concord/linked-projects.json`（JSON dict，含绝对路径）。
- 路径为绝对路径，**仅存于本地 `.concord/linked-projects.json`，不提交远程**（隐私安全）。
- agent 在需要参考外部实现/接口时，先读 `docs/concord/CONCORD.md#外部项目引用` 拿到项目名，再结合 `linked-projects.json` 的路径映射直接读外部项目源码（永远指向磁盘最新版，不复制代码进本项目）。
- 注册：主会话跑 `/concord-link <项目名>`（自动搜索并让你确认）或 `/concord-link <绝对路径>`（直接校验加入）。

## 决策点说明（已并入状态机，不再独立阻塞）
原 DP1~DP4 现已是状态机中的 `pending` 动作：用户阅读文档后输入确认词才推进，自然形成门控。
| 原 DP | 对应 phase 边界 | 用户确认动作 |
|---|---|---|
| DP1 需求确认 | REQUIREMENT → PLAN_REVIEW | 说 ok |
| DP2 方案终审 | PLAN_REVIEW → PLAN_APPROVED | 阅读实施文档后说 开始实施 |
| DP3 确认实施 | PLAN_APPROVED → IMPLEMENTING | 说 开始实施 |
| DP4 批次确认 | IMPLEMENTING 内部（仅 L/XL） | 每批说 继续 |

## 角色与模型
| Agent | 角色 | 模型档 | 权限 |
|---|---|---|---|
| planner | 需求规划 | opus | 写文档(acceptEdits)，不写业务代码 |
| plan-reviewer | 方案审核 + 产出实施文档 | sonnet | 写文档(acceptEdits)，不写业务代码 |
| implementer | 实施（含按级别单测） | sonnet | 全工具，acceptEdits |
| code-reviewer | 审查 | opus | 只读+跑测试 |
| summarizer | 总结 | haiku | 只读+写文档 |

## 单元测试（按级别 + 用户可整体跳过）
- 规划阶段（PLAN_REVIEW）planner 会在 `04_任务.md` 末尾单列「单元测试」任务组（L/XL 覆盖关键路径、M 基础、S 无）。
- 实施阶段 implementer 按 `state.unit_tests` 决定：true 则按级别写并跑通单测、产出测试报告；false 则完全跳过。
- **用户可在「开始实施」时选择「不写单元测试」整体跳过**；一旦跳过，实施阶段不做任何自动化测试，仅保留你的手动测试门控。
- L/XL 单测报告：`docs/concord/02实施/01_单元测试报告.md`。

## 回退指南

回退是**显式跨阶段**动作，与状态机里的"修改类反馈"（同阶段或上一阶段优化）不同。当你在某阶段意识到方案/实施/代码有根本性错误，需要"撤销过去、重新规划"时，触发回退。

### 入口
- **显式命令**：`/concord-rollback` 或 `/concord-rollback to <phase>` 或 `/concord-rollback to <phase> --delete`
- **自然语言**：在 `/concord` 里说"回退"/"回到规划"/"撤销实施"/"undo"等，识别后转交 `/concord-rollback`

### 回退的三件事
1. **状态回退**：`state.phase` 改回目标 phase，`pending` 改回目标阶段默认待办，`log` 追加一行
2. **文档归档**：当前 phase 与目标 phase 之间的目录按规则**移动到 `.concord/archive/<stagedir>/<时间戳>/`**（默认行为，详见 `commands/concord-rollback.md`）
3. **git 提示**：涉及代码改动时给指引，**不自动 git 操作**

### 归档语义（默认 vs 备选）
| 语义 | 操作 | 历史 | 何时用 |
|---|---|---|---|
| **移动归档**（默认） | 旧文件 mv 到 `.concord/archive/<dir>/<时间戳>/`，加 `_archived_<时间戳>` 后缀 | ✅ 完整保留 | 几乎所有场景（推荐） |
| 删除 + 日志 | `rm` 文件，往 `.concord/archive/_rollback-log.md` 追加一行 | ⚠️ 仅文字痕迹 | 用户明确指定 `--delete`，且确认不再需要历史 |

> `.concord/archive/` 本来就 `.gitignore` 不推远程，占空间只占本地。

### 归档范围（按当前 phase → 目标 phase 决定）
| 当前 → 目标 | 归档 | 保留 |
|---|---|---|
| PLAN_REVIEW → REQUIREMENT | `01规划/` | `00需求/` |
| PLAN_APPROVED → REQUIREMENT | `01规划/` | `00需求/` |
| PLAN_APPROVED → PLAN_REVIEW | `01规划/` | `00需求/` |
| IMPLEMENTING → PLAN_REVIEW | `02实施/` | `00需求/`、`01规划/` |
| IMPLEMENTING → REQUIREMENT | `01规划/`、`02实施/` | `00需求/` |
| IMPLEMENTED → PLAN_REVIEW | `02实施/` | `00需求/`、`01规划/` |
| IMPLEMENTED → IMPLEMENTING | `02实施/` 的批次/单测报告 | `00需求/`、`01规划/` |
| REVIEWING/DONE → 任一 | 倒推 | 视情况 |

**`04总结/` 永不归档**（历史总结本身有价值）。

### git 操作指引（涉及代码改动时给用户，不自动跑）
| 场景 | 命令 |
|---|---|
| 工作目录有未提交改动，想保留但回到上一次 commit | `git stash -u`（含 untracked） |
| 实施已 commit 但有 bug 想全部推翻 | `git reset --hard HEAD~N`（N = 实施涉及的 commit 数） |
| 多人协作分支，回退要保留历史 | `git revert <commit-hash>` |
| 几个文件改坏了想还原 | `git checkout -- <file>`（未 add） / `git restore --staged <file>` + `git checkout -- <file>`（已 add） |
| 想看实施前仓库长什么样 | `git show HEAD~N:<path>`（临时看，不改） |

### 不动的字段
- `tier`（规模等级不回退）
- `change`（变更名不变，新方案在同变更名下重做）
- `unit_tests`（用户曾选过"不写单测"的状态保留）
- `00需求/`（基础事实，由用户决定要不要在 planner 引导下重写）

### 回退触发时机建议
- **审核/审查阶段发现方案错误** → 走"修改类"即可（不必回退）
- **实施到一半发现方案逻辑欠缺** → 回退到 PLAN_REVIEW 或 REQUIREMENT
- **实施完成测试发现问题** → 优先走"修改类"让 implementer 修，不要直接回退整个实施（除非方案本身错）
- **审查后想重做实施** → 可回退到 PLAN_APPROVED 或 IMPLEMENTING

### 完整规范
详见 `commands/concord-rollback.md`。

## 冲突解决指南

**多需求并存架构（v0.4.0+）下，每个需求独立目录 `docs/concord/<seq>_<name>_<tier>/`**。seq 是 4 位展示序号，guid 是标准 36 字符 UUID v4 真实身份。

### 核心规则
- **guid = 真实身份**（绝对唯一，工具生成，**永不动**）
- **seq = 展示**（可能重复，冲突时可改）
- **name = 短名**（可改）

### 何时会冲突
- 多人协作 git merge 后产生 seq 重号（每人本地都从 0000 起）
- 跨项目复制需求时 seq 撞号
- 手动建了同 seq 文件夹

### 双层防御

**预防式（**主要方案**）**：`triage` 阶段生成新 seq 时，扫现有 `NNNN_*` 取 **max+1**（严格递增，不补中间 gap）。**永远不会有 seq 冲突**。

**事后兜底（`/concord-resolve`）**：用户主动调，处理历史脏数据。

### `/concord-resolve` 工作原理
1. 扫 `docs/concord/` 下所有 `NNNN_*` 目录
2. 提取每个的 seq
3. 判定冲突：seq 重号（如多个 `0000-水印功能/`）
4. 对每组冲突读各目录 `00需求/00_需求确认.md` frontmatter 提取 guid
5. 读 state.md `requirements[]` 对比 guid
6. **guid 不同** → 视为不同需求 → 给其中之一分配新 seq（最大 + 1）
7. **不动 guid**（真实身份）
8. rename 文件夹 + 同步 state.md / index.md / 文档 frontmatter 的 seq 字段

### 使用示例
```
/concord-resolve           报告冲突（不执行）
/concord-resolve apply     自动修复
/concord-resolve fix <guid>  修指定 guid
```

### 触发建议时机
- 多人协作 merge 后想清理
- 跨项目复制需求后
- 任何"看到两个相同 seq 名字"时

### 不建议时机
- triage 阶段（已自动避让）
- commit 前（与 git 操作混在一起）

### 完整规范
详见 `commands/concord-resolve.md` 和 `docs/requirement-architecture.md`。

## 常见问题
**项目第一次用怎么办？**
`/concord` 第 0 步初始化门会自动 `project-init`，无需手动。

**换模型怎么办？**
只改 cc switch 的三档映射（ANTHROPIC_DEFAULT_OPUS/SONNET/HAIKU_MODEL），agent 配置不动。

**总结怎么触发？**
主动喊 `/concord-summary` 或"总结一下"，summarizer 读上次总结做增量。

**审核不通过怎么办？**
打回原 agent，附带评审意见，最多 2 轮，第 3 轮升级用户介入。

**分级判错了怎么办？**
triage 靠主 agent 自动判，跑两周若频繁判错，可在 triage skill 里加用户确认环节。

**中途断了/重启了怎么办？**
状态在 `.concord/state.md`，重开 `/concord` 会读到当前 phase 继续，不会从头跑。
