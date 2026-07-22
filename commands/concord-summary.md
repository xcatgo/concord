触发阶段总结（增量记忆）。

执行步骤：
1. 委派 summarizer agent
2. summarizer 先读 `docs/concord/<focus_seq>_<focus_name>_<tier>/04总结/` 下序号最大的上次总结
   - `<focus_seq>` 和 `<focus_name>` 从 `.concord/state.md` 读 `focus_requirement`（guid）反查 `requirements[]` 获取
3. 生成本次增量总结（只记录自上次以来的新增内容，开头注明"承接 <上次文件名> 总结"）
4. 输出到 `docs/concord/<focus_seq>_<focus_name>_<tier>/04总结/00_YYYY-MM-DD_总结.md`（文件名日期为总结当天；同日多次总结递增序号 `01_` / `02_`）
5. 内容包含：完成变更清单 / 涉及模块 / 新增修改接口 / 遗留问题 / 验收结果
6. **同步更新元数据文档** `docs/concord/<focus_seq>_<focus_name>_<tier>/<focus_name>.md`：
   - `阶段流转历史` 表追加新行（时间、阶段=已完成、动作="总结生成"）
   - `当前状态.阶段` → 已完成
   - `当前状态.last_updated` → 当前时间
   - `关联文档` → 加总结文件链接

> **新架构（v0.4.0+）**：每个需求独立目录 `docs/concord/<seq>_<name>_<tier>/`，5 个阶段子目录归到需求名下。summarizer 总结的是 focus 需求；多需求并存时，每个需求独立总结。详细架构见 `docs/lifecycle-architecture.md`。
