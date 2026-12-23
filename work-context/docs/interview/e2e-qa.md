# 端到端测试实现细节 · 面试问答

> 用法：先看 [e2e-flow.md](e2e-flow.md) 建立全貌，再用这里的问答练细节。回答按“结论 → 为什么 → 例子”组织。素材来自 E2E 测试仓库文档（截至 2026-12-23）与工作沉淀；与仓库代码冲突时以仓库为准。

## 0. 先背两段话

**30 秒版**

我负责 DeliveryAI 的端到端质量保障体系。仓库分成 `api-e2e`、`ui-e2e` 和 `cmd/e2ectl`：API 侧用 Go、Ginkgo v2 和 Gomega 调公开接口，UI 侧用 Markdown 自然语言用例加 `agent-browser` 两段式执行。每次运行都要落到唯一 RunID、证据、清理账本和固定报告；测试事实 `FINAL_VERDICT` 和发布判断 `RELEASE_DECISION` 分开，只有带本轮证据的 `confirmed_product_bug` 阻塞发布。

**2 分钟版**

这套体系分四层：事实源、执行、证据、判定。事实源包括钉版 IDL、Action scope、环境变量 registry、Ginkgo labels 和 UI manifest/profile；执行层跑 API、UI、固定质量门禁 DAG 和定时拨测；证据层保存 JUnit/JSON、截图、日志、fixture/cleanup 账本；判定层汇总测试状态、失败归因和发布判断。

API 侧通过 Manager 服务端签名凭据、EndUser 用户级访问令牌（Cookie 兜底）调用公开接口，真实环境用例带 `e2e` build tag，写操作要过登记环境、固定测试空间和 `E2E_ALLOW_WRITE=true` 三重门禁。UI 侧因为用例是自然语言，调度器不能直接 exec 一个 Agent，所以用 `--emit-plan` 生成指令包，由执行 Agent 操作真实页面并 `emit-result` 回传，最后 `--collect` 统一校验和汇总；`emit-plan` 绝不产出 PASSED，缺结果记 BLOCKED，伪造 PASSED 或证据越界记 FAILED。

质量门禁是固定 DAG：`gate-static-readonly → (gate-write ∥ gate-l3) → gate-journey → gate-aggregate`。required 节点只有 PASSED 放行，NOT_RUN、缺证据、旧证据、未知状态都 fail-closed。报告由固定 renderer 生成并校验 manifest；探针用 `run-probe.sh` 做锁、陈旧锁、抖动、退出码和 SLO 趋势，按 `shadow → warn → block` 晋级。当前 API 核心 P0 可执行，UI 核心部分可执行，报告可用，发布判断有条件可用，稳定性准入还没完成。

## 1. 定位与边界

### Q1. 一句话讲清楚 DeliveryAI E2E 是什么？

它是一套面向发布准入的系统级质量保障体系：用公开 API、真实浏览器和固定质量门禁验证核心用户链路，把每条结论绑定到明确的提交、用例、运行结果、证据和归因。

### Q2. E2E 和单元测试、集成测试是什么关系？

三者解决不同层的问题，不能互相替代：

| 层级 | 主要验证 | 在 E2E 里的边界 |
|---|---|---|
| 单元测试 | 函数、状态机、纯逻辑 | E2E 不重复测内部实现 |
| 集成测试 | 服务、数据库、队列、外部依赖 | E2E 只从公开入口观察结果 |
| E2E | 真实产品链路的用户可观察行为 | 关注创建、执行、状态、产物和清理的完整闭环 |

### Q3. 为什么 API E2E、UI E2E、Manager API、CLI Bot 要分开？

它们的入口、身份和可观察行为不同。EndUser API 验证公开接口契约，Manager API 验证管理控制面，EndUser UI 验证真实页面交互和刷新回显，CLI Bot 验证公开 Bot 入口受理和对象关联。API 通过不能替代 UI 通过，UI 通过也不能证明内部接口契约完整。

### Q4. 为什么不在生产环境跑 E2E？

生产环境有真实用户和数据，写入、删除、OAuth 解绑、消息发送等操作不可控；E2E 还会创建大量测试资源。仓库只允许登记的共享测试环境，并在请求前校验目标环境、Host 和测试空间；任何未登记目标或非测试站 Host 都直接阻断。

### Q5. 为什么 Manager UI 不在 UI E2E 里？

当前 UI E2E 只覆盖 EndUser 页面，Manager 管理端由 Manager API E2E 验证。这样可以把页面自动化的成本集中在用户核心链路，同时用 API 覆盖管理控制面的契约。若后续要验证 Manager 页面，应单独建套件，不混进 EndUser manifest。

### Q6. 什么是“同对象业务闭环”？

同一个业务链路里的 Conversation、Task、WorkflowInstance、节点、产物和清理必须能互相关联。例如需求链路必须证明 `Chat → 真实 Task → WorkflowInstance → 全部节点终态 → 产物`，不能拿一个 Chat 的成功和另一个独立任务的产物拼成“通过”。

## 2. 架构与仓库

### Q7. 仓库分哪几层？

| 层 | 组件 | 职责 |
|---|---|---|
| 事实源 | IDL pin、Action scope、EnvRegistry、Ginkgo labels、UI manifest/profile | 定义可执行范围和配置边界 |
| 执行 | API Ginkgo suites、UI agent-browser runner、quality-gate DAG、probe | 运行真实检查，不制造结果 |
| 证据 | JSON/JUnit、截图、日志、fixture/cleanup 账本 | 证明提交、环境、对象、步骤和结果 |
| 判定 | node adapter、aggregate、report renderer、SLO gate | 区分测试事实、故障归因和发布决策 |

### Q8. 主要目录各管什么？

- `api-e2e/`：Go + Ginkgo API E2E、配置、质量门禁、报告和拨测；子目录有 `client/`、`config/`、`cases/`、`qualitygate/`、`contracts/`、`cmd/`。
- `ui-e2e/`：EndUser 自然语言 UI 用例、manifest/profile、结果契约和 `agent-browser` 执行脚本。
- `docs/`：架构、上手、核心范围、覆盖、环境和当前状态。
- `scripts/`：仓库级离线 CI 和文档治理检查。

### Q9. 为什么用 Go + Ginkgo v2 / Gomega？

API E2E 需要强类型请求/响应、超时、异步等待、标签筛选和结构化报告。Ginkgo 的 `SpecContext`、`SpecTimeout`、`Eventually`、`Serial` 和 labels 适合 API 套件；JUnit / Ginkgo JSON 可以直接进入质量门禁和固定报告。普通 `go test ./...` 只跑离线测试，真实用例用 `e2e` build tag 隔离。

### Q10. 为什么 UI 用例用 Markdown 自然语言，不用选择器脚本？

页面细节变化快，写死 CSS 选择器和坐标会让维护成本很高；自然语言用例更适合让具备浏览器能力的 Agent 按可见名称、无障碍名称和页面状态执行，也方便产品和测试共同评审。代价是执行结果必须靠严格的结果契约、证据和清理校验来兜底，不能只相信 Agent 的自报结论。

### Q11. 什么是 manifest 和 profile？

`manifest` 是 UI 用例的完整队列，登记每个用例的 ID、文件、顺序和元数据；`profile` 是固定子集，用于核心链路、专项或夜间回归。`emit-plan` 按 manifest/profile 选用例，`collect` 必须复用相同的选择条件，否则会把“没计划”误判成“缺结果”。

### Q12. 为什么一条 Markdown 文件只写一个场景？

这样每条用例都有独立 ID、独立结果、独立证据和独立清理，失败时能精确定位；同一条用例里塞多个场景会让“部分通过”难以表达，也容易在清理和重试时互相影响。

### Q13. 为什么要有固定报告，不直接看日志？

日志适合排查，不适合做发布判断。固定报告把结构化输入、测试结果、链路、异常归因和证据链接收口到统一模板，并由 renderer 生成 HTML 和 manifest；manifest 记录输入、模板和 HTML 的 SHA-256，校验器重新渲染并逐字节比对，避免手改报告或复制旧报告。

## 3. 环境、认证与隔离

### Q14. 支持哪些环境？

仓库登记的环境包括 `stg`、`pre`，`test` 作为历史别名兼容；`local` 用于本地服务和测试数据库。非敏感配置按环境放在 `config/environments/<env>.yaml`，敏感值放在被 gitignore 的 `<env>.secrets.env` 或由执行环境注入。未登记目标、非测试站 Host、非指定测试空间都要在请求前阻断。

### Q15. 写操作为什么要过三重门禁？

写操作会创建、修改或删除真实资源。第一层是登记环境，第二层是环境 YAML 中的固定测试空间，第三层是显式 `E2E_ALLOW_WRITE=true`。三层都满足才允许执行，避免误连其他环境、误写共享空间或测试脚本意外产生写入。

### Q16. Manager 和 EndUser 的认证有什么区别？

Manager 使用服务端签名凭据；EndUser 默认使用用户级访问令牌，只有令牌不可用时才回退 Cookie。Cookie 和令牌只能设置一个。Account ID 缺省时由 `/api/sso/me` 推导；认证是否有效以实时 `/api/sso/me` 和 `ListProducts` 为准，不靠历史签发时间判断。

### Q17. 为什么用户级访问令牌是默认通道，Cookie 只是兜底？

用户级访问令牌（PAT）适合自动化和权限收敛；Cookie 依赖浏览器 SSO 会话，容易过期且包含敏感会话信息。令牌只通过环境变量或临时 0600 配置注入，不放进命令行参数；UI runner 还把 Authorization 限定在配置中的 DeliveryAI API/UI origin，避免跨域发送。交互式 Token 创建 / 轮换类用例会拒绝 AAT，需要 Cookie / SSO 身份单独执行。

### Q18. 401/403 和 5xx、超时怎么归类？

401/403、凭据缺失、Cookie/令牌过期或账号不匹配属于环境或认证阻塞，记 `BLOCKED/auth`；5xx 和超时先记 `BLOCKED/network` 并继续取证。未知 5xx 不能自动当产品问题，也不能靠单次超时直接下结论。

### Q19. 怎么防止凭据进入日志、报告和截图？

凭据只由执行环境或 ignored 的 secrets 文件注入；日志、报告和截图说明禁止输出 Cookie、用户级访问令牌、服务端签名凭据、Token、签名 URL 和原始 Header；客户端和脚本做脱敏；认证文件权限受限并在结束后删除。不能通过打开 shell trace、打印请求头或把 token 拼进命令参数来“方便排查”。

### Q20. 资源隔离和清理怎么做？

每轮使用唯一 RunID，所有写入资源名称携带 RunID；创建成功后立即登记 cleanup，结束时按逆序清理，只删除本轮创建的对象。共享前置在使用期间不删除，只有用例明确授权时才恢复原状态；没有删除能力的对象记录精确 ID、状态和风险，清理失败与业务结果分开保留。

### Q21. 为什么修改环境配置后有时测试没生效？

Workflow Instance Node 使用创建时保存的环境变量快照。修改环境管理配置不会自动影响已有 Sandbox；需要刷新节点快照并重新执行，必要时新建 Sandbox。否则测试看到的还是旧环境，结果不可信。

## 4. API E2E 与 Action 覆盖

### Q22. 一次 API E2E 怎么跑？

先读分环境配置和 EnvRegistry，做 preflight（环境、凭据、写开关、测试空间）；然后 Manager 服务端签名客户端或 EndUser Client 发请求；Ginkgo 用例做业务断言和清理；输出 JUnit / Ginkgo JSON；节点归因和 aggregate 再生成 summary 和报告输入。

### Q23. 为什么 `Do` 只接受相对路径？

防止用例绕过 base URL 访问任意地址或把凭据发到错误域名；相对路径统一由 Client 拼接当前环境 base URL，并经过认证、错误 envelope 和脱敏处理。SSO、下载等非标准路由才使用 `Do`。

### Q24. 为什么用 `SpecTimeout` 和 `Eventually`？

异步任务、工作流节点、自动化执行都需要等待状态收敛。`SpecTimeout` 给单条用例设上界，`Eventually` 做有界轮询，避免长时间固定 sleep 让测试既慢又不稳定；超时按失败或阻塞归类，不能无限等。

### Q25. 为什么有些写用例标 `Serial`？

共享测试空间里有些资源不能并行隔离，或者用例会修改共享前置。标 `Serial` 让 Ginkgo 串行执行，避免并发写导致互相踩数据；能并行且互相隔离的用例仍保持并行。

### Q26. 为什么要 `DeferCleanup`？

创建成功后马上登记逆序清理，保证即使断言失败、超时或 panic，也会尝试清理本轮资源。只清理当前 RunID 创建的对象，不能误删共享资源；清理失败要留下 residual，和业务结果分开记录。

### Q27. Action 覆盖怎么统计？

`make check-coverage` 是唯一动态口径。它把钉版 IDL 里的 Action、`action-scope.json` 里的 scope / gate 外登记、以及用例里的真实断言三方对账。`make verify-idl-pin` 再用可信业务仓库核对 IDL pin 是否过期。

### Q28. 为什么不是所有 Action 都有真实断言？

有些 Action 属于 Daemon 设备协议，需要 DaemonID、LeaseToken 或设备 Bearer，超出用户态 E2E 的认证边界；有些依赖第三方 OAuth、外部仓库或不可逆操作；有些需要运行中的工作流节点、可重置 HITL 或专用模型夹具。它们登记到 `contracts/action-scope.json` 的 gate 外台账，写清分类、原因、Owner 和解封条件，不用占位 SKIP 冒充覆盖。

### Q29. 历史覆盖数字怎么理解？

历史基线只作参考；当前值以 `make check-coverage` 为准。无法在共享用户态安全执行的 Action 会登记到 `idl_actions_outside_gate`，不再生成占位 SKIP。

### Q30. 什么是 `core-p0`？

它是 Ginkgo label 固定的核心 API 集合，能在真实测试环境执行；它不等于全部 Action，也不等于“所有 P0 都通过”。每次真实执行都要记录当前提交、目标环境、测试空间、RunID 和结果，不能拿历史结果替代。

## 5. UI E2E 与两段式协议

### Q31. 为什么 UI 需要两段式 Agent 协议？

Markdown 用例是自然语言，必须有浏览器能力的 Agent 才能执行；调度环境又不能把一个 Agent 当成同步可执行文件来调用。两段式把同步进程调用换成文件交接：调度侧 `emit-plan` 产出指令包，Agent 执行并 `emit-result`，调度侧 `collect` 回收和校验。

### Q32. 完整走一遍 UI 两段式流程。

1. `run-suite.sh --emit-plan` 做会话预检，写 `plan/<case_id>.json`、`plan/index.json` 和 `plan.json`；预检不通过写 BLOCKED。
2. Agent 读 `plan/index.json`，严格按队列顺序串行执行每条用例，操作真实页面并逐步断言，写截图、console、network、errors 和 cleanup 证据。
3. Agent 用 `emit-result.sh` 回传结果，`PASSED` 必须带真实证据和完整 closure。
4. `run-suite.sh --collect` 用同一 RunID / profile 回收，执行 `validate_result`，写 `summary.json` 和退出码。

### Q33. `--emit-plan` 为什么绝不能产出 PASSED？

它只做预检和派发，没有操作浏览器，也没有执行用例；如果它产出 PASSED，就等于没有证据的假通过。脚本内部有硬断言，出现 PASSED 直接失败退出。

### Q34. `emit-result.sh` 会校验什么？

- 状态只能是 `PASSED` / `FAILED` / `BLOCKED`；
- `PASSED` 必须有至少一个真实存在的证据文件，并带 `--complete-closure`；
- 证据只能是 `run_dir` 的相对路径，拒绝绝对路径、`..` 穿越和软链越界；
- 时间戳必须是 UTC ISO8601，结束时间不能早于开始时间；
- `cleanup` 只能是 `DONE` / `FAILED` / `NOT_SUPPORTED` / `NOT_REQUIRED`（`SKIPPED` 兼容别名落盘归一为 `NOT_REQUIRED`）；清理失败或 `NOT_SUPPORTED` 必须记录 residual；
- `case_id` 必须在安全字符集内，结果文件必须落在 `run_dir` 内，`run_dir` 必须已存在。

### Q35. Agent 没有回传结果，为什么记 BLOCKED 而不是 FAILED？

没被执行的用例既没有通过证据，也没有证伪产品的证据；记 FAILED 会污染产品归因。它同样不能被当作通过，所以 `collect` 记 BLOCKED，整批以退出码 20 收口，交给值班处理执行位没跑完的问题。

### Q36. 结果非法、伪造 PASSED 或证据越界怎么办？

一律 fail-closed，记 FAILED，退出码 1。包括非法 JSON、字段越界、`case_id` 不符、时间倒序、`PASSED` 无证据、证据文件不存在、绝对路径或 `..` 逃出 `run_dir`。runner 永不合成 PASS。

### Q37. 为什么结果缺失和非法结果要分开？

缺失是“没有执行证据”，属于执行位没跑完或环境问题；非法是“执行了但违反结果契约”，属于测试实现或证据问题。分开后，值班能先看执行位，产品归因也不会被污染。

### Q38. UI 遇到 502/503/504 或网络重置怎么处理？

先保留首次现场并采集诊断，再按 `execution_rules` 对当前安全步骤最多重试 2 次；写操作只有确认前次未发出请求且未创建资源时才允许重试。恢复后结果契约按 fail-closed 写 `FAILED`，在 `actual` 前缀标 `[FLAKY]`，最终报告展示 `FLAKY`，不能冒充稳定通过。

### Q39. 自动化任务为什么要分 Phase A / Phase B？

定时自动化用例要在阶段 A 创建仅属于当前 RunID 的任务并写交接文件，然后继续执行队列中其他 PLANNED 用例；阶段 B 再回到同一任务验证真实 cron、HITL、终态和清理。中间用例失败或阻塞也必须返回 Phase B；中断恢复优先按交接文件续跑或清理，禁止重复创建。

### Q40. 为什么缺少 `TEST_*` 变量不能直接判 BLOCKED？

`TEST_*` 变量只是复用提示，不是必须存在的硬前置。Agent 应先在固定测试空间发现满足条件的存量资源，再创建本轮唯一资源，并把来源和 `owned_by_run` 写进 `fixture-registry.json`；只有发现、创建和安全复用都因权限或依赖环境不可用时才记 BLOCKED。

### Q41. 为什么 UI 用 `agent-browser`，不是 Playwright？

当前仓库的 UI 执行器是 `agent-browser` 执行 Markdown 自然语言用例，不是写死选择器的 Playwright 脚本。两者都能做浏览器自动化，但面试时按仓库事实说：我们用自然语言用例降低页面维护成本，再用结果契约、证据和清理校验把执行可靠性兜住。

### Q42. 浏览器上传提示“文件损坏”时怎么归因？

先做字节保真检查：在页面内读取 `input.files[0].size` 和 `crypto.subtle.digest('SHA-256', await input.files[0].arrayBuffer())`，与磁盘同一文件的大小和 SHA-256 逐项比对。不一致记 `BLOCKED`（上传通道字节保真缺陷）；一致且产品仍拒绝才记 `FAILED`。不能只凭磁盘 `unzip -t` 就判产品问题。

## 6. 质量门禁、归因与报告

### Q43. 固定质量门禁 DAG 是什么？

`gate-static-readonly → (gate-write ∥ gate-l3) → gate-journey → gate-aggregate`。DAG 由 `qualitygate/` 固定，配置只能提供节点命令和验收标准映射；`gate-aggregate` 无条件执行，保留上游失败和未运行原因。

### Q44. fail-closed 具体指什么？

required 节点只有 `PASSED` 才放行；`NOT_RUN`、缺失、未知、超时或证据不可信都按失败处理，不能靠默认值、空结果或旧证据放行。每个节点只能引用自己预声明且在执行窗口内生成的证据。

### Q45. 为什么要分 `FINAL_VERDICT` 和 `RELEASE_DECISION`？

`FINAL_VERDICT` 记录真实跑出了什么：PASS、FAIL、BLOCKED、FLAKY、SKIPPED 和覆盖完整度；`RELEASE_DECISION` 再读取异常结果的 `release_assessment`，决定是否阻塞发布。两者分开，环境问题、测试缺陷和待核查项不会被强行改写成 PASS，也不会自动阻断发布。

**图 1：测试事实与发布判断**

```mermaid
flowchart LR
  T["测试结果<br/>PASS / FAIL / BLOCKED / FLAKY / SKIPPED"] --> F["FINAL_VERDICT"]
  F --> R["RELEASE_DECISION"]
  A["release_assessment<br/>confirmed_product_bug · confirmed_environment<br/>test_issue · unconfirmed"] --> R
  R --> D["只有 confirmed_product_bug 阻塞发布"]
```

### Q46. 四类归因分别是什么？

| 归因 | 要求 | 发布影响 |
|---|---|---|
| `confirmed_product_bug` | 本轮可复现、违反公开契约，排除夹具、权限、模型、环境和执行器问题 | 阻塞发布 |
| `confirmed_environment` | 证据确认凭据、权限、配额、依赖或测试环境配置缺失 | 保留异常，不自动阻塞 |
| `test_issue` | 证据确认断言、夹具、执行器或报告实现有误 | 保留异常，不自动阻塞 |
| `unconfirmed` | 证据不足、偶发未复现或尚未覆盖 | 不自动阻塞，但不能声明完整验收通过 |

### Q47. 为什么不能根据日志关键词或单次 5xx 直接归因？

日志关键词、HTTP 5xx 或单次超时都可能来自环境、网络、夹具或产品。归因必须带原因和属于同一用例的证据 URL；节点级环境 marker 只能描述该节点，包含多个 spec 的 job 要用 JUnit/Ginkgo JSON 做 spec 级核对。

### Q48. 固定报告怎么生成？

`make report-input` 扫描报告目录内的 Ginkgo JSON，按 `NumAttempts > 0` 的实际选中规格生成逐用例结果；执行器补充人工归因；`make publish-report` 用固定 renderer 生成 `report.html` 和 `report.html.manifest.json`；校验器重新渲染并逐字节比对，manifest 记录输入、模板和 HTML 的 SHA-256。

### Q49. 为什么标签过滤产生的 Skip 不能进报告？

标签过滤只是没选中该用例，不代表执行过；把它当 Skip 或 FAIL 会污染覆盖和结果。报告导入只纳入 `NumAttempts > 0` 的实际选中规格；运行时环境 Skip 才映射为 BLOCKED。

### Q50. `FLAKY` 怎么处理？

`FLAKY` 是带重试证据的异常结果，不等于稳定通过。结果在 `actual` 前缀标 `[FLAKY]`，报告保留 FLAKY，并进入趋势和排查；不能把它改成 PASS，也不能用它覆盖原始失败现场。

## 7. 探针、SLO 与夜间规则

### Q51. 为什么要用 `run-probe.sh`，不直接 `make`？

`make` 会改写非零退出码，调度器就无法区分产品失败、环境阻塞、锁冲突和配置错误。`run-probe.sh` 保留稳定的 0 / 1 / 20 / 21 / 22 / 2 退出码，并负责锁、抖动、告警和 summary 校验。

### Q52. 探针退出码分别代表什么？

| 退出码 | 含义 | 处置 |
|---|---|---|
| `0` | 本轮通过 | 写趋势 |
| `1` | 产品问题或无法归类 | P1；保留证据，不自动重试掩盖 |
| `20` | 环境、凭据、网络或夹具阻塞 | P3；有界重试后继续批次 |
| `21` | 上一轮仍在运行，本轮跳过 | 不计有效样本 |
| `22` | 被中断或上一轮超过锁 TTL | P3；接管锁后最多重跑一次 |
| `2` | 参数、配置或运行器契约错误 | 修正后最多重跑一次 |

### Q53. 锁和中断怎么处理？

探针使用原子目录锁，防止多个批次并发写同一测试空间；锁有 TTL 和持有者宽限期，陈旧锁可以接管但不会误杀活跃进程；收到 INT/TERM 时终止整个子进程组，避免孤儿测试继续写数据。启动前还会清理同名旧 summary，并校验新结果的开始时间、节点集合和状态。

### Q54. 稳定性看哪些指标？

由去重 RunID 的白名单历史记录计算：`success_rate`、`environment_blocked_rate`、`flaky_rate`、`p95_ms`。`flaky_rate` 没有可靠重试维度时不能宣称有效；阈值只能收紧不能放宽；观察窗低于最低样本数时自动抬升。

### Q55. 为什么 shadow 不能一上来就 blocking？

门禁刚上线时，误报、漏报、环境波动和调度问题还没被样本证明；直接阻断会影响发布。晋级必须按 `shadow → warn → block` 顺序，满足独立样本、`slo-gate` 通过、调度和告警路由生效，再由人工审批启用发布阻断。单轮成功或重复写同一 RunID 都不算稳定性证明。

### Q56. 夜间无人值守要遵守什么？

完整执行代码和用例队列，不临时裁剪；非交互运行，不等待人工确认；单个失败不终止其他独立用例或后续清理；只使用已登记的自动处置（读请求有界重试、认证 bootstrap、陈旧锁接管、台账重建）；超出重试预算就保留结果并继续批次；记录所有重试、降级、跳过、清理和残留。安全红线始终有效：不扩大环境、不输出凭据、不删非本轮资源、不用强制成功绕过产品状态。

## 8. 当前状态与开放题

### Q57. 截至 2026-12-23，E2E 当前状态是什么？

| 维度 | 状态 |
|---|---|
| 离线质量门禁 | 可用 |
| API 核心 P0 | 可执行 |
| UI 核心链路 | 部分可执行 |
| 报告 | 可用 |
| 发布判断 | 有条件可用 |
| 稳定性准入 | 未完成 |

### Q58. 目前已经验证到哪一步？

核心 API 集合在候选分支完整执行通过；UI 核心 profile 完成一轮结果收集；部分外部前置仍阻塞；固定报告对 API 和 UI 结果完成结构化归因并通过发布校验。

### Q59. 还缺什么？

1. 真实流程导入需要外部需求系统官方工具能力和独立认证上下文。
2. 需要经批准、无需敏感凭据且可从测试环境访问的 MCP endpoint。
3. 需要串起 Chat 创建的真实 Task、Task 全节点终态、产品上下文生成和 CLI Bot 受理四条完整业务分支。
4. 需要第二成员身份、可重置 HITL、OAuth 外部集成等专用夹具。
5. 需要累积符合要求的独立样本，达到 SLO 晋级条件。
6. MR/PR 开关真实事件、沙箱事件派发、工作流评估唤醒等专项已有设计或用例，但真实执行和证据仍待补齐。

### Q60. 下一步怎么推进？

先补外部夹具和公开接口能力，优先解除核心 profile 的环境阻塞；按核心范围完成同对象业务闭环，不用独立样本拼接通过；通过探针和 SLO 积累稳定性数据；每个发布候选生成新的固定报告，不拿历史报告替代本轮证据。

### Q61. 如果重做，你会改什么？

- 把“环境、夹具、执行器、产品缺陷”的归因更早做成结构化字段，减少人工写报告时的口径漂移。
- 让报告导入和趋势统计更早自动化，避免手工维护数量和历史结论。
- 对每个 blocked / gate 外 Action 明确 Owner、解封条件和替代测试，防止“长期挂起”。
- 把 UI 两段式协议和结果契约再前移，新增用例时先写可验证的结果和证据，不先写自然语言步骤。
- 用更多独立样本验证 shadow 门禁，再谈 blocking；不把单轮通过当成稳定性。

## 9. 面试追问速答

| 追问 | 一句话回答 |
|---|---|
| API 和 UI 能互相替代吗？ | 不能；API 验证公开契约，UI 验证页面交互和刷新回显。 |
| 为什么 UI 用例是 Markdown？ | 自然语言便于评审和维护，但必须靠结果契约、证据和清理校验兜底。 |
| `emit-plan` 会产出 PASSED 吗？ | 不会；它只产出 PLANNED / BLOCKED，内部硬断言禁止 PASSED。 |
| 缺结果为什么是 BLOCKED？ | 没执行就没有通过证据，也没有证伪产品的证据；但不能算通过。 |
| 证据为什么必须在本轮目录？ | 防止跨轮复用、路径穿越和拿旧证据冒充本轮结果。 |
| 为什么测试状态和发布判断要分开？ | 避免环境问题、测试问题被改写成 PASS 或自动阻断发布。 |
| 只有什么会阻塞发布？ | 带本轮证据的 `confirmed_product_bug`；其他归因保留原状态但不自动阻塞。 |
| 为什么 `make` 不适合调度探针？ | 它会改写非零退出码，调度器无法区分失败类型。 |
| 为什么 shadow 不能直接 blocking？ | 还没有足够独立样本证明稳定性，误报会直接伤发布。 |
| 当前最大的缺口是什么？ | 外部夹具和公开能力不足，UI 核心链路仍有环境阻塞，SLO 样本未累积完成。 |

## 10. 数字与事实速查

| 项 | 值 |
|---|---|
| 仓库分层 | 4 层：事实源 / 执行 / 证据 / 判定 |
| 质量门禁 DAG | `gate-static-readonly → (gate-write ∥ gate-l3) → gate-journey → gate-aggregate` |
| UI 结果状态 | `PASSED` / `FAILED` / `BLOCKED`；报告可显示 `FLAKY` / `SKIPPED` |
| 发布归因 | `confirmed_product_bug` / `confirmed_environment` / `test_issue` / `unconfirmed` |
| 探针退出码 | `0` / `1` / `20` / `21` / `22` / `2` |
| 登记环境 | `stg` / `pre`；`test` 历史别名；`local` 本地服务 |
| 写操作门禁 | 登记环境 + 固定测试空间 + `E2E_ALLOW_WRITE=true` |
| EndUser 认证 | 默认用户级访问令牌；不可用时 Cookie 兜底；两者只能设置一个 |
| UI 核心 profile | `core-ui6`；其他专项 profile 以 `ui-e2e/runner/` 为准 |
| 历史覆盖基线 | 历史数字只作参考；当前以 `make check-coverage` 为准 |
| 当前阶段 | API 核心 P0 可执行；UI 核心部分可执行；报告可用；稳定性准入未完成 |

相关阅读：[端到端测试体系全流程逻辑](e2e-flow.md) · [其他项目评测经验与实现对照](agent-evaluation-practices.md) · [评测功能全流程逻辑](evaluation-flow.md)
