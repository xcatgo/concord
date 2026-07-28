# Concord Agent 启动 Info 输出实施计划

> **For agentic workers:** REQUIRED SKILL: 使用 `subagent-driven-development`（推荐）或 `executing-plans` 按任务执行；每个步骤使用 `- [ ]` 跟踪。

**目标：** 让每个 Concord agent 在启动后首先输出本次实际使用的角色、模型、`reasoning_effort` 和固定职责。

**架构：** 模型路由 runtime 在最终 `ModelProfile` 确定后，为每个 spawn request 单独生成启动 info 指令并注入 `message`。Concord 调度协议必须原样传递该 message，五个 agent 模板负责在任何分析或工具调用之前把 info 作为首条独立可见消息输出。

**技术栈：** Python 3 标准库、Markdown agent/skill 契约、`unittest`。

## 全局约束

- 不改变 `references/codex-model-routing.json`、模型路由配置 schema 或角色模型选择规则。
- info 固定包含 role、实际 spawn model、`reasoning_effort` 和一句职责。
- `reasoning_effort` 未配置时显示 `default`；注入缺失时 agent 显示 `unknown`/`default`，不得猜测模型。
- reviewer 池中的每个 request 必须使用各自 profile 生成 info。
- info 每次 agent 启动只输出一次，并且是第一条独立可见消息。
- info 注入不得改变任何 agent 的职责、读写权限或 Concord 状态写入边界。
- 不增加手动 `info` 子命令，不增加第三方依赖。

---

## 文件结构

- 修改 `runtime/concord_runtime/model_routing.py`：集中保存角色职责并构造、注入 startup info。
- 修改 `tests/test_codex_model_router.py`：验证单角色、默认推理强度、fallback 和 reviewer 池逐实例注入。
- 修改 `agents/planner.md`：声明 planner 的首条 startup info 契约。
- 修改 `agents/plan-reviewer.md`：声明 plan-reviewer 的首条 startup info 契约。
- 修改 `agents/implementer.md`：声明 implementer 的首条 startup info 契约。
- 修改 `agents/code-reviewer.md`：声明 code-reviewer 的首条 startup info 契约且保持只读。
- 修改 `agents/summarizer.md`：声明 summarizer 的首条 startup info 契约。
- 修改 `skills/concord/SKILL.md`：要求主会话使用 router 返回的完整 spawn request，不得丢弃注入 message。
- 修改 `references/workflow-guide.md`：同步 spawn 事务的数据传递约束。
- 修改 `tests/test_codex_entrypoint_skills.py`：静态验证五个模板和调度协议都包含 startup info 契约。

---

### Task 1：Runtime 生成并注入真实 Startup Info

**文件：**

- 修改：`runtime/concord_runtime/model_routing.py:39-45,264-289`
- 测试：`tests/test_codex_model_router.py:179-209,296-315,468-476`

**接口：**

- 输入：`role: str`、最终解析的 `ModelProfile`、原始 `task: str`。
- 新增内部函数：`_build_startup_info_instruction(role: str, profile: ModelProfile) -> str`。
- 输出：每个 request 的 `message` 以 `[Concord startup info]` 指令块开头，块内包含准确的两行可见输出。

- [ ] **Step 1：编写单角色和默认推理强度失败测试**

在 `CodexModelRouterTests` 中加入：

```python
def test_build_spawn_request_injects_resolved_startup_info(self):
    router = load_router()
    routing = router.normalize_json_routing(
        {
            "version": 1,
            "roles": {
                "planner": {
                    "model": "planner-model",
                    "reasoning_effort": "high",
                }
            },
        }
    )

    request = router.build_spawn_request(
        "planner",
        "Draft the requirement.",
        available_agent_types={"planner", "default"},
        routing=routing,
    )

    message = request["message"]
    self.assertIn("[Concord startup info]", message)
    self.assertIn("[Concord Info] planner | planner-model | high", message)
    self.assertIn("负责澄清需求、限定范围并形成需求记录。", message)
    self.assertIn("first standalone visible status message", message)
    self.assertIn("exactly once", message)
    self.assertLess(message.index("[Concord startup info]"), message.index("Draft the requirement."))

def test_build_spawn_request_uses_default_for_missing_reasoning_effort(self):
    router = load_router()
    routing = router.normalize_json_routing(
        {"version": 1, "roles": {"planner": {"model": "planner-model"}}}
    )

    request = router.build_spawn_request(
        "planner",
        "Draft the requirement.",
        available_agent_types={"planner", "default"},
        routing=routing,
    )

    self.assertIn(
        "[Concord Info] planner | planner-model | default",
        request["message"],
    )
```

- [ ] **Step 2：运行测试并确认 RED**

运行：

```powershell
python -m unittest `
  tests.test_codex_model_router.CodexModelRouterTests.test_build_spawn_request_injects_resolved_startup_info `
  tests.test_codex_model_router.CodexModelRouterTests.test_build_spawn_request_uses_default_for_missing_reasoning_effort -v
```

预期：两个测试都 FAIL，因为 request message 尚未包含 `[Concord startup info]`。

- [ ] **Step 3：实现集中职责映射和 info 构造函数**

在 `ROLE_PROMPTS` 后增加：

```python
ROLE_DESCRIPTIONS = {
    "planner": "负责澄清需求、限定范围并形成需求记录。",
    "plan-reviewer": "负责审查技术方案、风险、硬约束和验收标准。",
    "implementer": "负责按已确认计划实施变更并完成验证。",
    "code-reviewer": "负责只读审查代码变更并报告有证据的发现。",
    "summarizer": "负责整理已完成工作、验证证据和遗留风险。",
}

DEFAULT_ROLE_DESCRIPTION = "负责执行分配的 Concord 角色任务。"
```

在 `resolve_role_profile` 后增加：

```python
def _build_startup_info_instruction(role: str, profile: ModelProfile) -> str:
    effort = profile.reasoning_effort or "default"
    description = ROLE_DESCRIPTIONS.get(role, DEFAULT_ROLE_DESCRIPTION)
    visible_info = f"[Concord Info] {role} | {profile.model} | {effort}\n{description}"
    return (
        "[Concord startup info]\n"
        "Before any other action or tool call, send the following text unchanged "
        "as your first standalone visible status message. Send it exactly once, "
        "and do not infer or alter the model value:\n"
        f"{visible_info}\n"
        "[/Concord startup info]"
    )
```

- [ ] **Step 4：让每个 profile 单独构造 message**

把 `build_spawn_requests` 中循环外的 `message` 改为 `base_message`，并在 profile 循环内注入：

```python
base_message = task
if not use_role_agent:
    prompt = ROLE_PROMPTS.get(
        role,
        f"You are Concord role {role}. Follow the role contract for this task.",
    )
    base_message = f"[Concord role prompt fallback: {role}]\n{prompt}\n\nTask:\n{task}"

requests = []
for profile in profiles:
    startup_info = _build_startup_info_instruction(role, profile)
    request: dict[str, Any] = {
        "agent_type": agent_type,
        "message": f"{startup_info}\n\n{base_message}",
        **profile.to_spawn_options(),
    }
    if warnings:
        request["warnings"] = warnings
    requests.append(request)
```

- [ ] **Step 5：运行单角色测试并确认 GREEN**

运行 Step 2 的命令。

预期：两个测试 PASS。

- [ ] **Step 6：编写 reviewer 池逐实例和 fallback 回归测试**

加入：

```python
def test_reviewer_pool_injects_each_profile_into_its_own_startup_info(self):
    router = load_router()
    routing = router.normalize_json_routing(self.reviewer_pool_routing())

    requests = router.build_spawn_requests(
        "code-reviewer",
        "Review the diff.",
        available_agent_types={"code-reviewer", "default"},
        routing=routing,
    )

    self.assertIn("[Concord Info] code-reviewer | code-a | high", requests[0]["message"])
    self.assertIn("[Concord Info] code-reviewer | code-b | xhigh", requests[1]["message"])
    self.assertNotIn("code-b | xhigh", requests[0]["message"])
    self.assertNotIn("code-a | high", requests[1]["message"])

def test_fallback_spawn_keeps_role_prompt_after_startup_info(self):
    router = load_router()

    request = router.build_spawn_request(
        "plan-reviewer",
        "Review the plan.",
        available_agent_types={"default"},
    )

    message = request["message"]
    self.assertIn("[Concord Info] plan-reviewer | gpt-5.6-sol | high", message)
    self.assertIn("[Concord role prompt fallback: plan-reviewer]", message)
    self.assertLess(
        message.index("[Concord startup info]"),
        message.index("[Concord role prompt fallback: plan-reviewer]"),
    )

def test_unknown_role_uses_actual_fallback_model_and_generic_description(self):
    router = load_router()
    routing = router.normalize_json_routing(
        {
            "version": 1,
            "roles": {
                "default": {
                    "model": "fallback-model",
                    "reasoning_effort": "medium",
                }
            },
        }
    )

    request = router.build_spawn_request(
        "unknown-role",
        "Run the assigned task.",
        available_agent_types={"default"},
        routing=routing,
    )

    self.assertIn(
        "[Concord Info] unknown-role | fallback-model | medium",
        request["message"],
    )
    self.assertIn("负责执行分配的 Concord 角色任务。", request["message"])
```

实现前先运行这三个测试，预期全部 FAIL；完成 Step 4 后再次运行，预期全部 PASS。

- [ ] **Step 7：运行 router 完整测试**

运行：

```powershell
python -m unittest tests.test_codex_model_router -v
```

预期：全部 PASS；已有 code-reviewer message 测试继续证明注入内容不包含 `write files` 或 `edit files` 授权。

- [ ] **Step 8：提交 runtime 行为**

```powershell
git add runtime/concord_runtime/model_routing.py tests/test_codex_model_router.py
git commit -m "feat: 注入Agent启动信息"
```

---

### Task 2：Agent 模板与调度协议执行 Startup Info

**文件：**

- 修改：`agents/planner.md`
- 修改：`agents/plan-reviewer.md`
- 修改：`agents/implementer.md`
- 修改：`agents/code-reviewer.md`
- 修改：`agents/summarizer.md`
- 修改：`skills/concord/SKILL.md:137-148`
- 修改：`references/workflow-guide.md:40-49`
- 测试：`tests/test_codex_entrypoint_skills.py:225-232`

**接口：**

- 输入：router 注入的 `[Concord startup info]` 块。
- 输出：agent 在任何分析、工具调用或阶段结果之前，原样发送块内两行 info 一次。
- 调度保证：主会话把 router 返回的 `message` 原样传给 `spawn_agent`。

- [ ] **Step 1：编写五个 agent 的失败契约测试**

在 `CodexEntrypointSkillTests` 中加入：

```python
def test_all_agents_emit_injected_startup_info_first_and_once(self):
    for role in ("planner", "plan-reviewer", "implementer", "code-reviewer", "summarizer"):
        with self.subTest(role=role):
            text = (ROOT / "agents" / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("## Startup Info", text)
            self.assertIn("first standalone visible status message", text)
            self.assertIn("exactly once", text)
            self.assertIn("do not infer or alter the model", text)
            self.assertIn(f"[Concord Info] {role} | unknown | default", text)
```

- [ ] **Step 2：编写调度协议失败测试**

加入：

```python
def test_spawn_protocol_preserves_router_startup_info_message(self):
    for path in (
        ROOT / "skills" / "concord" / "SKILL.md",
        ROOT / "references" / "workflow-guide.md",
    ):
        with self.subTest(path=path):
            text = path.read_text(encoding="utf-8")
            self.assertIn("[Concord startup info]", text)
            self.assertIn("model spawn", text)
            self.assertIn("pass the returned `message` unchanged", text)
```

- [ ] **Step 3：运行契约测试并确认 RED**

运行：

```powershell
python -m unittest `
  tests.test_codex_entrypoint_skills.CodexEntrypointSkillTests.test_all_agents_emit_injected_startup_info_first_and_once `
  tests.test_codex_entrypoint_skills.CodexEntrypointSkillTests.test_spawn_protocol_preserves_router_startup_info_message -v
```

预期：两个测试都 FAIL，因为模板和调度协议尚未包含 startup info 契约。

- [ ] **Step 4：为五个 agent 添加 Startup Info 规则**

在五个 agent 的角色说明之后、`## Responsibilities` 之前分别加入以下完整片段。

`agents/planner.md`：

````markdown
## Startup Info

- Before any analysis, tool call, file access, or result, read the injected `[Concord startup info]` block and emit its two-line `[Concord Info]` text unchanged as your first standalone visible status message.
- Emit startup info exactly once. Do not infer or alter the model, role, reasoning effort, or description supplied by the main session.
- If the injected block is missing or malformed, emit this fallback first and continue the assigned task without blocking:

  ```text
  [Concord Info] planner | unknown | default
  负责澄清需求、限定范围并形成需求记录。
  ```
````

`agents/plan-reviewer.md`：

````markdown
## Startup Info

- Before any analysis, tool call, file access, or result, read the injected `[Concord startup info]` block and emit its two-line `[Concord Info]` text unchanged as your first standalone visible status message.
- Emit startup info exactly once. Do not infer or alter the model, role, reasoning effort, or description supplied by the main session.
- If the injected block is missing or malformed, emit this fallback first and continue the assigned task without blocking:

  ```text
  [Concord Info] plan-reviewer | unknown | default
  负责审查技术方案、风险、硬约束和验收标准。
  ```
````

`agents/implementer.md`：

````markdown
## Startup Info

- Before any analysis, tool call, file access, or result, read the injected `[Concord startup info]` block and emit its two-line `[Concord Info]` text unchanged as your first standalone visible status message.
- Emit startup info exactly once. Do not infer or alter the model, role, reasoning effort, or description supplied by the main session.
- If the injected block is missing or malformed, emit this fallback first and continue the assigned task without blocking:

  ```text
  [Concord Info] implementer | unknown | default
  负责按已确认计划实施变更并完成验证。
  ```
````

`agents/code-reviewer.md`：

````markdown
## Startup Info

- Before any analysis, tool call, file access, or result, read the injected `[Concord startup info]` block and emit its two-line `[Concord Info]` text unchanged as your first standalone visible status message.
- Emit startup info exactly once. Do not infer or alter the model, role, reasoning effort, or description supplied by the main session.
- If the injected block is missing or malformed, emit this fallback first and continue the assigned task without blocking:

  ```text
  [Concord Info] code-reviewer | unknown | default
  负责只读审查代码变更并报告有证据的发现。
  ```
````

`agents/summarizer.md`：

````markdown
## Startup Info

- Before any analysis, tool call, file access, or result, read the injected `[Concord startup info]` block and emit its two-line `[Concord Info]` text unchanged as your first standalone visible status message.
- Emit startup info exactly once. Do not infer or alter the model, role, reasoning effort, or description supplied by the main session.
- If the injected block is missing or malformed, emit this fallback first and continue the assigned task without blocking:

  ```text
  [Concord Info] summarizer | unknown | default
  负责整理已完成工作、验证证据和遗留风险。
  ```
````

- [ ] **Step 5：强化主会话 spawn 数据传递协议**

在 `skills/concord/SKILL.md` 的 Spawn Transaction 中明确：

```markdown
2. Resolve the complete spawn request by calling `model spawn` with the current role and the complete delegated task, not only the role profile. For `plan-reviewer` and `code-reviewer`, use the assurance-aware request list and preserve every configured reviewer request. The returned request `message` contains the `[Concord startup info]` block for that request's resolved model.
3. Acquire an operation lock before `spawn_agent`.
4. Call `spawn_agent` only after lock acquisition succeeds. Pass the returned `message` unchanged together with its resolved model and reasoning effort; do not reconstruct the task message or drop the startup info block.
```

在 `references/workflow-guide.md` 的 spawn 步骤同步相同约束，保留原有 GUID、目录、意图锁、硬约束和 operation lock 要求。

- [ ] **Step 6：运行契约测试并确认 GREEN**

运行 Step 3 的命令。

预期：两个测试 PASS。

- [ ] **Step 7：运行入口协议完整测试**

运行：

```powershell
python -m unittest tests.test_codex_entrypoint_skills -v
```

预期：全部 PASS，尤其是 code-reviewer 只读、所有 agent 不写 `.concord/state.md` 的现有测试继续通过。

- [ ] **Step 8：提交 agent 与调度契约**

```powershell
git add agents skills/concord/SKILL.md references/workflow-guide.md tests/test_codex_entrypoint_skills.py
git commit -m "feat: 输出Agent启动信息"
```

---

### Task 3：端到端回归验证

**文件：**

- 不修改产品文件；验证失败只允许修复由 Task 1-2 引入的直接回归。

**接口：**

- 输入：Task 1-2 的完整变更。
- 输出：router、协议、静态校验和全量单测证据。

- [ ] **Step 1：验证 router 和 agent 契约组合**

```powershell
python -m unittest tests.test_codex_model_router tests.test_codex_entrypoint_skills -v
```

预期：全部 PASS。

- [ ] **Step 2：运行 Concord 静态验证器**

```powershell
python scripts/validate-concord.py
```

预期：输出 `Concord validation passed.` 且退出码为 0。

- [ ] **Step 3：运行 Python 编译检查**

```powershell
python -m py_compile runtime/concord_runtime/model_routing.py scripts/codex_model_router.py runtime/concord_runtime_cli.py
```

预期：无输出，退出码为 0。

- [ ] **Step 4：运行全量测试**

```powershell
python -m unittest -v
```

预期：全部 PASS；仅允许仓库已有且明确说明环境缺失原因的 skip。

- [ ] **Step 5：检查工作树质量**

```powershell
git diff --check
git status --short
```

预期：`git diff --check` 无输出；`git status --short` 只包含本实施计划允许的文件，或在逐任务提交后为空。

- [ ] **Step 6：记录最终验证结果**

如果 Task 3 没有产生修复，不创建空提交。在交付摘要中记录四类证据：router/agent 定向测试、静态验证、编译检查、全量测试。
