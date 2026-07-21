---
name: project-init
description: 当项目未接入工作流（无 openspec/ 目录或缺 project.md）时使用。执行 OpenSpec 初始化、生成 project.md 模板、创建文档目录。规划 agent 开工前检查到未初始化时自动触发。
---

# 项目初始化 skill

> 📌 **归档状态（2026-07-21 整理）**：本文档是 project-init 技能的**早期草稿**（基于 OpenSpec）。现行版本是 `concord/skills/project-init/SKILL.md`——已改用 `.concord/project.md` 承载技术栈，不再依赖 OpenSpec。此稿仅作演进参考。

## 触发条件
检测到以下任一情况时使用本 skill：
- 项目根目录无 `openspec/` 目录
- `openspec/project.md` 不存在或内容为空

## 执行步骤

### 1. 检查全局配置（一次性，跨项目复用）
- 确认 `~/.claude/agents/` 下有 4 个 agent 文件（planner-reviewer / implementer / code-reviewer / summarizer）
- 确认 cc switch 已配 opus/sonnet/haiku 三档模型
- 缺失 → 告知用户先配全局，给出 agent配置参考.md 路径，停下等用户配好

### 2. OpenSpec 初始化
- 在项目根目录运行 `openspec init`
- 选 Claude Code 作为 AI 工具
- 若命令交互式卡住（需选 AI 工具），选 Claude Code；若仍卡住，提示用户在终端手动跑一次

### 3. 生成 project.md 模板
- 在 `openspec/project.md` 写入下方模板
- 让用户补充技术栈细节（Qt 版本、C++ 标准、编译器，或 Go 版本等）

### 4. 创建文档目录
- 建 `docs/summaries/`（阶段总结存放处，summarizer agent 用）

### 5. 完成提示
- 告知用户：初始化完成，可开始输入需求
- 全局 agent 配置已就绪，本项目无需再配 agent
- 模型由 cc switch 全局管理，换模型在 cc switch 改

## project.md 模板

```markdown
# 项目信息

## 技术栈
- 语言：C++（标准：如 C++11/14/17）/ Go / 其他
- 框架：Qt 5.x / Qt 6.x / 无
- 构建：CMake / Go modules / 其他
- 编译器：MSVC / GCC / Clang / 其他

## 编码规范
- 命名风格：Qt 风格 / Google 风格 / 其他
- 头文件规范：
- 内存管理：Qt 父子对象 / 智能指针 / RAII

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
