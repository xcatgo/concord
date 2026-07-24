# Concord 测试问题报告

## 目录

- [背景](#背景)
- [问题一：旧 project.md 守卫仍会阻断 agent](#问题一旧-projectmd-守卫仍会阻断-agent)
- [问题二：主会话和各阶段 agent 职责边界可能漂移](#问题二主会话和各阶段-agent-职责边界可能漂移)
- [问题三：需求目录序号应从 0000 开始](#问题三需求目录序号应从-0000-开始)
- [问题四：阶段文档内容缺少序号化结构](#问题四阶段文档内容缺少序号化结构)
- [影响评估](#影响评估)
- [建议修复项](#建议修复项)
- [验收标准](#验收标准)

## 背景

本报告记录一次真实 Concord 测试中暴露出的流程和产物问题。测试需求是分析 PdfEngine 与 OfdEngine 是否需要封装统一签章接口，并评估 Java 调用方案。当前只测试到第一个阶段，因此不能只修 planner；后续 `plan-reviewer`、`implementer`、`code-reviewer`、`summarizer` 也需要统一排查，确认是否存在相同的旧协议残留、职责边界漂移和文档结构问题。

当前已确认的测试现象包括：

- planner 曾因缺少 `.concord/project.md` 阻断。
- 主会话在 planner 前后做了过多项目分析和方案判断。
- 需求目录序号生成成了 `0001`，但预期应从 `0000` 开始。
- 阶段文档内容缺少清晰序号化结构，影响阅读和后续阶段引用。

用户不关注子 agent 平台昵称。`Aquinas` 这类名称只是 Codex 显示名，不作为本报告问题项。

## 问题一：旧 project.md 守卫仍会阻断 agent

测试中 planner 返回：

```text
阻断：当前仓库缺少 .concord/project.md，按本次 Planner 开工守卫要求，我必须停下并回报主会话，不能继续产出正式需求/方案 artifact。
```

这是明确 bug。当前 Concord 协议已经废弃 `.concord/project.md`，并要求项目档案统一进入：

```text
docs/concord/CONCORD.md
```

因此任何 agent 都不应检查 `.concord/project.md`，更不应因为它不存在而阻断。这里不能只修 planner，因为后续 agent 可能也继承了旧 guard 或旧项目档案判断。

需要排查的范围：

- `agents/planner.md`
- `agents/plan-reviewer.md`
- `agents/implementer.md`
- `agents/code-reviewer.md`
- `agents/summarizer.md`
- `skills/concord/SKILL.md`
- `references/*.md`
- 安装后 `C:\Users\im_xlq\.codex\agents` 和 `C:\Users\im_xlq\.codex\skills` 中的实际版本

正确行为：

- 项目级档案只认 `docs/concord/CONCORD.md`。
- `.concord/project.md` 是废弃文件，不得作为开工条件。
- 如果 `docs/concord/CONCORD.md` 缺失，应由主会话初始化或修复项目档案，而不是让 agent 按旧协议阻断。

## 问题二：主会话和各阶段 agent 职责边界可能漂移

测试记录显示，主会话在 planner 启动前或 planner 运行期间已经分析了：

- PdfEngine 的签章接口。
- OfdEngine 的签章接口。
- PDF/OFD 参数差异。
- Java 调用应该使用 JSON/C ABI facade、JNA/JNI、format-specific adapter。
- OFD `verifySignature` 的实现和语义风险。

这些分析多数属于 planner 的职责。主会话应主要负责编排、状态写入、锁管理、上下文移交和用户决策点，而不是提前完成完整技术方案判断。

更大的风险是：目前只测试到了 planner 阶段，后续阶段也可能出现类似职责漂移：

| 阶段 | 可能问题 |
|---|---|
| planner | 被旧 guard 阻断，或主会话抢先完成规划 |
| plan-reviewer | 可能继续寻找旧 `project.md`，或重写需求而不是审核方案 |
| implementer | 可能绕过冻结范围、扩大需求、直接改状态 |
| code-reviewer | 可能写文件、改状态，或按旧文档路径读取 |
| summarizer | 可能读取错误目录、漏记 commit，或生成无结构总结 |

需要把“主会话只做最小入口准备，agent 只做职责内产物”变成全链路协议和测试，而不是只在 planner 阶段描述。

## 问题三：需求目录序号应从 0000 开始

测试生成的需求目录是：

```text
docs/concord/0001_统一签章Java调用分析_M/
```

但预期应从 `0000` 开始，也就是首个需求目录应为：

```text
docs/concord/0000_统一签章Java调用分析_M/
```

因此当前 runtime、文档和测试中关于 `<four-digit-seq>` 的示例和逻辑需要统一调整：

- 首个需求序号是 `0000`。
- 第二个需求是 `0001`。
- 序号仍保持四位。
- state 中的 `seq`、目录名、`CONCORD.md` 需求索引必须一致。
- 迁移旧状态时要明确是否保留已有序号，避免自动重排破坏历史引用。

这属于 runtime 行为问题，不应只靠提示词修复。

## 问题四：阶段文档内容缺少序号化结构

用户反馈的重点不是阶段文件名，而是生成文档的内容没有序号。比如需求确认文档可以叫：

```text
00需求/00_需求确认.md
```

但文档正文不能只是松散段落。它应当具备可引用、可审阅、可追踪的编号结构，方便后续 plan-reviewer、implementer、code-reviewer 和 summarizer 引用。

建议要求阶段文档正文至少满足：

- 标题后立即有 `## 目录`。
- 关键章节使用稳定编号，例如 `1. 需求目标`、`2. 范围`、`3. 非目标`、`4. 约束`、`5. 验收标准`。
- 验收标准、开放问题、风险项、任务项要有可引用编号。
- 后续 agent 引用时使用这些编号，而不是模糊描述“上面提到的方案”。

示例：

```markdown
# 需求确认

## 目录

- [1. 需求目标](#1-需求目标)
- [2. 范围](#2-范围)
- [3. 非目标](#3-非目标)
- [4. 硬约束](#4-硬约束)
- [5. 验收标准](#5-验收标准)
- [6. 开放问题](#6-开放问题)

## 1. 需求目标

REQ-001：...

## 2. 范围

SCOPE-001：...

## 5. 验收标准

AC-001：...
```

这一点也需要覆盖所有阶段文档，不只是需求确认文档。

## 影响评估

| 问题 | 严重度 | 原因 |
|---|---|---|
| 旧 `.concord/project.md` 守卫 | blocker | 会直接阻断新版 Concord 工作流 |
| 后续 agent 未验证是否也有旧守卫 | blocker | 当前只测到第一阶段，不能假设后续正确 |
| 主会话抢 agent 分析职责 | major | 增加 token，削弱多 agent 分工，可能污染 planner 判断 |
| 需求序号从 `0001` 开始 | major | 与用户期望和索引规范不一致，需要 runtime 修 |
| 文档内容缺少编号结构 | major | 后续阶段难以精确引用和审核 |

## 建议修复项

1. 全仓库和本地安装目录扫描 `.concord/project.md`，删除 active 协议中的旧守卫。
2. 对所有 Concord agent 增加静态测试，确认不要求 `.concord/project.md`。
3. 在 `skills/concord/SKILL.md` 写明：主会话在首次 spawn planner 前只做最小入口准备。
4. 审查 `plan-reviewer`、`implementer`、`code-reviewer`、`summarizer` 是否存在职责越界或旧路径依赖。
5. runtime 的需求序号分配规则改为从 `0000` 开始。
6. 所有文档示例从 `0001_...` 调整为首个需求 `0000_...`。
7. 阶段文档模板增加编号结构要求。
8. planner、plan-reviewer、implementer、code-reviewer、summarizer 均要求生成或更新文档时使用稳定编号。
9. 增加静态测试，检查阶段文档规则包含 `## 目录` 和编号要求。
10. 增加 runtime/CLI 测试，确认首个 requirement seq 为 `0000`。

## 验收标准

- 新项目缺少 `.concord/project.md` 时，任何 Concord agent 都不阻断。
- 缺少 `docs/concord/CONCORD.md` 时，由主会话初始化或修复，不由 agent 按旧协议处理。
- 首次需求目录为 `docs/concord/0000_<localized-name>_<tier>/`。
- 第二个需求目录为 `docs/concord/0001_<localized-name>_<tier>/`。
- state 中 `seq` 与目录名前缀一致。
- 主会话在 planner 前不输出完整可行性分析或技术方案结论。
- 所有阶段 agent 的职责边界都有静态测试覆盖。
- 阶段文档正文包含 `## 目录` 和稳定编号章节。
- 后续阶段可以引用 `REQ-001`、`AC-001`、`TASK-001` 等编号，而不是依赖模糊段落。
