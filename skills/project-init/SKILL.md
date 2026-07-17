---
name: project-init
description: 当项目未接入工作流（无 .concord/ 目录或缺 project.md）时使用。创建 .concord/project.md 技术栈模板、建文档目录树。规划 agent 开工前检查到未初始化时自动触发。
---

# 项目初始化 skill

## 触发条件
检测到以下任一情况时使用本 skill：
- 项目根目录无 `.concord/` 目录
- `.concord/project.md` 不存在或内容为空

## 执行步骤

### 1. 检查全局配置（一次性，跨项目复用）
- 确认 `~/.claude/agents/` 下有 4 个 agent 文件（planner-reviewer / implementer / code-reviewer / summarizer）
- 确认 cc switch 已配 opus/sonnet/haiku 三档模型
- 缺失 → 告知用户先配全局，停下等用户配好

### 2. 创建技术栈模板（不再依赖 openspec）
- 直接在项目根创建 `.concord/project.md`，写入下方模板（不调用外部 `openspec init`）
- 若 `.concord/` 目录不存在则先创建

### 3. 写入 project.md 模板
- 在 `.concord/project.md` 写入下方模板
- 让用户补充技术栈细节（语言及版本、框架、构建工具、运行时等）

### 4. 创建文档目录
- 建 Concord 工作流文档树（阶段子目录名不带下划线，便于归类；文档文件名带 `00_` 前缀便于排序）：
  ```
  docs/concord/
  ├── 00需求/      # DP1 需求确认 + triage 分级
  ├── 01规划/      # 方案评审 + 提案/设计/任务/意图锁
  ├── 02实施/      # DP4 实施批次记录 + 单元测试报告
  ├── 03审查/      # 代码审查结果
  └── 04总结/      # 阶段总结（增量）
  ```
  - 每个阶段目录下文档名带 `00_` 等前缀（如 `00_需求确认.md`、`00_方案评审.md`）
  - 各阶段子目录**无需预先创建、也不必放 `.gitkeep`**：agent 首次写入对应文档时会自动建目录，空目录无需纳入版本库。
- 同时创建 `.concord/archive/` 目录，用于存放已完成的变更归档快照。

### 5. 完成提示
- 告知用户：初始化完成，可开始输入需求
- 全局 agent 配置已就绪，本项目无需再配 agent
- 模型由 cc switch 全局管理，换模型在 cc switch 改
- 如需让 AI 参考其他项目（如工具库/共享静态库），用 `/concord-link <项目名或路径>` 注册，写入 `.concord/linked-projects.md`（仅本地，不提交）

## project.md 模板

```markdown
# 项目信息

## 技术栈
- 语言：<如 C++17 / Java 21 / Python 3.12 / Go 1.22 / Node.js 20 / 其他>
- 框架：<如 Qt / Spring / Django / Express / 无>
- 构建：<如 CMake / Maven / pip / Go modules / npm / 其他>
- 编译器 / 运行时：<如 MSVC / GCC / JDK / CPython / Node / 其他>

## 编码规范
- 命名风格：<团队约定 / Google / 其他>
- 语言专属约定：<如内存管理策略、错误处理风格、并发模型等>

## 项目结构
- src/：源码
- tests/：测试
- 关键模块：（列出核心模块及职责）

## 构建与测试命令
- 构建：（如 cmake --build build）
- 测试：（如 ctest --test-dir build）
```

## 注意事项
- 全局 agent（~/.claude/agents/）一次配好所有项目通用，本项目不用再配 agent
- 模型由 cc switch 全局管理，换模型在 cc switch 改，不动 agent
- 本 skill 只在项目首次接入时执行，已初始化的项目不再触发
