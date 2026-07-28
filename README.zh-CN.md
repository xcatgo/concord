# Concord

[English](README.md) | [中文](README.zh-CN.md)

Concord 是面向 Codex 的多 agent 工程工作流，把自然语言需求逐步转化为范围明确、可审核、可追踪的代码变更。它编排需求规划、方案审核、实施、代码审核和总结，并由确定性 runtime 维护流程状态与并发控制。

## Concord 能做什么

- 以一个自然语言入口启动完整生命周期。
- 用 `S/M/L/XL` 判定规模，并通过意图锁约束变更边界。
- 固定角色链：`planner -> plan-reviewer -> implementer -> code-reviewer -> summarizer`。
- 通过 DP1-DP4 把产品和工程决策留给用户。
- 用带 revision 和 operation lock 的 Markdown 文件保存机器状态。
- 在 `docs/concord/` 下维护项目档案和需求文档。
- 分离团队共享配置与本机路径配置。
- 基于证据的并行审核、串行实施与明确 Git 确认。

Concord 用于 Codex 内的阶段化工程实施；安装和升级继续使用独立入口 `install-concord`。

## 完整自然语言示例

首次直接把需求写在 `concord` 后面：

```text
concord，为媒体上传接口增加断点续传，保持旧客户端兼容，
优先复用现有存储 SDK，并补充迁移与回退测试
```

Concord 会初始化或迁移项目状态、注册并聚焦需求，调用 runtime `state next-action` 获取确定性下一步，获取 operation lock，然后立即 spawn `planner`。

planner 到达 DP1 后，直接正常回复：

```text
范围理解正确。排除客户端 UI 改动，并保留旧上传接口。
```

DP2 时回复：

```text
采用分块清单方案，再增加一条旧客户端兼容性测试。
```

DP3 时回复：

```text
确认，开始实施。
```

L/XL 的 DP4 批次检查点回复：

```text
第一批验收通过，继续后面三个任务。
```

后续无需再次调用 Concord。主会话根据当前 focus 和 structured pending，把普通自然语言解释为确认、修正或继续操作。

## 维护型工作包

维护型工作包用于描述“整理代码、顺便修一些小 bug”这类滚动需求。runtime 支持工作包状态、轻量 discovery、backlog、batch 推荐、batch 冻结、拆分独立需求和 batch 完成循环。流程是先限定边界并建立 backlog，再按 batch 分批实施；每个 batch 在修改代码前冻结范围，新发现的问题先进入 backlog，不会被 implementer 静默塞进当前批次。

示例：

```text
concord，整理订单模块代码，顺便修一些小 bug
```

Concord 应先说明本工作包做什么、不做什么、何时停止，以及哪些问题必须升级为高保障或拆成独立需求。用户确认后，planner/discovery 生成 backlog，runtime 可扫描 `TODO/FIXME/BUG/HACK` 等可证据化标记，并建议第一批：

```text
B1：
- 修复订单列表空状态文案
- 删除未使用 helper
- 补充空结果测试
```

用户可以回复“开始这一批”。如果中途又发现新问题，例如“订单详情页金额格式不对”，Concord 应把它记录为新的 backlog item，默认放到下一批或单独讨论；只有用户明确确认，当前 batch 才会扩大。

如果 backlog item 风险过高或超出工作包边界，Concord 可以把它拆成独立需求并建立关联。代码审核通过后，Git commit 会记录到当前需求的总结文档中；总结只记录 commit，不展开文件列表。

## 角色与决策点

| 角色 | 职责 |
|---|---|
| `planner` | 澄清意图、边界、非目标、tier 和验收理解。 |
| `plan-reviewer` | 形成并审核技术方案、硬约束、任务、测试、风险和验收标准。 |
| `implementer` | 仅实施已确认任务并返回验证证据。 |
| `code-reviewer` | 只读审核并返回 findings。 |
| `summarizer` | 记录成果、验证、剩余风险和归档历史。 |

| 决策点 | 时机 | 用户确认内容 |
|---|---|---|
| DP1 | 需求澄清后 | 意图、范围、排除项、tier 和验收理解。 |
| DP2 | 技术方案与计划审核后 | 设计、依赖、风险、硬约束、测试和验收标准。 |
| DP3 | 修改产品代码前 | 明确授权开始实施。 |
| DP4 | L/XL 每批完成后 | 接受本批证据和下一批范围。 |

## 审核与 Git 协议

客观事实和硬约束高于顺从或多数意见。方案审核由主审先写方案，其他已配置模型再并行只读复审；代码审核全部并行。主会话校验证据，删除无依据项并对等价 finding 去重，以集合并集方式合并所有有效 finding。审核调用失败时重试一次，方案审核最多三轮。实施全过程保持串行。

多模型审核通过 `~/.codex/concord/models.json` 显式开启；原有对象格式仍是默认的单模型行为：

```json
{
  "version": 1,
  "roles": {
    "plan-reviewer": [
      {"model": "gpt-5.6-sol", "reasoning_effort": "high"},
      {"model": "gpt-5.6-terra", "reasoning_effort": "high"}
    ],
    "code-reviewer": [
      {"model": "gpt-5.6-sol", "reasoning_effort": "high"},
      {"model": "gpt-5.6-terra", "reasoning_effort": "high"}
    ]
  }
}
```

只有审核角色可配置 1 至 4 个互不重复的 profile。所有 reviewer 都必须完成；调用失败重试一次后仍失败，审核按不完整处理并阻止推进。

审核通过后，Concord 先把完整 reviewer 集合和已审核 diff 指纹写入机器门禁，再按 config language 展示不超过 50 个字符的 Conventional Commit 建议和拟提交的当前需求文件。只有用户明确确认后才提交；确认或跳过后直接进入 summarizer，绝不自动 push。

## 维护命令

正常生命周期通过对话推进。仅保留以下维护子命令族：

| 命令 | 用途 |
|---|---|
| `concord list` | 查看需求列表。 |
| `concord focus <seq\|GUID\|name>` | 切换当前需求。 |
| `concord rollback <phase>` | 记录原因并回退到早期阶段。 |
| `concord config ...` | 查看或修改项目配置。 |
| `concord link ...` | 管理外部项目引用。 |
| `concord model ...` | 查看或应用角色模型路由。 |
| `concord standard ...` | 查看或编辑审核标准。 |
| `concord resolve` | 修复需求索引或序号冲突。 |

## 状态与并发

`.concord/state.md` 是唯一活动机器状态。YAML frontmatter 是机器可读源，Markdown 正文是 runtime 生成的人类可读投影。只有主会话能通过 runtime 写状态，spawn 出的 agent 不写 state。

每次 `spawn_agent` 前，主会话必须 acquire operation lock。agent 返回后，主会话校验产物、记录 event、更新 pending/transition，最后 release 同一个 lock。每次写入都使用最新 `expected_revision`。

`.concord/state.json` 仅为旧版迁移源。迁移到 `state.md` 后保留带时间戳的备份，不再参与日常运行。

## 项目配置

可提交的共享配置位于 `.concord/config.json`：

```json
{
  "version": 1,
  "language": "cn"
}
```

本机 `workspace_root` 和外部项目 `links` 位于不提交的 `.concord/config.local.json`，本机值覆盖共享值。`.concord/links.local.json` 只用于迁移到 `config.local.json`。

生成的工作流文档遵循语言配置。`S/M/L/XL`、`GUID`、DP 名称、角色名、路径、命令和代码标识符等固定协议 token 保持不变。

## 项目文档

初始化必须扫描真实仓库，包括 manifest、构建文件、源码与测试目录、脚本、依赖、编码约定和现有说明，并用这些事实填充 `docs/concord/CONCORD.md`，不能保留空白模板。

项目档案包含项目简介、目标与边界、技术栈、依赖库、核心模块、开发命令、编码规范与约束、需求统计、当前焦点、当前模型路由、外部项目、需求索引和近期活动。

需求产物目录为：

```text
docs/concord/<four-digit-seq>_<localized-name>_<tier>/
```

实际目录名使用 runtime `state requirement next-seq` 分配的四位序号和配置语言下的需求展示名；空项目首个需求从 `0000` 开始，例如 `docs/concord/0000_统一签章Java调用_L/`。`language: cn` 时需求名和目录展示名应为中文，允许保留 `Java`、`API`、`OFD`、`SDK` 等真实技术词；`001_unified_signature_java_L` 这类三位序号和纯英文 slug 会被 runtime 拒绝。GUID 是状态、委派、事件和 commit 关联的稳定身份；目录名只是展示信息。Concord 不创建第二份项目元数据文档。

每个需求目录第一层必须包含需求根文档 `<需求名>.md`，用于给人阅读需求状态、文档索引、流转日志、决策记录和 Git 记录；机器状态仍以 `.concord/state.md` 为准。其他需求文档必须放入带两位序号的分类目录，例如 `00需求/01需求澄清.md`、`01规划/00技术计划.md`、`04总结/00需求总结.md`。`language: cn` 时，`requirement.md` 这类英文通用文件名不符合规范。

## 外部项目

可分享的外部项目名称、引用键、类型和用途写入 `docs/concord/CONCORD.md`；绝对路径只写入 `.concord/config.local.json`。Concord 在原位置解析并读取外部源码，不把外部项目复制到当前仓库。

## 安装

在本仓库运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1
```

或：

```bash
bash scripts/install.sh
```

安装后重启 Codex，并确保 `~/.codex/config.toml` 已启用 multi-agent：

```toml
[features]
multi_agent = true
```

## 验证

```bash
python -m unittest -v tests.test_codex_entrypoint_skills
python scripts/validate-concord.py
```

## License

MIT
