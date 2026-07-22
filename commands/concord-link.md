注册或扫描外部项目引用，让本项目的 AI 能参考其源码（如共享静态库、工具库）。

# 用法（v0.4.0+ 默认 scan）

```
/concord-link                              # 【默认】扫描 workspace_root + 写入个人级 JSON
/concord-link <项目名>                     # 按名搜索（在 workspace_root 下找）→ 写入个人级 JSON
/concord-link <绝对路径>                   # 直接注册绝对路径（个人级）→ 写入 JSON
/concord-link list                         # 列出所有 linked 项目（项目级 + 个人级）
/concord-link remove <项目名>              # 移除某个 linked 项目（默认个人级，可用 --project 移除项目级）
```

# 文件位置（v0.4.0+ 双层）

```
docs/concord/CONCORD.md#外部项目引用    ← 【项目级】只写项目名 + 用途（MD），进版本库，团队共享
.concord/linked-projects.json      ← 【个人级】JSON dict（key=项目名），绝对路径，不进版本库
.concord/state.md                  ← frontmatter 新增 workspace_root 字段（个人全局配置）
```

**优先级**：个人级（JSON） > 项目级（MD） > 警告未找到

**为什么个人级用 JSON**：dict 形式（key=项目名）天然去重，机器读/写/合并都方便，不需要解析 markdown frontmatter。

**为什么 workspace_root 在 state.md**：个人配置统一集中（路由信息都在 state.md），避免 `.concord/` 下文件碎片化。

# 子命令详解

## 1. `/concord-link`（**v0.4.0+ 默认行为** = scan）

无参数调用 = 自动扫描 + 写入个人级 JSON。

### 流程

1. **检查 workspace_root**
   - 先读 `.concord/state.md` frontmatter 的 `workspace_root` 字段
   - **已有** → 直接用，不重新检测
   - **没有** → 调 `detect_workspace_root()` 自动检测

2. **自动检测 workspace_root**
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

3. **如果找不到 workspace_root（< 2 个 git 项目）**
   - 提示用户："未找到 workspace 根目录（需要同级 ≥2 个 git 项目）。"
   - 三个解决方案（任选其一）：
     1. 把本项目移到 ≥2 个 git 项目的父目录下
     2. 用 `/concord-link <绝对路径>` 手动注册个人级
     3. **直接编辑 `.concord/state.md` frontmatter，手动写入 `workspace_root: <路径>`**（适合固定 workspace 的用户）

4. **列出 workspace_root 下所有 git 项目**
   ```
   workspace_root: C:/Users/im_xlq/projects
   扫描找到 7 个 git 项目：

     [✓] project-a        C:/Users/im_xlq/projects/project-a
     [ ] project-b        C:/Users/im_xlq/projects/project-b
     [✓] shared-lib       C:/Users/im_xlq/projects/shared-lib
     [ ] tools/codegen    C:/Users/im_xlq/projects/tools/codegen
     [ ] old-experiment   C:/Users/im_xlq/projects/old-experiment
     [ ] ...
   ```
   - 已 linked 的（项目级 + 个人级）默认勾选

5. **让用户勾选要加入 linked 的项目**（多选）
   ```
   选择要加入 linked-projects 的项目（多选）：
   > shared-lib, project-b
   ```

6. **同时写三个文件**

   a. **`docs/concord/CONCORD.md#外部项目引用`**（项目级 MD，团队共享，只写名字）：
      ```markdown
      ## 外部项目引用
      - name: shared-lib
        purpose: 共享代码库（提供 string/log/file 等基础工具）
      - name: project-b
        purpose: 兄弟项目（提供 X 接口）
      ```
      - **不写路径**——路径由 workspace_root 自动解析
      - **不写绝对路径**——团队共享，避免泄露个人目录

   b. **`.concord/linked-projects.json`**（个人级 JSON，绝对路径）：
      ```json
      {
        "shared-lib": {
          "path": "C:/Users/im_xlq/projects/shared-lib",
          "type": "源码参考",
          "description": "共享代码库（提供 string/log/file 等基础工具）",
          "keywords": []
        },
        "project-b": {
          "path": "C:/Users/im_xlq/projects/project-b",
          "type": "源码参考",
          "description": "兄弟项目（提供 X 接口）",
          "keywords": []
        }
      }
      ```

   c. **`.concord/state.md` frontmatter**（首次检测时写入）：
      ```markdown
      ---
      workspace_root: C:/Users/im_xlq/projects
      focus_requirement: ...
      requirements: [...]
      ---
      ```

7. **报告**
   ```
   ✓ workspace_root: C:/Users/im_xlq/projects
   ✓ state.md frontmatter 已更新（首次写入 workspace_root）
    ✓ docs/concord/CONCORD.md#外部项目引用 已更新（新增 2 个项目）
   ✓ .concord/linked-projects.json 已更新（新增 2 个项目 + 路径）
   ✓ 解析后路径：
     - shared-lib   → C:/Users/im_xlq/projects/shared-lib
     - project-b    → C:/Users/im_xlq/projects/project-b
   ```

### 失败处理

- **找不到 workspace_root**：提示用户用 `/concord-link <绝对路径>` 注册个人级，或手动编辑 `state.md` frontmatter 写 `workspace_root`
- **路径解析失败**（如项目被删除）：在 `/concord-link list` 中标红警告

## 2. `/concord-link <项目名>`（按名搜索）

按项目名搜索，**搜索范围 = state.md frontmatter 的 workspace_root**：

1. 读 `.concord/state.md` frontmatter 的 `workspace_root`
   - 缺失 → 提示用户先跑 `/concord-link`（无参）初始化，或手动编辑 state.md
2. 在 workspace_root 下查找目录名匹配的项目
3. 候选数 > 1 → 让用户选
4. 候选数 = 0 → 提示用户用绝对路径注册（`/concord-link <绝对路径>`）
5. 找到 → 验证是项目根（有 `.git/`、`.concord/`、或构建配置文件）
6. 询问 type / description / keywords
7. **只写 `.concord/linked-projects.json`**（个人级，按名写绝对路径）

## 3. `/concord-link <绝对路径>`

直接注册绝对路径（个人级）：

1. 验证路径存在、是项目根
2. 询问 type / description / keywords
3. 写入 `.concord/linked-projects.json`（个人级）

适用场景：
- 想临时链接 workspace_root 外的项目
- workspace_root 检测失败时手动加

## 4. `/concord-link list`

合并展示项目级 + 个人级 linked 项目：

```
📋 Linked Projects

项目级（docs/concord/CONCORD.md#外部项目引用，团队共享）：
  ✓ shared-lib       workspace_root/shared-lib  [存在]
  ⚠ missing-proj     workspace_root/missing-proj  [路径不存在]

个人级（.concord/linked-projects.json，仅本机）：
  ✓ my-temp          C:/Users/me/sandbox/temp  [存在]
  ✗ old-path         D:/deleted/project  [路径不存在]
```

**健康检查**：
- ✓ = 路径存在，可访问
- ⚠/✗ = 路径不存在，标红警告
- ⚠ 项目级标 ⚠ 时，提示"该需求可能未 clone，或已被移动"

## 5. `/concord-link remove <项目名>`

- 默认从个人级（`.concord/linked-projects.json`）移除——删除该 key
- `--project` → 从项目级（`docs/concord/CONCORD.md#外部项目引用`）移除
- 二次确认

# 配置文件格式

## 项目级（`docs/concord/CONCORD.md#外部项目引用`，保留 MD）

```markdown
# Linked Projects（项目级，团队共享）

> [TOC]
> 自动维护——由 /concord-link 写入
> 路径解析：workspace_root + 项目名（来自 .concord/state.md frontmatter）

- name: shared-lib
  purpose: 共享代码库，提供 string/log/file 等基础工具
- name: project-b
  purpose: 兄弟项目，提供 X 接口
```

**为什么项目级仍用 MD**：人类可读、git diff 友好、代码评审方便。

## 个人级（`.concord/linked-projects.json`，JSON dict）

```json
{
  "shared-lib": {
    "path": "C:/Users/im_xlq/projects/shared-lib",
    "type": "源码参考",
    "description": "共享代码库，提供 string/log/file 等基础工具",
    "keywords": ["string", "log", "file"]
  },
  "my-temp": {
    "path": "C:/Users/me/sandbox/temp",
    "type": "源码参考",
    "description": "临时调试",
    "keywords": ["debug"]
  }
}
```

**格式约定**：
- **顶层是 dict（对象）**，**key = 项目名**（与项目级 MD 的 name 字段一致）
- value 包含 4 个字段：
  - `path` (string, 必填)：绝对路径
  - `type` (string)：类型，如"源码参考"/"共享库"/"工具"
  - `description` (string)：用途描述
  - `keywords` (array of strings)：检索关键词
- **dict 形式天然去重**——同名项目不会被重复注册

## `state.md` frontmatter（新增 workspace_root）

```markdown
---
workspace_root: C:/Users/im_xlq/projects
focus_requirement: 550e8400-e29b-41d4-a716-446655440000
focus_phase: 需求确认
requirements: [...]
---
```

**为什么 workspace_root 在 state.md**：
- 个人配置统一集中（路由信息都在 state.md）
- 避免 `.concord/` 下文件碎片化
- 手动编辑方便——直接打开 state.md 加一行

# 注意事项

- **项目级只写名字**——路径由 workspace_root 自动解析，避免团队共享时路径冲突
- **个人级 JSON 写绝对路径**——但 `.concord/` 整体被 gitignore，不泄露
- **workspace_root 优先读 state.md frontmatter**，没有才自动检测
- **不要复制外部项目代码进本项目**——只记录路径引用，AI 读到的就是磁盘最新版
- **改了外部项目无需更新本文件**——AI 自动读最新源码
- **AI 何时读 linked-projects**：当本项目代码引用了外部项目的 API/类型时，AI 自动读 JSON（个人级优先）或 MD（项目级）解析路径并参考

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
  3. 直接编辑 .concord/state.md frontmatter，手动写入：
     ---
     workspace_root: C:/path/to/your/workspace
     ...
     ---
```

# 工作流集成

- `project-init` 阶段：建空的 `docs/concord/CONCORD.md`（含项目信息/模型配置/外部项目引用/需求索引四节）
- `/concord-link`（无参）默认 scan，任意时机可用
- `/concord-list` 列表里不直接展示 linked-projects，但 `/concord-link list` 可查
- agent 工作时：如发现当前任务依赖外部项目源码，会读 `linked-projects.json`（个人级优先）或 `CONCORD.md#外部项目引用`（项目级）解析路径并参考
