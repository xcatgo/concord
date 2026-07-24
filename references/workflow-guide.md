# Concord 工作流指南

## 文档语言

Concord 读取 `.concord/config.json` 决定生成文档语言。缺失时创建默认配置：

```json
{
  "version": 1,
  "language": "cn"
}
```

默认 `cn` 表示所有生成的需求文档、技术方案、审核记录、实施记录、测试计划、验收标准、代码审核报告和总结都写中文。只有显式设置为 `en` 时才写英文。固定协议 token 不翻译。

Concord 是 Codex-only 多 agent 工作流。主会话负责维护状态、控制决策点，并按角色模型路由 spawn 专门 agent。

## 单入口

用户日常只使用：

```text
concord <子命令> [参数]
```

不带子命令时，开始或继续当前 focus 需求。安装或升级使用 `install-concord`。

## 角色

| 角色 | 职责 |
|---|---|
| planner | 需求澄清、需求确认、意图锁 |
| plan-reviewer | 技术方案、硬约束、测试计划、验收标准 |
| implementer | 按计划实施代码和测试 |
| code-reviewer | 只读代码审核 |
| summarizer | 阶段总结和归档 |

模型由 `~/.codex/concord/models.json` 在 spawn 时决定。确定性运行时安装在 `~/.codex/concord/runtime/concord_runtime_cli.py`。

## 生命周期

1. `初始化`
2. `需求澄清`
3. `需求确认`
4. `技术方案`
5. `计划审核`
6. `待实施`
7. `实施中`
8. `代码审核`
9. `已完成`
10. `已归档`

## 决策点

- DP1：需求确认后，确认 AI 对需求的理解。
- DP2：技术方案完成后，确认方案、边界、风险和验收标准。
- DP3：实施开始前，确认 implementer 可以动代码。
- DP4：L/XL 分批实施期间，确认上一批结果和下一批范围。

Codex 没有硬生命周期暂停。Concord 使用软停顿协议：在决策点停止、总结等待确认的问题，并等待用户明确回复。

## 规模路由

- S：implementer -> code-reviewer。
- M：planner -> plan-reviewer -> implementer -> code-reviewer。
- L：完整生命周期，包含 DP1-DP4。
- XL：完整生命周期，按批次实施、重复审核和总结。

## 状态文件

- `.concord/state.json`：唯一机器可读状态源、revision 和当前 focus。
- `.concord/state.md`：旧版显式迁移输入；迁移成功后保留为 `state.md.migrated-*`。
- `.concord/links.local.json`：本机外部项目路径解析，不进入 git。
- `docs/concord/CONCORD.md`：项目级档案和需求索引。
- `docs/concord/<序号>_<需求名>_<S/M/L/XL>/<需求名>.md`：需求主文档。

GUID 是稳定身份。序号、名称和级别是展示字段。
