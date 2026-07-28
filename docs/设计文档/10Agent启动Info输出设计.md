# Concord Agent 启动 Info 输出设计

## 背景

Concord 在主会话中根据角色模型路由构造 spawn request，但各 agent 启动后不会主动说明本次实际使用的模型、推理强度和角色职责。用户难以直接确认角色切换、模型覆盖配置以及多 reviewer 实例的实际路由结果。

本设计为每个 Concord agent 增加统一的启动 info 输出。info 必须在 agent 开始处理任务后立即出现，并且是第一条独立可见消息。

## 目标

- planner、plan-reviewer、implementer、code-reviewer、summarizer 每次启动时自动输出一次 info。
- info 包含角色、实际路由模型、`reasoning_effort` 和一句固定职责介绍。
- reviewer 池中的每个 agent 实例分别输出自己的实际模型信息。
- 输出契约集中生成，各 agent 不自行猜测模型或拼接职责文案。

## 非目标

- 不增加用户手动调用的 `info` 子命令。
- 不改变现有模型路由配置格式、模型选择规则或 reviewer 池裁剪规则。
- 不记录供应商内部运行标识、token 使用量或隐藏推理内容。
- 不要求主会话代替 agent 显示启动 info。

## 输出格式

每个 agent 的第一条独立可见消息使用两行纯文本：

```text
[Concord Info] planner | gpt-5.6-terra | medium
负责澄清需求、限定范围并形成需求记录。
```

字段顺序固定为：

1. Concord 标识和角色名；
2. 本次 spawn request 使用的模型；
3. 本次 spawn request 使用的 `reasoning_effort`；
4. 下一行输出该角色的固定一句话职责。

当 `reasoning_effort` 未配置时显示 `default`。模型值正常情况下由路由器保证存在；若启动消息缺失或损坏，agent 显示 `unknown`，不得根据模板、默认配置或自身判断猜测实际模型。

## 架构

### 1. 集中式 info 构造

`runtime/concord_runtime/model_routing.py` 增加固定角色职责映射和启动 info 构造逻辑。构造逻辑以已经解析完成的 `ModelProfile` 为输入，因此使用的是本次 spawn request 的最终模型与推理强度，而不是未经合并的默认配置。

职责映射覆盖五个已知角色：

| 角色 | 固定职责 |
|---|---|
| planner | 负责澄清需求、限定范围并形成需求记录。 |
| plan-reviewer | 负责审查技术方案、风险、硬约束和验收标准。 |
| implementer | 负责按已确认计划实施变更并完成验证。 |
| code-reviewer | 负责只读审查代码变更并报告有证据的发现。 |
| summarizer | 负责整理已完成工作、验证证据和遗留风险。 |

### 2. Spawn 消息注入

`build_spawn_request` 和 reviewer 池使用的批量构造路径在最终 profile 确定后，将结构化启动信息注入每个 agent 的任务消息。注入内容同时包含：

- 明确的协议标记；
- role；
- model；
- `reasoning_effort`；
- 固定职责字符串；
- “作为第一条独立可见消息原样输出”的指令。

批量 reviewer 请求逐个根据各自 profile 生成，不能复用池中第一个 reviewer 的 info。

现有 fallback agent 路径仍然保留角色提示，并同时注入该角色对应的启动 info。info 注入不得授予 agent 原本没有的文件写权限。

### 3. Agent 启动契约

五个 `agents/*.md` 模板统一增加“Startup Info”规则：

1. 从主会话注入的启动信息读取值；
2. 开始分析、读文件、写文件或返回 findings 前，先将格式化 info 作为第一条独立可见状态消息输出；
3. 只输出一次；
4. 不修改注入值，不根据自身认知替换模型名称；
5. 注入缺失时使用 `unknown`/`default`，随后继续原任务，不因此阻断工作流。

该规则不改变各角色原有职责、权限和阶段产物。

## 数据流与时序

```text
模型配置合并
  -> 解析当前角色的 ModelProfile
  -> 构造单个或多个 spawn request
  -> 为每个 request 注入对应 startup info
  -> agent 启动
  -> agent 第一条独立消息原样输出 info
  -> agent 执行原有阶段任务
```

主会话只负责提供已解析的真实数据，不提前代发 info。这样只有成功启动并开始执行的 agent 才会产生启动输出。

## 错误处理

- `reasoning_effort` 为空：显示 `default`。
- role 不在固定映射中：职责显示通用说明，模型仍使用已解析 profile；现有未知角色 fallback warning 保持不变。
- 注入块缺失或无法解析：agent 输出包含 `unknown` 的降级 info，然后继续任务。
- reviewer 池部分启动失败：成功启动的实例各自输出 info；失败实例按现有 review 重试或阻断协议处理，不伪造启动输出。

## 测试设计

在 `tests/test_codex_model_router.py` 增加行为测试：

- 单角色 spawn message 包含正确 role、model、`reasoning_effort` 和职责；
- 缺少 `reasoning_effort` 时使用 `default`；
- reviewer 池中不同模型得到各自独立 info；
- fallback agent 同时保留角色提示和正确 info；
- code-reviewer 的 info 注入不引入写文件授权文字。

在 `tests/test_codex_entrypoint_skills.py` 增加静态契约测试：

- 五个 agent 模板都要求 info 为第一条独立可见消息；
- 模板禁止自行猜测模型；
- info 只输出一次且不改变原角色权限。

## 验收标准

- 任一 Concord agent 启动后，用户首先看到统一格式的 info 消息。
- 显示的模型和推理强度与对应 spawn request 完全一致。
- 五个角色均显示约定的一句话职责。
- 多 reviewer 模式下，每个实例显示自己的路由信息。
- 现有模型路由、fallback、权限边界和 reviewer 池测试继续通过。
