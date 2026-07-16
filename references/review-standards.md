# Concord 内置代码审查规范（默认）

> 本规范**与具体代码格式无关**（不规定缩进、括号风格、命名大小写等），只关注正确性、健壮性、安全与可维护性等实质问题。
> 覆盖通用维度与多种主流语言的常见关注点。团队自定义规范见 `review-standard` skill。
>
> **team 规范默认不存在**：最高优先级的 team 规范 `~/.claude/usr/review-standards/_team.md` 由用户自行创建，未创建时本文件即为生效规范。用户自定义规范（项目 `.concord/review-standards.md` 或全局覆盖）作为补充层。

## 通用维度（所有语言适用）
1. **正确性**：逻辑是否正确；边界条件（空 / 单元素 / 极大极小 / 越界）是否处理；分支与循环终止条件。
2. **错误处理**：错误是否被显式处理而非吞掉；异常粒度是否合适；失败路径是否清理资源。
3. **资源管理**：文件 / 连接 / 锁 / 句柄等是否成对获取与释放；异常或提前返回时是否泄漏。
4. **并发与线程安全**：共享状态是否有保护；是否存在竞态、死锁、数据竞争；跨线程对象生命周期。
5. **安全**：输入校验；注入（SQL / 命令 / 路径 / 模板 / XSS）；密钥与凭证是否硬编码；反序列化与外部数据信任边界。
6. **接口与契约**：公共 API 的入参 / 返回值 / 错误语义是否清晰稳定；是否破坏已有调用方兼容性。
7. **依赖与供应链**：是否引入不必要依赖；依赖来源与版本是否可信；是否保留锁文件。
8. **测试覆盖**：关键路径与边界是否有测试；测试是否稳定可重复。
9. **可维护性**：函数 / 模块职责是否单一；重复代码；魔法数字 / 字符串；过度复杂。
10. **性能**：是否存在明显瓶颈（热路径不必要分配 / 拷贝、N+1 查询、同步阻塞 IO）。

## 语言专属关注点

### C / C++
- **内存管理**：优先 `std::unique_ptr` / `std::shared_ptr` + `make_unique` / `make_shared`，避免裸 `new` / `delete`；遵循 RAII（构造即获取、析构即释放），自定义删除器管理非内存资源；需要复制/移动语义时遵循 Rule of Five，能默认就 `= default`，不该复制/移动就 `= delete`；禁止裸指针跨函数传递（用引用或 `std::optional` 表达可选）。
- **未定义行为**：有符号整数溢出（索引优先用 `size_t` + `std::ssize()` 安全比较）、空指针解引用、迭代器/引用在容器修改后失效、返回局部变量的引用、对齐、数组越界、有符号/无符号混用。
- **类型与转换**：整数溢出/截断、窄化转换、`reinterpret_cast` / 强制转换的必要性、const 正确性。
- **异常安全**：基本/强/不抛保证；析构函数不抛；`catch` 用引用；构造函数异常泄漏。
- **并发**：数据竞争、锁顺序导致的死锁、条件变量误用、`volatile` 不做同步。
- **整数与敏感数据**：算术溢出（尤其 `malloc` 大小计算）、符号混用；密钥/密码不明文驻留内存（用安全擦除）。
- **可移植性**：字节序、对齐、路径分隔符硬编码、类型大小假设（`int` 非恒 32 位）、编译器扩展（GCC `__attribute__` 等）。
- **工具链**：启用 `-Wall -Wextra -Werror`；静态分析（clang-tidy / Cppcheck / PVS-Studio）；动态分析（ASan / TSan / Valgrind）。

### Java
- **空安全**：NPE 风险点（链式调用、自动拆箱、外部数据）；`equals` 用 `"常量".equals(变量)` 顺序；`Optional` 用于返回值（非参数），取用 `orElseThrow()` / `orElseGet()` 而非 `get()`；`Objects.requireNonNull()` 做入参校验；集合返回空集合而非 `null`。
- **异常**：不吞异常（空 `catch` / `catch (Exception|Throwable)`）；保留原异常链（`cause`，不丢栈）；不在 `finally` 中抛异常掩盖原异常；异常不用于控制流；受检异常在边界声明。
- **资源**：`try-with-resources` 管理 `Stream` / `Reader` / `Connection` / `Statement` / `ResultSet`；线程池 `shutdown()`；避免 `finally` 手动 `close()` 产生的 suppressed 异常。
- **并发**：共享可变状态加锁；`volatile` 仅用于简单标志；双重检查锁定须配 `volatile`；`ConcurrentHashMap` 替代 `synchronizedMap`；优先不可变对象跨线程共享；不在构造器中泄露 `this`；`Collections.synchronized*` 的粒度。
- **相等性**：`equals` / `hashCode` 成对实现；可变字段作 `Map` 键；包装类型一致性（避免拆箱 NPE）。
- **集合与泛型**：不用裸类型；钻石符 `new ArrayList<>()`；`List.of()` / `Set.of()` / `Map.of()` 表达不可变；恰当集合类型；`removeIf` 替代迭代中 `remove`（避免 `ConcurrentModificationException`）；`parallel stream` 谨慎。
- **现代特性**：`Stream`（无副作用）、`record`、`sealed`、`pattern matching for instanceof`、文本块、`var`、switch 表达式。
- **内部状态保护**：构造器/取值返回可变引用时做防御性拷贝（`new ArrayList<>(list)`）。
- **安全**：反序列化信任边界；SQL/JSON/XML 注入；`PreparedStatement` 参数化。

### Python
- **None 处理**：可能为 `None` 的对象未判空；链式属性/方法访问。
- **异常**：`bare except` / `except Exception` 吞错；丢失原异常链（用 `raise NewError() from e`）；异常不用于控制流；EAFP 优于 LBYL。
- **可变默认参数**：`def f(x=[])` 导致跨调用状态共享。
- **闭包与延迟绑定**：循环中的 `lambda` / 默认参数绑定陷阱。
- **资源管理**：`with` 管理文件/连接/锁；异常路径泄漏；`tempfile` 模块；大文件分块而非整读。
- **并发**：`asyncio` 中混用阻塞调用阻塞事件循环；线程共享可变状态；锁用 `with lock`。
- **类型与依赖**：关键接口加类型提示，`mypy` 通过；`pip` 依赖锁定版本（lock）；从不可信源 `pickle` / `eval` / `exec`。
- **Pythonic 写法**：推导式/生成器、`enumerate` / `zip`、`pathlib.Path` 替代 `os.path`、标准库（`json` / `datetime` / `logging` 而非 `print`）、`dataclass` / `namedtuple`、`collections`（`deque` / `Counter` / `defaultdict`）、深浅拷贝（`list.copy()` vs `copy.deepcopy()`）。
- **安全**：SQL 注入用参数化；模板注入；`subprocess` 拼接命令；硬编码密钥；用 `Bandit` 扫描。
- **性能**：大列表 `O(n)` 查找改 `set`；循环 `+` 拼接字符串改 `join()`；大 payload 的 `json` 解析阻塞。
- **依赖与导入**：避免 `from x import *`；循环导入（必要时抽到第三模块）；优先标准库而非自造。

### Node.js / JavaScript
- **异步**：回调/Promise 错误是否被处理；未处理的 Promise rejection（新版会终止进程）；遗漏 `await`；`async` 函数内 `forEach` 不等待（改用 `Promise.all` + `.map()`）；独立调用应并行 `Promise.all`；未 `await` 的 Promise 要挂 `.catch()`。
- **事件循环**：热路径避免 `readFileSync` / `writeFileSync` 等同步阻塞；大 `JSON.parse` / `stringify` 阻塞；CPU 密集任务用 `worker_threads`；大循环分块。
- **null / undefined**：松散相等 `==` 的意外；恰当使用可选链 `?.` / 空值合并 `??`。
- **this 与原型**：回调中 `this` 丢失；原型链误用。
- **错误处理**：集中错误处理（`next(err)` / 错误处理中间件）；自定义 `Error` 子类带 `statusCode`；区分 operational（预期）与 programmer（bug）错误；不吞编程错误；注册 `unhandledRejection` / `uncaughtException` 处理器并优雅关闭；不向客户端暴露内部错误细节。
- **依赖与安全**：`npm audit`；锁文件（`npm ci`）；Helmet；输入校验（JSON Schema）；参数化查询（ORM/ODM）；密码用 `bcrypt` / `scrypt`；JWT 验签名+过期；速率限制；避免 `eval` / 危险正则（ReDoS）；限制 payload 大小；ESM/CommonJS 一致；用 `let` / `const` 不用 `var`；`===` 不用 `==`。
- **模块系统**：项目统一 CommonJS 或 ESM，避免混用导致运行时 `undefined` / `ReferenceError`；避免循环依赖；内部模块用相对路径。
- **资源**：流正确 `destroy`；连接池不泄漏；处理 `ECONNRESET` 等网络错误。
- **安全**：用户输入拼接命令/SQL/HTML（注入、XSS）；密钥写入代码或前端；CORS / 鉴权遗漏；敏感数据入 `.env` 不入代码。

### Go
- **错误**：不忽略 `err`（不用 `_` 丢弃）；返回语义清晰——`(result, nil)` / `(nil, err)`，避免 `(nil, nil)` 与 `(result, err)`；`fmt.Errorf("...: %w", err)` 包裹上下文；sentinel errors（`var ErrNotFound = errors.New(...)`）；自定义错误实现 `Error() string`；`panic` 仅用于不可恢复；`recover` 仅用于 `defer` 边界。
- **nil**：nil 指针解引用；nil 接口（值为 nil 但类型非 nil）误判；`map` 未初始化即写入；返回 nil slice 后直接 append（逻辑错误）；函数内 append 却不返回新 slice。
- **并发**：goroutine 泄漏（无退出路径）；`context` 作首参 `func(ctx, ...)`；循环/阻塞前检查 `<-ctx.Done()`；channel 由**发送方**关闭，避免重复关闭；`select` 配 `default` / `timeout` 防死锁；`WaitGroup` 协调而非 `sleep`；共享状态用 `Mutex` / `RWMutex`（保护所有访问）；`sync.Map` 仅特定场景；`go test -race` 检测数据竞争。
- **defer**：循环中 `defer` 导致延迟释放（资源累积）；`defer` 与命名返回值的互动；创建 `context` 后紧跟 `defer cancel()`。
- **接口**：勿过早抽象；入参接接口、出参返具体；接口由消费者定义；不为测试造接口。
- **资源**：文件/连接 `Close()`；`rows` 耗尽并关闭；`context` deadline 防悬挂；`slice` 已知大小时 `make([]T, 0, n)` 预分配。
- **结构与可读性**：早返回扁平化（避免 `else after if err != nil`）；小作用域声明变量；拒绝 `util.go` / `misc.go` 兜底文件；按重要性排序声明；语义命名（避免 `userMap` / `idStr`）；注释解释 why 而非 what；`go vet` / `golangci-lint` 通过；表驱动测试。
- **安全**：handler 用 `r.Context()` 而非 `context.Background()`；JSON 反序列化先校验长度与结构；外部输入校验防 panic；`govulncheck` 查依赖漏洞。
