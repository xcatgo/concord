# Concord

[English](README.md) | [中文](README.zh-CN.md)

Concord 是一个面向 Codex 的多 agent 需求管理工作流插件，用来管理需求、阶段规划、实施纪律、代码审核和总结归档。

当前主线很简单：

- 只支持 Codex。
- 日常只记一个入口：`concord`。
- 安装/升级保留独立入口：`install-concord`。
- 角色提示词放在 `agents/`，不绑定具体模型。
- 模型路由使用 JSON，并在 Concord 构造 Codex `spawn_agent` 请求时生效。

## 架构

| 层 | 作用 |
|---|---|
| Core workflow | S/M/L/XL 分级、生命周期状态、需求文档、决策点、意图锁、硬约束、审核规则 |
| Role registry | `planner`、`plan-reviewer`、`implementer`、`code-reviewer`、`summarizer` 五个角色提示词 |
| Codex adapter | 解析每个角色的 JSON 模型配置，并构造 spawn request |

## 日常命令

统一使用 `concord <子命令> [参数]`。不带子命令时，开始或继续当前 focus 需求。

| 命令 | 用途 |
|---|---|
| `concord` | 开始或继续当前需求 |
| `concord new "<需求>"` | 创建新需求 |
| `concord continue` | 继续当前 focus |
| `concord list` | 查看需求列表 |
| `concord focus <序号\|GUID\|名称>` | 切换 focus |
| `concord config` | 查看项目级 Concord 配置 |
| `concord config language <cn\|en>` | 设置生成文档语言 |
| `concord review` | 执行只读代码审核 |
| `concord summary` | 生成需求总结 |
| `concord rollback <阶段>` | 回退或重开阶段 |
| `concord model` | 查看模型路由 |
| `concord model apply` | 从用户消息里提取并应用模型 JSON |
| `concord model apply-file <path>` | 从 JSON 文件应用模型配置 |
| `concord model role <role>` | 查看某个角色的模型 |
| `concord model spawn <role> <task>` | 预览 spawn request |
| `concord link` | 查看项目级外部项目 |
| `concord link add <名称> <路径>` | 添加外部项目 |
| `concord link scan` | 扫描兄弟项目 |
| `concord link resolve <名称\|key>` | 解析外部项目路径 |
| `concord standard` | 查看 review standards |
| `concord standard edit` | 编辑项目级审核标准 |
| `concord resolve` | 维护命令：修复需求索引冲突 |
| `concord decision-test` | 开发命令：测试决策点停顿 |

用户常用子命令支持三种输入：严格子命令、JSON/表格等结构化块、自然语言。自然语言不明确时，Concord 应先展示理解结果并等待确认。

## 文档语言

Concord 默认把工作流文档写成中文。

项目级语言配置在：

```text
.concord/config.json
```

默认内容：

```json
{
  "version": 1,
  "language": "cn"
}
```

使用 `concord config language cn` 切换到中文，使用 `concord config language en` 切换到英文。像“文档都用中文”“Concord 文档改成英文”这类明确自然语言，也按同一个配置命令处理。

这个配置影响 Concord 生成的需求文档、技术方案、审核记录、实施记录、测试计划、验收标准、代码审核报告和总结。固定协议 token 保持原样，例如 `S/M/L/XL`、`GUID`、`DP1`、角色名、路径、命令和代码标识符。

## 安装

在仓库根目录运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1
```

或者：

```bash
bash scripts/install.sh
```

Dry run：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
```

```bash
bash scripts/install.sh --dry-run
```

安装脚本会把 Concord 文件和 runtime 复制到 `~/.codex/`，清理旧的分散入口，缺失时创建 `~/.codex/concord/models.json`，写入 `~/.codex/concord/manifest.json`，并确保 `~/.codex/config.toml` 包含：

```toml
[features]
multi_agent = true
```

重启 Codex 后，应该能看到 `concord` 和 `install-concord`。

## 模型路由

默认配置在：

```text
references/codex-model-routing.json
```

用户覆盖配置在：

```text
~/.codex/concord/models.json
```

每个角色直接配置 `model` 和可选 `reasoning_effort`：

```json
{
  "version": 1,
  "roles": {
    "planner": {
      "model": "gpt-5.6-terra",
      "reasoning_effort": "medium"
    },
    "implementer": {
      "model": "gpt-5.5",
      "reasoning_effort": "medium"
    }
  }
}
```

不支持的字段会报错，例如 `service_tier`、`access`、`permissions`。只读审核由 `code-reviewer` 角色纪律保证，不是 Codex 硬权限字段。

旧 `models.toml` 只作为迁移 fallback 读取。新安装只写 JSON。

## 工作流

| 级别 | 典型范围 | 流程 |
|---|---|---|
| S | 一两个文件、无设计风险 | 实施、测试、审核 |
| M | 小型局部变更 | DP1、计划、实施、审核 |
| L | 跨模块或多文件变更 | 完整生命周期，包含 DP1-DP4 |
| XL | 大型重构或子系统级工作 | 完整生命周期，多轮实施和复审 |

决策点：

| 决策点 | 时机 | 目的 |
|---|---|---|
| DP1 | 需求确认后 | 确认需求理解 |
| DP2 | 技术方案完成后 | 确认方案、边界、风险和验收标准 |
| DP3 | 实施开始前 | 确认可以动代码 |
| DP4 | L/XL 分批实施期间 | 确认上一批结果和下一批范围 |

## 项目文件

目标项目的工作流文档生成在 `docs/concord/`：

```text
docs/concord/
  CONCORD.md
  0001_批量导入用户_L/
    批量导入用户.md
    00需求/
    01技术方案/
    02计划审核/
    03实施/
    04代码审核/
    05总结/
```

当前设计文档在 `docs/设计文档/`。

## 外部项目

外部项目引用是项目级上下文：

- `docs/concord/CONCORD.md` 只记录名称、引用键、类型、用途。
- `.concord/links.local.json` 记录本机路径，不进 git。
- `~/.codex/concord/links.json` 是可选的个人 fallback。
- `concord link scan` 从当前项目逐级向上扫描，每层只扫描直接子目录。

## 验证

```bash
python -m unittest
python scripts/validate-concord.py
python -m py_compile scripts/validate-concord.py scripts/codex_model_router.py scripts/codex_installer_config.py runtime/concord_runtime_cli.py runtime/concord_runtime/model_routing.py runtime/concord_runtime/state.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install.ps1 -DryRun
bash -n scripts/install.sh
git diff --check
```

## License

MIT
