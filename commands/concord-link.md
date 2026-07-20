注册或扫描外部项目引用，让本项目的 AI 能参考其源码（如共享静态库、工具库）。

# 用法

```
/concord-link scan                                # 自动扫描同级目录的 git 项目
/concord-link <项目名>                             # 按名搜索（在 workspace_root 下找）
/concord-link <绝对路径>                           # 直接注册绝对路径（个人级）
/concord-link list                                  # 列出所有 linked 项目（项目级 + 个人级）
/concord-link remove <项目名>                      # 移除某个 linked 项目
```

# 文件位置（v0.4.0+ 双层）

```
docs/concord/linked-projects.md   ← 【项目级】只写项目名 + 用途，进版本库，团队共享
.concord/linked-projects.md        ← 【个人级】绝对路径，不进版本库，个人覆盖
```

**优先级**：个人级 > 项目级 > 警告未找到

# 子命令详解

## 1. `/concord-link scan`（**v0.4.0+ 新增**）

### 自动检测 workspace_root

```python
def detect_workspace_root(current_dir):
    """从当前项目往上找最近的 workspace 根（≥2 个 git 项目的父目录）"""
    current = current_dir
    while current.parent != current:  # 没到根
        parent = current.parent
        git_count = count_git_repos(parent)  # 数 parent 下 .git/ 目录数
        if git_count >= 2:
            return parent
        current = parent
    return None
```

### 流程

1. **检测 workspace_root**
   - 找不到（< 2 个 git 项目）→ 提示："未找到 workspace 根目录（需要同级 ≥2 个 git 项目）。请手动提供路径。"
   - 找到 → 显示 `workspace_root: <路径>`

2. **列出所有 git 项目**
   ```
   扫描 C:/Users/im_xlq/projects 下找到 7 个 git 项目：

     [✓] project-a        C:/Users/im_xlq/projects/project-a
     [ ] project-b        C:/Users/im_xlq/projects/project-b
     [✓] shared-lib       C:/Users/im_xlq/projects/shared-lib
     [ ] tools/codegen    C:/Users/im_xlq/projects/tools/codegen
     [ ] old-experiment   C:/Users/im_xlq/projects/old-experiment
     [ ] ...
   ```

3. **让用户勾选要加入 linked 的项目**（多选）
   ```
   选择要加入 linked-projects 的项目（多选）：
   > shared-lib, project-b
   ```

4. **写入 `docs/concord/linked-projects.md`**（项目级）
   ```markdown
   - name: shared-lib
     purpose: 共享代码库（提供 string/log/file 等基础工具）
   - name: project-b
     purpose: 兄弟项目（提供 X 接口）
   ```
   - **不写路径**——路径由 workspace_root 自动解析
   - **不写绝对路径**——团队共享，避免泄露个人目录

5. **报告**
   ```
   ✓ workspace_root: C:/Users/im_xlq/projects
   ✓ docs/concord/linked-projects.md 已更新（新增 2 个项目）
   ✓ 解析后路径：
     - shared-lib   → C:/Users/im_xlq/projects/shared-lib
     - project-b    → C:/Users/im_xlq/projects/project-b
   ```

### 失败处理

- **找不到 workspace_root**：提示用户提供路径，让用户用 `/concord-link <绝对路径>` 注册个人级覆盖
- **路径解析失败**（如项目被删除）：在 `/concord-link list` 中标红警告

## 2. `/concord-link <项目名>`（按名搜索）

按项目名搜索，**搜索范围 = workspace_root**：

1. 调用 `detect_workspace_root` 获取搜索根
2. 在 workspace_root 下查找目录名匹配的项目
3. 候选数 > 1 → 让用户选
4. 候选数 = 0 → 提示用户用绝对路径注册
5. 找到 → 验证是项目根（有 `.git/`、`.concord/`、或构建配置文件）
6. 询问类型/描述/关键词
7. 写入 `.concord/linked-projects.md`（个人级）

## 3. `/concord-link <绝对路径>`

直接注册绝对路径（个人级）：

1. 验证路径存在、是项目根
2. 询问类型/描述/关键词
3. 写入 `.concord/linked-projects.md`（个人级）

适用场景：
- 想临时链接 workspace_root 外的项目
- workspace_root 检测失败时手动加

## 4. `/concord-link list`

合并展示项目级 + 个人级 linked 项目：

```
📋 Linked Projects

项目级（docs/concord/linked-projects.md，团队共享）：
  ✓ shared-lib       workspace_root/shared-lib  [存在]
  ⚠ missing-proj     workspace_root/missing-proj  [路径不存在]

个人级（.concord/linked-projects.md，仅本机）：
  ✓ my-temp          C:/Users/me/sandbox/temp  [存在]
  ✗ old-path         D:/deleted/project  [路径不存在]
```

**健康检查**：
- ✓ = 路径存在，可访问
- ⚠/✗ = 路径不存在，标红警告
- ⚠ 项目级标 ⚠ 时，提示"该需求可能未 clone，或已被移动"

## 5. `/concord-link remove <项目名>`

- 优先从项目级（`docs/concord/linked-projects.md`）移除
- 也可指定 `--personal` 移除个人级
- 二次确认

# linked-projects.md 文件格式

## 项目级（`docs/concord/linked-projects.md`）

```markdown
# Linked Projects（项目级，团队共享）

> [TOC]
> 自动维护——由 /concord-link scan 写入
> 路径解析：workspace_root + 项目名（自动检测）

- name: shared-lib
  purpose: 共享代码库，提供 string/log/file 等基础工具
- name: project-b
  purpose: 兄弟项目，提供 X 接口
```

## 个人级（`.concord/linked-projects.md`）

```markdown
# Linked Projects（个人级，不进版本库）

> 仅本机配置，优先级高于项目级

| 名称 | 绝对路径 | 类型 | 描述 | 关键词 |
|---|---|---|---|---|
| my-temp | C:/Users/me/sandbox/temp | 源码参考 | 临时调试 | debug |
```

# 注意事项

- **项目级只写名字**——路径由 workspace_root 自动解析，避免团队共享时路径冲突
- **个人级才写绝对路径**——但 `.concord/` 整体被 gitignore，不泄露
- **不要复制外部项目代码进本项目**——只记录路径引用，AI 读到的就是磁盘最新版
- **改了外部项目无需更新本文件**——AI 自动读最新源码
- **AI 何时读 linked-projects**：当本项目代码引用了外部项目的 API/类型时，AI 自动读对应源码参考

# workspace_root 检测失败时的兜底

按用户设计：**不加 scan_paths、不加环境变量**——失败时直接提示用户手动加路径：

```
❌ 未找到 workspace 根目录
   检测规则：从当前项目往上扫，找 ≥2 个 git 项目的最近父目录
   你当前的情况：项目不在多项目 workspace 中

解决方案（任选其一）：
  1. 把本项目移到有 ≥2 个 git 项目的父目录下（如 ~/projects/）
  2. 用绝对路径手动注册：`/concord-link C:/path/to/external-project`
     （个人级，仅本机有效）
```

# 工作流集成

- `project-init` 阶段：建空的 `docs/concord/linked-projects.md`（项目级）
- `/concord-link scan` 任意时机可用
- `/concord-list` 列表里不直接展示 linked-projects，但 `/concord-link list` 可查
- agent 工作时：如发现当前任务依赖外部项目源码，会读 `linked-projects.md` 解析路径并参考
