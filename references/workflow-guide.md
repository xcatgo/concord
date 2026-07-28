# Concord 工作流指南

## 自然语言入口

生命周期首次入口是明确的自然语言需求：

```text
concord 为上传接口增加断点续传，保持现有 API 兼容，并补充测试
```

主会话必须在同一轮完成状态初始化或迁移，并通过 `state requirement add` 以 `UNCLASSIFIED` 原子注册和 focus 新需求，然后调用 runtime `state next-action`。首次动作必须强制交给 `planner`：先获取 operation lock，再调用 `spawn_agent`。planner 返回 S/M/L/XL 分类后，主会话重命名临时需求目录，并通过 `state requirement tier` 原子写入最终 tier 和目录，之后才能进入 DP1 或推进阶段。不得由主会话代写规划，也不得先询问“是否开始规划”。

planner 返回并形成 DP1 后，用户只需回复“理解正确，继续”“边界里再排除 X”之类普通自然语言。之后所有 DP 和阶段推进都沿用普通自然语言，不得要求用户再次调用 Concord。

`list`、`focus`、`rollback`、`config`、`link`、`model`、`standard`、`resolve` 仅用于维护，不承担日常生命周期推进。

## 初始化

初始化创建 `.concord/state.md`、共享 `.concord/config.json`、必要时的本机 `.concord/config.local.json`、`docs/concord/CONCORD.md`、需求目录和需求根文档 `<需求名>.md`。不创建其他项目元数据文件。

生成 `CONCORD.md` 前必须扫描真实项目：依赖清单、构建文件、源码和测试目录、脚本、现有说明及编码约定。模板中的项目简介、目标与边界、技术栈、依赖库、核心模块、开发命令、编码规范与约束等必须填入真实内容，不能把空模板原样留在项目里。

## 配置分层

`.concord/config.json` 可提交，保存团队共享配置，默认：

```json
{
  "version": 1,
  "language": "cn"
}
```

`.concord/config.local.json` 不提交，保存 `workspace_root` 和外部项目 `links`。加载时本机配置覆盖共享配置。`.concord/links.local.json` 只作为旧版迁移源：校验后迁入 `config.local.json` 并保留时间戳备份，不再作为活动配置读取。

## 状态与并发

`.concord/state.md` 是唯一活动状态：YAML frontmatter 是机器源，正文是 runtime 生成的阅读投影。`.concord/state.json` 只可迁移，不可作为日常状态。

主会话是唯一状态写入者。每次 `spawn_agent` 前执行：

1. `state read` 和 `state next-action`，确认 GUID、角色、阶段与 revision。
2. 用 `model spawn` 和当前角色、完整委派任务解析完整 spawn request；reviewer 使用保障级别对应的 request 列表。每个 request 的 `message` 都包含该模型对应的 `[Concord startup info]` 块。
3. `state lock acquire`，锁定当前 GUID 和角色。
4. 按模型路由 spawn，pass the returned `message` unchanged，并连同解析后的 model 和 reasoning effort 交给 `spawn_agent`；不得重建 message 或丢弃 startup info。委派消息包含 GUID、需求目录、意图锁、硬约束和预期产物。
5. agent 返回后校验产物；写 event；按结果写 pending、清 pending 或 transition。
6. 所有结果处理成功后 `state lock release`。
7. 再次调用 `state next-action`，严格执行其 `spawn`、`wait_user`、`blocked` 或 `complete` 结果。

每次写入都使用刚返回的 revision。agent 不写 state。若 spawn 或结果处理失败，主会话记录失败事件、必要时设置 blocked pending，然后释放锁；不得留下无解释的活动锁。

## 完整角色链

```text
planner -> plan-reviewer -> implementer -> code-reviewer -> summarizer
```

## 客观沟通与审核编排

客观事实和硬约束的优先级高于顺从或多数意见，任何共识都不能覆盖已验证证据、意图锁、验收标准或明确约束。

方案审核先由主审写出方案，再让其他已配置模型并行进行只读复审。主会话校验每条 finding 引用的证据，删除无依据项，对等价项去重，并按集合并集方式合并有效 finding；不能用多数票抹掉有证据的少数意见。聚合时必须传入全部预期 reviewer ID，缺失或未知结果不得静默通过。调用失败时重试一次，重试仍失败则审核不完整并阻塞，全部配置 reviewer 都必须完成。修正后可再次审核，但方案审核最多三轮，仍有 blocker 时交还用户处理。

代码审核全部并行且只读，使用同样的一次失败重试、证据校验、去重和集合并集规则。冲突依据证据和硬约束裁决，不按票数或模型资历裁决。实施始终串行，包括审核后的修正，任何时刻只允许一个 implementer 修改产品代码。

审核前先用 `git inspect` 固定当前需求候选范围和 diff 指纹。审核通过且证据为最新后，用 `state review record` 持久化 pass、全部 reviewer 和同一指纹，再读取合并后的 config language，用该语言展示不超过 50 个字符的 Conventional Commit 建议，并通过 `state commit propose` 持久化提示。用户确认后才可调用 `git execute` 和 `state commit record`。指纹变化或无关 staged 文件必须阻塞。用户可通过 `state commit skip` 跳过；`record/skip` 自动进入总结阶段，且绝不自动 push。

| 角色 | 责任 | 状态纪律 |
|---|---|---|
| `planner` | 澄清需求、判定 tier、记录目标/边界/非目标、建立意图锁 | 返回文档和待确认问题 |
| `plan-reviewer` | 形成并审核技术方案、任务、依赖、硬约束、测试与验收标准 | 返回方案与 findings |
| `implementer` | 严格按已确认任务实施和验证 | 不扩大范围，不写 state |
| `code-reviewer` | 只读审查缺陷、回归、风险和测试缺口 | 只返回 findings |
| `summarizer` | 汇总实现、验证、剩余风险和归档信息 | 返回总结产物 |

阶段主链：

```text
REQUIREMENT_CLARIFICATION -> REQUIREMENT_CONFIRMED -> TECHNICAL_PLAN
-> PLAN_REVIEW -> READY_TO_IMPLEMENT -> IMPLEMENTING -> CODE_REVIEW
-> COMPLETED -> ARCHIVED
```

S/M/L/XL 的具体阶段取舍由 runtime tier path 决定，`state next-action` 是角色调度的唯一依据。

## DP1-DP4

| 决策点 | 时机 | 必须确认的内容 |
|---|---|---|
| DP1 | planner 完成需求澄清后 | 意图、范围、非目标、tier、验收理解 |
| DP2 | 技术方案和计划审核完成后 | 架构、影响范围、依赖、风险、硬约束、测试与验收标准 |
| DP3 | `READY_TO_IMPLEMENT` | 明确允许 implementer 修改产品代码 |
| DP4 | L/XL 每 3-5 个相关任务一批后 | 本批完成项、验证、硬约束和下一批范围 |

DP 必须写为 structured pending 并停下等待。用户用普通自然语言确认后，主会话清除 pending、执行合法 transition，再运行 next-action。没有确认不得跨越决策点。

## 文档与意图锁

项目档案是 `docs/concord/CONCORD.md`。需求目录是 `docs/concord/<four-digit-seq>_<localized-name>_<tier>/`，其中 `<four-digit-seq>_<localized-name>_<tier>` 来自 state 中 focus GUID 对应的需求条目，不能把 GUID 当文件夹名。序号固定四位；目录展示名遵循 `.concord/config.json` 的 `language`，`cn` 下必须使用中文需求名和中文目录展示名，真实技术 token 如 `Java`、`API`、`OFD`、`SDK` 可以保留。需求目录第一层必须有 `<需求名>.md` 根文档；其他 Markdown 产物必须放入两位序号分类目录，文件名使用两位序号加清晰中文名，例如 `00需求/01需求澄清.md`。

技术方案顶部必须有意图锁。implementer 开工前读取它；任何偏离意图锁的顺手重构或扩展必须停下并回报。

## 外部项目

外部项目是项目级上下文。可提交的名称、引用 key、类型、用途和说明写在 `docs/concord/CONCORD.md`；本机绝对路径只写入 `.concord/config.local.json` 的 `links`。需要复用时，先从项目档案取得 key，再从合并配置解析路径并读取外部源码；不复制源码到当前项目。
