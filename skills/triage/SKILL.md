---
name: triage
description: 需求分级判定。收到开发需求时使用，按影响范围判定 S/M/L/XL 级别，决定走哪条工作流路径。主 agent 收到需求后首先加载本 skill。
---

# 需求分级判定 skill

## 触发条件
收到任何开发需求时，主 agent 首先加载本 skill 做分级判定，再决定委派哪个 agent、走哪条流程。

## 判定规则
按以下顺序判断（满足任一即归入对应级别，取最高级别）：

### XL（架构级）
- 涉及核心架构调整
- 改动公共接口（被 3+ 模块依赖）
- 大范围重构（影响 10+ 文件）
→ 完整流程 + 多轮迭代 + 强制阶段总结

### L（跨模块）
- 跨模块功能或新增模块
- 影响 6-10 个文件
- 新增对外接口
→ 完整流程（4 决策点 DP1-DP4 + 双审核）

### M（单模块功能）
- 单个功能点或中等 bug
- 影响 2-5 个文件，限定在单模块内
- 不改对外接口
→ 轻量流程：DP1 需求确认 → planner-reviewer(规划) → implementer → code-reviewer

### S（小改动）
- typo、单行修复、配置微调
- 影响 ≤1 个文件，无接口变更
→ 最轻：implementer → code-reviewer → 完成

## 判定步骤
1. 读需求描述
2. 用 Grep/Glob 扫描可能涉及的文件和模块（看 import/依赖关系）
3. 估算影响范围：文件数、是否跨模块、是否动对外接口
4. 给出级别 + 理由，例如："判定为 L 级，因为涉及 auth 和 pdf 两个模块，影响 7 个文件"
5. 告知用户将走的流程路径（用到的决策点和 agent）
6. 用户无异议 → 按级别委派对应 agent

## 委派对应关系
- S → implementer → code-reviewer
- M → planner-reviewer(规划) → implementer → code-reviewer
- L/XL → planner-reviewer(规划+审核) → [DP2终审] → planner-reviewer(实施方案+审核) → [DP3确认] → implementer(含DP4批次) → code-reviewer → summarizer

## 注意
- 判定靠主 agent 自动，不强制用户确认（跑两周若频繁判错再加确认环节）
- 边界模糊时取较高级别（保守，宁重勿轻）
- 判定结果保留在本次会话上下文，供后续 agent 参考
- S 级可跳过 DP1 需求确认（改 typo 不需要确认理解）
