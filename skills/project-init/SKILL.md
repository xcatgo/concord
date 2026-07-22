---
name: project-init
description: 当项目未接入工作流（无 .concord/ 目录或缺 project.md）时使用。按当前项目实际技术栈自动填充 .concord/project.md，并创建 Concord 工作流文档树。规划 agent 开工前检查到未初始化时自动触发。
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

### 2. 创建并填充 project.md（自动探测 + 人工核对）
- 直接在项目根创建 `.concord/project.md`（不调用外部 `openspec init`）
- 若 `.concord/` 目录不存在则先创建
- 写入**按当前项目实际内容填充过**的项目信息；不准把纯模板原样写出
- 对无法可靠推断的字段，保留 `<如...>` 占位符并加「待确认」注释，**不要编造**

### 3. 探测方法

1. 扫描项目根目录的标志性文件：
   - C/C++：`CMakeLists.txt`、`*.pro`、`*.pri`、`Makefile`、`meson.build`、`xmake.lua`
   - Java：`pom.xml`、`build.gradle`、`build.gradle.kts`、`settings.gradle`
   - Python：`requirements.txt`、`setup.py`、`pyproject.toml`、`Pipfile`
   - Go：`go.mod`、`go.sum`
   - Node.js：`package.json`、`package-lock.json`、`yarn.lock`、`pnpm-lock.yaml`
   - Rust：`Cargo.toml`、`Cargo.lock`
   - .NET：`*.csproj`、`*.sln`、`*.fsproj`
2. 若 `README.md` / `CLAUDE.md` 存在，先 `Read` 它们，提取技术栈、项目结构、构建测试命令。
3. 根据标志性文件和 README 推断：语言及版本、框架、构建工具、编译器/运行时、真实目录结构、构建与测试命令。
4. 推断不出时写「待确认：<占位符>」，不准留空或照抄模板示例。

### 4. project.md 输出模板

```markdown
# 项目信息

## 技术栈
- 语言：<根据标志性文件填写，如 C++17 / Java 21 / Python 3.12 / Go 1.22 / Node.js 20 / 其他。无法确定时写“待确认：<如 C++17>”>
- 框架：<根据项目文件或 README 填写；无则写“无 / 待确认”>
- 构建：<根据识别文件填写，如 CMake / qmake / Maven / Gradle / pip / Go modules / npm / 其他>
- 编译器 / 运行时：<如 MSVC / GCC / JDK / CPython / Node / 其他；从构建配置或 README 推断>

## 编码规范
- 命名风格：<团队约定 / Google / 其他；从 README/CLAUDE.md 提取；无则写“待确认：<如 Google>”>
- 语言专属约定：<如内存管理策略、错误处理风格、并发模型等；从 README/CLAUDE.md 提取；无则写“待确认”>

## 项目结构
- 已探测到的目录/模块：
  - src/：源码（若存在）
  - tests/：测试（若存在）
  - include/：头文件（若存在）
  - 关键模块：（列出通过目录/Glob 发现的核心模块及职责）
- 待补充：（无明确信息时保留此项）

## 构建与测试命令
- 构建：<如 cmake --build build；从 README/构建文件提取；无则写“待确认”>
- 测试：<如 ctest --test-dir build；从 README/构建文件提取；无则写“待确认”>

## 待用户确认
- 技术栈推断是否准确？
- 构建/测试命令是否正确？
- 编码规范是否需要补充？
```

- 写入前再次检查：如果文件内容里大面积仍是 `<如...>` 且没有任何实际值，说明探测失败，应停下来告诉用户无法自动推断，请用户手动补充。
- 完成初始化后，把 `project.md` 的要点摘要（已探测出的语言、框架、构建命令）返回给用户，请用户核对。

### 5. 创建文档目录（按需求级架构）
- 建 master 索引（`docs/concord/_requirements.md`，表头，无数据行；v0.4.0+ 改名，旧名 `_index.md` 弃用）：
  ```
  docs/concord/
  └── _requirements.md
  ```
- **不预先建 5 个子目录**——需求文件夹按需在 triage 时建（`docs/concord/<seq>_<name>_<tier>/00需求/...` 等）
- 同时创建 `.concord/archive/` 目录，用于存放已完成的变更归档快照
- **架构说明**：Concord 自 v0.4.0 起支持**多需求并存**——每个需求独立目录、独立状态机、独立 GUID。详见 `docs/lifecycle-architecture.md`。

### 6. 配置项目级权限放行（关键）
- **目的**：让 Concord 在 `.concord/` 下读写 `state.md` / `project.md` / `linked-projects.md`，以及在 `docs/concord/` 下读写需求文件夹（含 `<name>.md` 元数据文档）时**不再每次弹确认**。权限跟项目走、与 cc switch provider / 模型无关。
- **操作**：确保项目根 `.claude/settings.json`（项目级，注意不是用户级 `~/.claude/settings.json`）的 `permissions.allow` 含以下五条：
  ```
  "Read(/.concord/**)",
  "Edit(/.concord/**)",
  "Write(/.concord/**)",
  "Read(/docs/concord/**)",
  "Edit(/docs/concord/**)",
  "Write(/docs/concord/**)"
  ```
  - 项目根 `.claude/settings.json` 不存在 → 创建并写入上述 `permissions` 块。
  - 已存在 → 仅追加缺失条目，**不要覆盖**用户已有其他配置（在 `permissions.allow` 数组合并、去重）。
- **写法必须正确**：`/.concord/**` 和 `/docs/concord/**`（前导 `/` = 项目根相对）；不要写 `.concord/**`（缺 `/` 不匹配，这正是此前 state.md 改不动的根因），也不要 `**/.concord/**`（过度宽泛）。
- **为何放项目级**：codemoss 切 provider 时会重写用户级 `~/.claude/settings.json`，但**不碰项目级**；权限落在本项目级配置才稳，切任何 provider 都不丢。

### 7. 完成提示
- 告知用户：初始化完成，可开始输入需求
- 全局 agent 配置已就绪，本项目无需再配 agent
- 模型由 cc switch 全局管理，换模型在 cc switch 改
- 如需让 AI 参考其他项目（如工具库/共享静态库），用 `/concord-link <项目名或路径>` 注册，写入 `.concord/linked-projects.md`（仅本地，不提交）

## 项目信息文件探测速查表

| 语言/生态 | 识别文件 | 常见框架/构建工具 |
|---|---|---|
| C/C++ | `CMakeLists.txt` / `*.pro` / `*.pri` / `Makefile` / `meson.build` / `xmake.lua` | CMake / Qt(qmake) / Meson / Xmake / Make |
| Java | `pom.xml` / `build.gradle` / `build.gradle.kts` / `settings.gradle` | Spring / Spring Boot / Maven / Gradle |
| Python | `requirements.txt` / `setup.py` / `pyproject.toml` / `Pipfile` | Django / Flask / FastAPI / pip / poetry / uv |
| Go | `go.mod` / `go.sum` | 标准库 / Gin / Echo / 其他 |
| Node.js | `package.json` / `package-lock.json` / `yarn.lock` / `pnpm-lock.yaml` | Express / Nest / React / Vue / npm / yarn / pnpm |
| Rust | `Cargo.toml` / `Cargo.lock` | Cargo |
| .NET | `*.csproj` / `*.sln` / `*.fsproj` | ASP.NET Core / .NET SDK |
| 其他 | 无上述文件 | 按 README/CLAUDE.md 提取或询问用户 |

## 注意事项
- 全局 agent（~/.claude/agents/）一次配好所有项目通用，本项目不用再配 agent
- 模型由 cc switch 全局管理，换模型在 cc switch 改，不动 agent
- 本 skill 只在项目首次接入时执行，已初始化的项目不再触发
