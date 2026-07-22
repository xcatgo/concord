回退当前 Concord 工作流到指定阶段，并把中间产物**移动归档**到 `.concord/archive/<stagedir>/<时间戳>/`，改 `.concord/state.md` 的 phase。同时同步更新需求元数据文档 `docs/concord/<seq>_<name>_<tier>/<name>.md` 的阶段流转历史。涉及代码改动**不自动 git 操作**，只提示用户。

用法：
  /concord-rollback                          交互式：问目标阶段 → 归档范围 → git 提示
  /concord-rollback to <phase>              直接回退到指定 phase（中文：需求确认/方案评审/方案已定/实施中/已实施/审查中）
  /concord-rollback to <phase> --archive    归档中间目录（默认行为）
  /concord-rollback to <phase> --delete     删除中间目录（不推荐，会丢历史）
  /concord-rollback status                  显示当前 phase、可回退到的目标、可归档的目录

也支持自然语言触发（`/concord` 检测到回退意图会引导你使用本命令）：
  "回退到规划阶段"、"撤销实施"、"我想重新规划"、"undo implementation"

# 核心语义

回退 = **状态回退 + 文档归档 + 提示 git**：
- **状态回退**：`.concord/state.md` 的 `phase` 改回目标 phase，`pending` 改回目标阶段的待办，`log` 追加一行"YYYY-MM-DD HH:MM 回退 XX→YY，原因:用户指示"
- **文档归档**：当前 phase 与目标 phase 之间的所有目录，按规则移动到 `.concord/archive/<stagedir>/<时间戳>/`，文件名加 `_archived_<时间戳>` 后缀
- **git 提示**：涉及代码改动时，给出 git stash / reset / revert / 手动删的选择，**不自动跑**

> 意图锁、任务硬约束、验收标准等"约束快照"文档**也归档**（不在回退目标里），因为新版本可能换约束。

# 归档范围（按当前 phase → 目标 phase 决定）

> 所有路径基于需求文件夹 `docs/concord/<seq>_<name>_<tier>/` 下。

| 当前 phase | 目标 phase | 归档哪些子目录 | 保留哪些子目录 |
|---|---|---|---|
| 方案评审 | 需求确认 | `01规划/` | `00需求/` |
| 方案已定 | 需求确认 | `01规划/` | `00需求/` |
| 方案已定 | 方案评审 | `01规划/`（重做审核） | `00需求/` |
| 实施中 | 方案评审 | `02实施/` | `00需求/`、`01规划/` |
| 实施中 | 需求确认 | `01规划/`、`02实施/` | `00需求/` |
| 已实施 | 方案评审 | `02实施/` | `00需求/`、`01规划/` |
| 已实施 | 实施中 | `02实施/` 的批次/单测报告（**保留设计文档不动**） | `00需求/`、`01规划/` |
| 审查中 | 实施中 | `03审查/` | 其它全保留 |
| 审查中 | 更早 | 倒推归档 | 视情况 |
| 已完成 | 任一 | 同上 | 视情况 |

**`04总结/` 永不归档**（历史总结本身就有价值）。

# 归档动作（移动 = A 语义）

1. 在 `.concord/archive/` 下按"需求 guid + 阶段子目录"嵌套：
   ```
   .concord/archive/
     <guid>/
       <seq>_<name>_<tier>/
         01规划/
           2026-07-20_1430/
             00_方案评审_archived_2026-07-20_1430.md
             02_提案_archived_2026-07-20_1430.md
             03_设计_archived_2026-07-20_1430.md
             04_任务_archived_2026-07-20_1430.md
             01_意图锁与硬约束_archived_2026-07-20_1430.md
             _log.md     ← 记录：YYYY-MM-DD HH:MM 从 phase=X 回退到 Y，归档原因（用户原文摘录）
         02实施/
           2026-07-20_1430/
             ...
   ```
   - **第 1 层** `<guid>`：需求真实身份（标准 36 字符 UUID v4）—— 保证不同需求互不污染
   - **第 2 层** `<seq>_<name>_<tier>`：展示用——还原时知道是哪个需求
   - **第 3 层** 阶段子目录
   - **第 4 层** 时间戳
2. **`.concord/archive/` 本来就 `.gitignore` 不推远程**，占空间只占本地。
3. 时间戳格式 `YYYY-MM-DD_HHMM`（精确到分钟），避免同日多次回退冲突。
4. 不删除：旧的方案/设计/任务/批次记录/测试报告一律保留，仅换位置 + 加后缀。
5. **多需求并存时**：每个需求的回退独立归档（按 guid 隔离），互不干扰。

# 删除语义（`--delete`，B 语义，不推荐）

1. 直接 `rm` 范围内的所有文档。
2. 往 `.concord/archive/_rollback-log.md` 追加一行：
   ```
   ## YYYY-MM-DD HH:MM  guid=<guid>  seq=<seq>  name=<name>
   - 从 phase=X 回退到 Y
   - 删除：01规划/02_提案.md、01规划/03_设计.md、...
   - 原因：<用户原文摘录>
   ```

# 代码回退指引（不自动 git）

涉及业务代码改动的回退（IMPLEMENTING/IMPLEMENTED 阶段），只**告诉用户怎么选**，让用户自己跑：

| 场景 | 推荐命令 |
|---|---|
| 工作目录有未提交改动，想保留但回到上一次 commit 状态 | `git stash -u`（含 untracked 文件） |
| 实施已完成并 commit，但代码有 bug 想全部推翻重写 | `git reset --hard HEAD~N`（N = 实施涉及的 commit 数） |
| 多人协作分支，回退要保留历史 | `git revert <commit-hash>` |
| 工作目录有几个文件改坏了想还原 | 手动从备份恢复，或 `git checkout -- <file>`（未 add）/ `git restore --staged <file>` + `git checkout -- <file>`（已 add） |
| 想看实施前仓库长什么样 | `git show HEAD~N:<path>`（临时看，不改） |

# 流程（你是主 agent，请逐步执行）

## 入口 1：用户直接调 `/concord-rollback`

1. 参数解析
   - 无参 → 交互式：用 `AskUserQuestion` 问目标 phase（列出当前 phase 可回退到的合法目标）。
   - `to <phase>` → 校验 phase 合法、且比当前 phase 更早（在状态机中回退方向必须倒着走，不允许跳到未来的 phase）。
   - `--archive`（默认）/ `--delete` → 选归档语义。
   - `status` → 显示当前 phase、可回退目标、范围内目录清单，不执行任何动作。

2. 校验合法性
   - 目标 phase 必须是以下之一（**中文**）：`初始化` / `需求确认` / `方案评审` / `方案已定` / `实施中` / `已实施` / `审查中` / `已完成`
   - 目标 phase 在状态机有序列表中必须早于当前 phase：
     ```
     初始化 → 需求确认 → 方案评审 → 方案已定 → 实施中 → 已实施 → 审查中 → 已完成
     ```
   - 当前 phase = 已完成 时仍允许回退（极少用，但合法——比如审查后想重做实施）。

3. 确认（涉及文档移动 + 状态改动，必须二次确认）
   - 显示：
     - 当前需求：`<guid>` (`<seq>_<name>_<tier>`)，phase `<当前 phase>` → 目标 phase `<目标 phase>`
     - 即将归档的目录清单（含文件数）
     - 即将保留的目录清单
     - 代码改动是否涉及（`实施中`/`已实施` 回退到 `方案评审`/`需求确认` 时提示"代码改动请按 git 操作，详见下方指引"）
   - 用 `AskUserQuestion` 问你「确认执行？」选项：确认 / 取消。

4. 执行
   - 若 `--archive`（默认）：
     - 对每个被归档目录，在 `.concord/archive/<guid>/<seq>_<name>_<tier>/<stagedir>/<时间戳>/` 下建子目录。
     - 用 `mv` 把原文件移过去，加 `_archived_<时间戳>` 后缀。
     - 写 `_log.md`。
   - 若 `--delete`：
     - 用 `rm` 删除范围内所有文件。
     - 追加 `.concord/archive/_rollback-log.md`（含 guid/seq/name）。
   - **更新 `.concord/state.md`**：focus 需求的 `phase` 改目标、`pending` 改目标阶段默认的待办、`log` 追加。
   - **同步更新 `<name>.md` 元数据文档**：
     - `当前状态.阶段` → 改为目标阶段
     - `当前状态.last_updated` → 当前时间
     - `阶段流转历史` 表 → 追加新行（时间、阶段=回退后阶段、动作="rollback from X to Y"、备注=用户原因摘录）
     - `关联文档` → 如果有归档路径，可加注（可选）

5. 完成反馈
   - 报告：已归档到 `.concord/archive/<guid>/<seq>_<name>_<tier>/<stagedir>/<时间戳>/`（路径列表），或已删除（文件列表）。
   - 若涉及代码改动 → 输出 git 操作指引（见上表），明确说"未自动执行，请按需选择"。
   - 提示：现在处于 `<新 phase>`，下一步该做什么（按目标阶段的默认 pending 走）。

## 入口 2：`/concord` 自然语言触发

读 `.concord/state.md` 后，若用户输入命中「回退词」词表（见 `references/confirm-words.md`）：
- 中文：回退、回到、回退到、撤销、回到上一阶段、重新规划、重新需求、重新实施
- 英文：rollback、revert、undo、go back、start over
- "撤销实施"、"规划不对回退一下" 这类语义也算

动作：
1. 不按"修改类"处理（修改类是同阶段或回上一阶段优化，不是显式跨阶段回退）。
2. 不按"中止类"处理（中止是整个工作流终止，回退不是）。
3. 转交 `/concord-rollback` 等价流程：读 state 当前 phase → 列出可回退目标 → 让用户用 `AskUserQuestion` 选目标 phase → 进入入口 1 的步骤 3-5。

# 注意

- **不擅自 git 操作**：代码改动只能用户自己决定，Concord 只给指引。
- **不擅动 tier/seq/name**：回退不修改 `tier`（规模等级不回退）、不修改 `seq`（序号不动）、不修改 `name`（短名不动）——guid 永远不动。
- **`unit_tests` 不动**：用户曾选过"不写单测"的状态保留。
- **`00需求/` 默认不归档**：需求文档是基础事实，回退到 `需求确认` 时由用户决定要不要在 planner 引导下重写（不改就保留）。
- **归档不可逆**：移动后想找回旧版本从 `.concord/archive/<guid>/<seq>_<name>_<tier>/<stagedir>/<时间戳>/` 拷回即可；但如果用 `--delete`，原文就没了。
- **多次回退**：同一目录可被归档多次（每次建新的时间戳子目录），互不影响。
- **多需求并存**：回退只影响当前 focus 需求，其他活跃需求 entry 不动。