# Concord 框架收口设计

## 背景

Concord 当前已经形成 `skills` 入口、`agents` 角色、`references` 协议、`scripts` 适配器和 `tests` 验证的基本分层，但运行时分发、状态一致性、角色写权限、配置作用域和升级清理尚未形成闭环。

本次工作修复原架构审查中的第 1、3、4、5、6 项，并补充直接相关的端到端测试。默认模型映射保持不变；这些映射是安装默认值，由用户在安装后通过 `~/.codex/concord/models.json` 或 `concord model apply` 调整。

## 目标

- 让模型路由和状态管理运行时随 Concord 一起安装，并能从任意目标项目调用。
- 将 `.concord/state.json` 建立为唯一机器状态源。
- 让所有生命周期变更经过可校验、可回滚、原子写入的状态接口。
- 消除 `code-reviewer` 的只读职责冲突。
- 明确项目配置与用户模型配置的作用域。
- 让安装升级能够清理 Concord 已删除的旧文件，同时保护用户文件。
- 用真实临时安装和生命周期测试验证上述契约。

## 非目标

- 不修改 `references/codex-model-routing.json` 中的默认模型名称或推理强度。
- 不把所有自然语言子命令改造成完整传统 CLI。
- 不引入第三方 Python 依赖。
- 不允许 agent 并发写入项目状态。
- 不重构 planner、plan-reviewer、implementer 或 summarizer 的阶段内容质量。

## 总体架构

采用集中式 Python runtime。Skill 继续负责理解用户输入、编排角色和生成文档；runtime 负责需要确定性的机器行为。

```text
用户请求
  -> skills/concord/SKILL.md
  -> 主会话编排
       -> runtime: 配置、状态、迁移、校验、原子写入
       -> agents: 只返回各阶段产物或审查结果
       -> 主会话: 写工作流文档并提交状态迁移
```

运行时源码位于 `runtime/concord_runtime/`，入口为 `runtime/concord_runtime_cli.py`。安装后稳定路径为：

```text
~/.codex/concord/runtime/concord_runtime_cli.py
~/.codex/concord/runtime/concord_runtime/
```

现有 `scripts/codex_model_router.py` 保留为兼容入口，内部委托给 runtime，避免已有仓库命令立即失效。

## 状态模型

`.concord/state.json` 是唯一事实源。`docs/concord/CONCORD.md`、需求主文档及阶段文档是可提交的人类可读投影，不参与状态解析。

顶层结构：

```json
{
  "version": 1,
  "revision": 0,
  "focus_requirement": null,
  "requirements": [],
  "log": []
}
```

需求条目包含：

- `guid`：稳定 UUID。
- `seq`：四位显示序号。
- `name`：需求显示名称。
- `tier`：`S/M/L/XL`。
- `phase`：稳定英文机器阶段。
- `directory`：相对项目根目录的需求目录。
- `pending`：当前待确认决策或 `null`。
- `created_at`、`last_updated`：带时区的 ISO 8601 时间。

顶层不再保存 `focus_phase`；它从 `focus_requirement` 对应需求的 `phase` 推导，避免重复事实。

机器阶段固定为：

```text
REQUIREMENT_CLARIFICATION
REQUIREMENT_CONFIRMED
TECHNICAL_PLAN
PLAN_REVIEW
READY_TO_IMPLEMENT
IMPLEMENTING
CODE_REVIEW
COMPLETED
ARCHIVED
```

各级别合法正向路径：

- S：`REQUIREMENT_CLARIFICATION -> READY_TO_IMPLEMENT -> IMPLEMENTING -> CODE_REVIEW -> COMPLETED -> ARCHIVED`
- M：`REQUIREMENT_CLARIFICATION -> REQUIREMENT_CONFIRMED -> TECHNICAL_PLAN -> READY_TO_IMPLEMENT -> IMPLEMENTING -> CODE_REVIEW -> COMPLETED -> ARCHIVED`
- L/XL：`REQUIREMENT_CLARIFICATION -> REQUIREMENT_CONFIRMED -> TECHNICAL_PLAN -> PLAN_REVIEW -> READY_TO_IMPLEMENT -> IMPLEMENTING -> CODE_REVIEW -> COMPLETED -> ARCHIVED`

L/XL 的 DP4 批次记录为 `IMPLEMENTING` 阶段内事件，不制造额外 phase。

普通 transition 只能沿当前 tier 的下一条边前进。rollback 必须显式提供原因，可以回到当前 tier 路径中的任意更早阶段；回退会清除原 pending、写入新的 pending，并追加日志。`ARCHIVED` 不允许隐式恢复，必须显式 rollback。

每次写入要求调用方提供读取时看到的 `expected_revision`。revision 不一致时拒绝写入，防止主会话基于过期状态覆盖新状态。写入使用同目录临时文件、flush 后 `os.replace`，任何校验失败都不触碰原文件。

## 旧状态迁移

runtime 提供一次性 `state migrate`：

1. 如果 `state.json` 已存在，拒绝覆盖。
2. 读取旧 `.concord/state.md` 中当前协议定义的 YAML 子集。
3. 把中文阶段映射为稳定机器阶段。
4. 校验 GUID、seq、tier、目录、focus 和阶段一致性。
5. 原子写入 `state.json`。
6. 成功后把旧文件保留为带时间戳的 `state.md.migrated-*`；失败时不改动旧文件。

迁移器只接受已文档化的旧字段。遇到未知复合结构时明确失败，不静默丢弃数据。

## 角色与写入边界

- planner、plan-reviewer、implementer 和 summarizer 可以按各自契约写工作流产物或产品代码。
- code-reviewer 完全只读，只返回结构化 findings，不写任何文件。
- 主会话负责把 reviewer 返回结果写入 `04代码审核/00代码审核报告.md`。
- 所有角色都不得直接编辑 `.concord/state.json`；只有主会话调用 runtime 改变状态。

这使“只读代码审核”与“审核报告需要落盘”不再冲突。

## 配置作用域

- 项目文档语言只读取进入 git 的 `.concord/config.json`。
- 安装器不再创建 `~/.codex/concord/config.json`。
- 已存在的全局 `config.json` 视为旧版用户文件，不主动删除，也不作为 fallback。
- 用户模型路由继续使用 `~/.codex/concord/models.json`。
- 默认模型配置保持原样，用户负责根据自己的 Codex 环境调整。

## 入口协议

`skills/concord/SKILL.md` 是运行协议唯一来源，必须明确：

- runtime 的稳定安装路径和调用方式；
- `state.json` 初始化、迁移、读取和更新规则；
- 主会话是唯一状态写入者；
- reviewer 结果由主会话落盘；
- 每个复杂子命令需要读取的 reference。

`commands/concord.md` 缩减为指向 Concord skill 的兼容转发说明，不再复制完整子命令和工作流协议。

## 安装与升级

安装器继续支持 PowerShell 和 Bash，并增加 Concord-owned manifest：

- manifest 记录 Concord 安装的相对文件路径和版本。
- 升级时读取上一版 manifest，只删除“上一版拥有但新版已不存在”的文件。
- `~/.codex/usr/`、用户模型配置和用户维护的 review standards 永不进入删除集合。
- 没有旧 manifest 时继续执行现有 legacy 清理名单，随后安装新版 manifest。
- runtime 目录作为普通 Concord-owned 内容复制。

`config.toml` 编辑器只匹配 `[features]` 下精确的 `multi_agent` 键。`multi_agent_preview` 等相邻名称必须原样保留。配置写入同样使用临时文件和原子替换，备份名使用微秒或冲突检测避免覆盖。

安装步骤任何阶段失败时返回非零退出码，并保留原配置备份；不得打印“Install complete”。

## 错误处理

- JSON 语法、schema、未知 version、重复 GUID/seq、非法 tier/phase、缺失 focus 和 revision 冲突都返回明确错误。
- runtime 不根据模糊输入猜测状态修复；`resolve` 先报告冲突，再由主会话根据用户确认执行具体动作。
- migration、transition 和 rollback 在验证完成前不写文件。
- 安装清理严格限制在 Codex home 内 manifest 声明的相对路径，拒绝绝对路径和 `..`。

## 测试设计

所有行为变更按 TDD 实现，至少覆盖：

- runtime 从仓库外 cwd 解析默认及用户模型配置；
- 真实安装到临时 Codex home 后 runtime 文件完整可调用；
- 新状态初始化、各 tier 合法路径、非法跳转、rollback 和 archived 恢复；
- revision 冲突不会覆盖原状态；
- 原子写入失败保留原文件；
- 旧 `state.md` 成功迁移及不支持结构失败；
- 重复 GUID/seq、无效 focus、未知 version 的校验；
- installer 保留用户文件并清理 manifest 中的陈旧 owned 文件；
- `multi_agent_preview` 不被配置助手改写；
- code-reviewer 契约不再包含写文件职责；
- `commands/concord.md` 不再复制完整协议；
- 临时项目的最小 S 和 L 生命周期纵向测试。

仓库最终验证继续包含 unittest、静态协议校验、Python 编译、PowerShell dry-run、Bash syntax、安装后 smoke test 和 `git diff --check`。

## 兼容与发布

- 保留现有模型 JSON 结构和 `scripts/codex_model_router.py` CLI。
- 旧项目首次运行时检测 `state.md`，提示并执行显式迁移；不自动静默迁移。
- 文档、skill、安装说明和插件 manifest 版本在同一变更中更新。
- 本轮完成标准是框架闭环可验证，不包含具体阶段 prompt 的质量优化。
