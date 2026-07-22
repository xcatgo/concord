触发代码审查。

执行步骤：
1. 委派 code-reviewer agent
2. code-reviewer 对当前未提交的变更（git diff）做只读审查
3. code-reviewer 依据两层规范给出结构化反馈：
   - **强制层 team 规范**：`~/.claude/usr/review-standards/_team.md`（若存在，最高、不可覆盖）
   - **补充层（取其一）**：
     - 项目文件 `.concord/review-standards.md`（若存在，仅本项目生效，且屏蔽 usr/全局/默认）
     - 否则全局 `~/.claude/references/review-standards.md`（用户自定义或默认）
   - 规范格式：`## 通用`(所有文件) / `## 适用语言：X`(该语言文件) / `## 适用后缀：.ext`(该扩展名)，按变更文件匹配
4. 按 severity（blocker/major/minor）+ 文件:行号 输出
5. 有 blocker 明确写出，打回 implementer 修复
6. code-reviewer 把结构化结果落盘到 `docs/concord/<seq>_<name>_<tier>/03审查/00_YYYY-MM-DD_review.md`（同日多次审查递增序号 `01_` / `02_`）

> 审查规范与代码格式无关，聚焦正确性、健壮性、安全与可维护性等实质问题；可用 review-standard skill 生成项目模板 / 配置 team 规范 / 覆盖全局规范。
