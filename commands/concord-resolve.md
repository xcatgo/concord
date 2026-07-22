自动检测并解决需求文件夹的 **seq 冲突**。基于 guid 判定真实身份——guid 不同的视为不同需求，仅 rename seq 文件夹，**guid 永不动**。

# 核心原则

- **guid = 真实身份**（绝对唯一，工具生成，**永不动**）
- **seq = 展示序号**（可能重复，冲突时可改）
- **name = 短名**（可改）

seq 冲突 = 两个需求有相同 `<seq>_<name>_<tier>` 文件夹名。**解决思路**：根据 guid 判定它们其实是不同需求，给其中之一分配新 seq，**不动 guid**。

# 触发场景

- 多人协作 git merge 后产生 `0000-水印功能/` 同名冲突
- 跨项目复制需求时 seq 重号
- 手动建了同 seq 文件夹
- 任何"看到两个相同的 seq 名字"时

# 不依赖 git

git 当然能合并（标记冲突让用户解决文件级冲突），但**seq 冲突不是 git 的事**——是 `docs/concord/` 下文件夹重名。`/concord-resolve` 专门处理这个。

# 用法

```
/concord-resolve                  自动扫描并报告冲突（不执行）
/concord-resolve apply            自动扫描 + 修复冲突
/concord-resolve status           只看状态（每个 entry 的 guid/seq/name 完整信息）
/concord-resolve fix <guid>       修复指定 guid 的冲突（给该 entry 分配新 seq）
```

# 你是主 agent，请逐步执行

## 1. 扫描冲突

扫 `docs/concord/` 下所有 `NNNN_*` 目录，提取每个的 seq（4 位数字前缀）。

判定冲突：
- 两个或以上目录有**相同 seq**（如 `0000-水印功能/` 和 `0000-水印功能/`）→ seq 冲突
- **不判定** name 重复为冲突（name 改了但 seq 变了是正常改名，不算冲突）

## 2. 读取每个冲突的 guid

对每个冲突目录：
1. 读 `docs/concord/<seq>_<name>_<tier>/00需求/00_需求确认.md` 的 frontmatter
2. 提取 `guid` 字段（如果 frontmatter 缺失则读 `.concord/state.md` 找对应 seq-name 的 entry 取 guid）
3. 读 `.concord/state.md` 的 `requirements[]` 列表，对比 guid 列表

## 3. 判定

- **guid 不同** → 视为"不同需求，只是 seq 撞了" → 需要重命名
- **guid 相同**（理论上不可能，但防御性处理）→ 视为"同一需求的重复条目" → state.md 重复 entry 删一个

## 4. 修复（仅 `apply` 子命令）

按以下顺序处理每组冲突：

1. **保留第一个 entry**（按文件名字典序，最小 seq-name）作为锚点
2. **其他 entry 重新分配 seq**：
   - 取 `docs/concord/` 下**所有**目录的最大 seq（避免重复）
   - 新 seq = 最大 + 1
    - 例：现有 `0000`, `0001`, `0002`；冲突两个都叫 `0000_水印功能_M` → 第二个新 seq = `0003`
 3. **rename 文件夹**：`0000_水印功能_M/` → `0003_水印功能_M/`（用 `mv`）
 4. **同步 seq 字段**（**只改 seq，不动 guid**）：
    - `.concord/state.md` requirements[] 里该 entry 的 `seq` 字段
    - `docs/concord/CONCORD.md` 需求索引节中该行的 `seq` 列
    - `docs/concord/0003_水印功能_M/00需求/00_需求确认.md` frontmatter `seq` 字段
   - 文档内文**不改**（`# 需求确认：<一句话需求>` 不带 seq）
5. 重复直到所有冲突解决

## 5. 报告

输出格式：
```
📋 冲突解决报告

检测到 N 组冲突：

组 1：seq 0000 冲突
  - docs/concord/0000-水印功能/   guid=550e8400-e29b-41d4-a716-446655440000  (保留)
  - docs/concord/0000_水印功能_M/   guid=7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a  → 重命名为 0003_水印功能_M

操作：
  ✓ mv 0000_水印功能_M/ → 0003_水印功能_M/   (guid=7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a)
  ✓ state.md: 7d444840-9dc0-4d43-b8dd-0f5b1c4f5d2a entry seq 0000 → 0003
  ✓ CONCORD.md#需求索引：对应行 seq 列同步
  ✓ 0003_水印功能_M/00需求/00_需求确认.md frontmatter seq 同步

完成。guid 字段未动。
```

# 注意事项

- **不动 guid**：guid 是真实身份，绝对不动
- **不动 name**：除非用户明确要求改名（用 `/concord-list` 走"改名"流程）
- **不动文档内文**：只改 frontmatter 和 state.md / index.md 的 seq 字段
- **不动 tier/phase/started_at/last_updated**：只改 seq
- **不动 .concord/archive/**：归档目录独立命名空间，不参与 seq 冲突
- **git 冲突标记**（`<<<<<<<` `=======` `>>>>>>>`）由用户自己处理，本命令不触碰
- **预防式优先**：日常新建需求时 `triage` 阶段已自动避让 seq 重复（找空位），本命令主要用于**历史脏数据**清理

# 何时调用

- **建议时机**：多人协作 merge 后、跨项目复制需求后、手动看到重复 seq 时
- **不建议时机**：triage 阶段（已自动避让）、commit 前（与 git 操作混在一起）

# 状态保持

执行后：
- focus 需求**不动**（除非 focus 本身在冲突组中且被重命名 → 焦点自动跟随新 seq）
- log 追加一行 `YYYY-MM-DD HH:MM 自动解决 N 组 seq 冲突`
- 不动其他 entry
