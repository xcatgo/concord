# Concord Command

Read `skills/concord/SKILL.md` before interpreting workflow state, agent handoffs, decision points, or maintenance operations. It is the protocol source.

Start work by putting the requirement directly after the command in plain natural language:

```text
concord, add resumable uploads, keep the public API compatible, and include tests
concord, 用高保障模式改登录权限校验
concord, 轻量处理这个按钮文案
concord, 整理订单模块代码，顺便修一些小 bug
```

This first message initializes or migrates the workflow, asks runtime `state next-action` what to do, acquires the operation lock, and immediately spawns the `planner`. After the planner or any later decision point, reply in plain natural language such as `The scope is correct; proceed with that plan.` The workflow must continue from focused state without asking for another Concord invocation.

The only subcommands are maintenance families: `list`, `focus`, `rollback`, `config`, `link`, `model`, `standard`, and `resolve`. They inspect or repair an existing workflow and are not required for normal lifecycle progress. `concord config assurance auto|light|strict` may set the shared default assurance mode, but it must not be used as a lifecycle phase command.
