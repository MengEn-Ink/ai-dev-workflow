# 端到端测试体系全流程逻辑

> 面试准备用。把 DeliveryAI E2E 的边界、执行、证据、质量门禁和发布判断放在一张图里讲清楚。素材来自 E2E 测试仓库文档（截至 2026-12-23）和工作沉淀；与仓库代码或文档冲突时，以仓库为准。

## 1. 先看定位

DeliveryAI E2E 是面向发布准入的系统级质量保障体系：用公开 API 和真实浏览器验证核心用户链路，把每次运行绑定到明确的提交、用例、结果、证据和归因，再由固定报告和门禁给出可审计的结论。

它和单元测试、集成测试的分工不同：

| 层 | 负责什么 | 不负责什么 |
|---|---|---|
| EndUser API E2E | 公开接口的资源创建、状态、关联、执行、产物和清理 | 页面交互、视觉反馈和数据库内部状态 |
| Manager API E2E | 管理控制面的接口基线 | Manager UI |
| EndUser UI E2E | 用户入口、页面反馈、刷新回显、HITL 和可见产物 | 直接验证内部接口或绕过页面查库 |
| CLI Bot | 产品公开 Bot 入口的受理与对象关联 | 普通网页 Chat 或内部 daemon 协议 |

测试环境只面向仓库登记的共享测试环境，不跑生产。API、UI、CLI 和外部集成各自记录结论，不能用某一层的通过替代另一层。

**图 1：E2E 的四层结构**

```mermaid
flowchart TB
  F["事实源<br/>IDL pin · Action scope · 环境变量 registry<br/>Ginkgo labels · UI manifest / profile"] --> X["执行<br/>API Ginkgo · UI agent-browser<br/>quality-gate DAG · probe"]
  X --> E["证据<br/>JSON / JUnit · 截图 · 日志<br/>fixture / cleanup 账本"]
  E --> D["判定<br/>FINAL_VERDICT · 失败归因<br/>RELEASE_DECISION · 固定报告"]
  D -.->|"问题回流"| F
```

## 2. 仓库与事实源

| 目录 | 职责 | 关键文件 |
|---|---|---|
| `api-e2e/` | Go + Ginkgo v2 / Gomega API E2E、质量门禁、报告和拨测 | `config/registry.go`、`contracts/`、`cases/`、`qualitygate/`、`cmd/e2ectl` |
| `ui-e2e/` | `agent-browser` 自然语言 UI 用例与结果协议 | `cases/enduser/`、`runner/manifest.json`、`runner/*.profile.json`、`scripts/emit-result.sh` |
| `docs/` | 架构、上手、核心范围、覆盖、环境和当前状态 | `functional-architecture.md`、`e2e-core-worklist.md`、`e2e-stage-summary.md` |
| `scripts/` | 仓库级离线 CI、文档治理和检查 | `ci-gate.sh`、`check-docs.sh` |

长期事实源不只一处，各自负责一件事：

- 环境变量：`api-e2e/config/registry.go` 的 `EnvRegistry`。
- API 契约：钉版 IDL 与 `api-e2e/contracts/action-scope.json`。
- 执行范围：Ginkgo labels 与 `ui-e2e/runner/manifest.json` / profile。
- 当前状态：`docs/e2e-stage-summary.md`；单轮报告和 RunID 不写进长期文档。

## 3. API E2E 链路

**图 2：API E2E 执行链路**

```mermaid
flowchart LR
  C["分环境配置 + EnvRegistry"] --> P["preflight<br/>环境 / 凭据 / 写开关"]
  P --> M["Manager 服务端签名客户端"]
  P --> E["EndUser Client<br/>用户级访问令牌默认 · Cookie 兜底"]
  M --> G["Ginkgo 用例<br/>e2e build tag"]
  E --> G
  G --> R["JUnit / Ginkgo JSON"]
  R --> A["节点归因与 summary"]
```

### 3.1 配置与认证

- 非敏感配置按环境放在 `config/environments/<env>.yaml`；敏感值放在被 gitignore 的 `<env>.secrets.env`，或由执行环境注入。
- 当前登记环境包括 `stg`、`pre`，`test` 作为历史别名兼容；`local` 指向本地服务和测试数据库。任何未登记目标、非测试站 Host 或非指定测试空间，都必须在请求发出前阻断。
- Manager 使用服务端签名凭据；EndUser 默认使用用户级访问令牌，只有令牌不可用时才回退 Cookie。Cookie 与令牌只能设置一个。
- 认证状态以实时 `/api/sso/me` 和 `ListProducts` 结果为准，不根据历史签发时间推断。Account ID 缺省时由 `/api/sso/me` 推导。
- UI runner 用临时 0600 配置把用户级访问令牌的 Authorization 限定在配置中的 DeliveryAI API/UI origin，不把 token 放进命令行参数，也不跨域发送。
- 401/403、凭据缺失或会话过期归类为 `BLOCKED/auth`；5xx 和超时归类为 `BLOCKED/network`。日志、报告和截图说明不得出现 Cookie、用户级访问令牌、服务端签名凭据或签名 URL。

### 3.2 用例与清理

- 真实环境用例带 `e2e` build tag；普通 `go test ./...` 只跑离线测试，不访问外部环境。
- 每个 `It` 使用 `SpecContext` 和 `SpecTimeout`；异步状态用 `Eventually` 观察，不写长时间固定 sleep。
- 只读基础用例标记 `smoke, readonly`；无法并发隔离的写用例标记 `Serial`。
- 创建成功后立即用 `DeferCleanup` 注册逆序清理，只删除当前 RunID 创建的对象；共享资源只在用例明确授权时恢复原状态。
- Manager / EndUser Client 统一处理业务错误 envelope、请求 ID 和脱敏；`Do` 只接受相对路径，避免绕过 base URL 或泄露凭据。

### 3.3 Action 覆盖与契约

`make check-coverage` 是覆盖数量的唯一动态口径。覆盖不是“接口能返回 200”：

- 真实断言：通过公开 Action 调用并验证业务结果、状态和清理。
- gate 外登记：无法在共享用户态 E2E 中安全执行的 Action 登记到 `contracts/action-scope.json`，写清分类、原因、Owner 和解封条件；不再生成占位 `SKIP`。
- legacy contract：钉版 IDL 还没包含、但公开接口已被真实用例验证的 Action 做临时登记，刷新 pin 后移除。
- 契约漂移：`make verify-idl-pin` 对可信业务仓库核对钉版 IDL；`make check-coverage` 对 IDL、scope 和用例登记三方对账。

覆盖数量以 `make check-coverage` 输出为准；历史数字只作参考。

## 4. UI E2E 两段式 Agent 协议

UI 用例是 Markdown 自然语言描述，没有选择器和可执行步骤，必须由具备浏览器能力的 Agent 执行。调度环境通常不能把一个 Agent 塞进 `<执行器> <用例文件> <结果文件>` 的同步进程调用，于是仓库把它拆成两段：调度侧产出指令包，Agent 用自己的浏览器执行并回传，调度侧再回收校验。

**图 3：UI 两段式执行时序**

```mermaid
sequenceDiagram
  autonumber
  participant S as 调度侧 run-suite.sh
  participant R as Runner / 校验器
  participant A as 执行 Agent
  participant B as 浏览器与页面
  S->>R: --emit-plan（manifest / profile）
  R->>R: 逐条预检，写 plan/index.json 和 plan/<case>.json
  R-->>S: PLANNED / BLOCKED，绝不产出 PASSED
  S->>A: 读取 plan/index.json，按队列串行执行
  A->>B: 操作真实页面并逐步断言
  A->>A: 写截图、console、network、errors、cleanup 证据
  A->>R: emit-result.sh 回传 PASSED / FAILED / BLOCKED
  S->>R: --collect（同一 RunID / profile）
  R->>R: validate_result + 汇总 summary.json
  R-->>S: 退出码 0 / 1 / 20 / 2
```

### 4.1 三段分工

1. `--emit-plan`：做会话预检，为通过的用例写出 `plan/<case_id>.json` 和 `plan/index.json`；预检不通过写 `BLOCKED`，不产出指令包；内部硬断言禁止产出 `PASSED`。
2. Agent 执行：读 `plan/index.json`，按 `queue` 顺序串行执行；一条用例使用一个 Markdown 文件，按“前置条件 → 操作步骤 → 清理”执行并逐步断言，证据写进本轮 `run_dir`。
3. `--collect`：只读已存在的 run 目录，复用与 `--executor` 模式相同的 `validate_result`；缺结果记 `BLOCKED`，非法结果、证据缺失、路径越界或伪造 `PASSED` 记 `FAILED`。

### 4.2 结果契约

- 状态只有 `PASSED`、`FAILED`、`BLOCKED`。
- 每条结果必须有非空 `steps`；整体 `PASSED` 时所有步骤都必须 `PASSED`。
- `PASSED` 必须带至少一个真实存在、位于 `run_dir` 内的证据文件，并带完整 `closure`。
- 证据路径只能是相对路径，拒绝绝对路径、`..` 穿越和软链越界。
- `cleanup` 取值 `DONE` / `FAILED` / `NOT_SUPPORTED` / `NOT_REQUIRED`（`SKIPPED` 是兼容别名，落盘归一为 `NOT_REQUIRED`）；`FAILED` / `NOT_SUPPORTED` 必须记录 residuals，清理失败与业务结果分开保留。
- 异常结果可以带 `release_assessment`，必须写类别、原因和本用例证据；`non_blocking` 不能把 `FAIL` / `BLOCKED` / `FLAKY` 改写为 `PASSED`。

### 4.3 关键边界

- **结果缺失记 BLOCKED，不记 FAILED。** 没被执行的用例既没有通过证据，也没有证伪产品的证据；它同样不能算通过，整批以退出码 `20` 收口。
- **重试恢复记 FLAKY。** UI 出现 502/503/504 或网络重置时，先保留首次现场再按规则最多重试 2 次；写操作只有确认前次未发出请求且未创建资源才允许重试。恢复后在 `actual` 前缀标 `[FLAKY]`，最终报告显示 `FLAKY`，不冒充稳定通过。
- **自动化任务分 Phase A / Phase B。** Phase A 创建本轮任务并写交接文件，继续执行队列中其他用例；Phase B 回到同一 RunID 验证并清理。中间失败也必须返回 Phase B；中断恢复优先按交接文件续跑或清理，禁止重复创建。
- **上传字节保真先验证再归因。** 浏览器提示文件损坏时，先在页面内读取 `input.files[0]` 的大小和 SHA-256，与磁盘文件比对；不一致记 `BLOCKED`，一致且产品仍拒绝才记 `FAILED`。
- **不新增必填环境变量。** 上下文来自指令包文件；模式用 `--emit-plan` / `--collect` 显式参数；RunID 等沿用既有变量。`--executor` 只是可选的同步适配入口，后端缺失时 fail-closed 为 `BLOCKED`。

### 4.4 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 全部通过；`--emit-plan` 时表示计划全部产出 |
| `1` | 存在 `FAILED`，或结果非法、证据越界、`PASSED` 无证据 |
| `20` | 无 `FAILED` 但存在 `BLOCKED`，包括预检不通过或 Agent 未回传结果 |
| `2` | 参数或配置错误，如 RunID 非法、run 目录不存在、模式冲突 |

## 5. 质量门禁 DAG

**图 4：固定质量门禁 DAG**

```mermaid
flowchart LR
  S["gate-static-readonly"] --> W["gate-write"]
  S --> L["gate-l3"]
  W --> J["gate-journey"]
  L --> J
  J --> A["gate-aggregate"]
```

- DAG 由 `qualitygate/` 固定，配置只能提供节点命令和验收标准映射。
- 每个节点必须写结构化结果，并引用自己预声明、在执行窗口内生成的证据。
- required 节点只有 `PASSED` 放行；`NOT_RUN`、缺失、未知、超时或证据不可信都 fail-closed。
- `gate-aggregate` 无条件执行，保留上游失败和未运行原因，不能覆盖上游红灯。
- 调度器直接调用 `run-probe.sh`，不要通过 `make` 间接调用，因为 `make` 会改写非零退出码。

## 6. 测试事实与发布判断

**图 5：异常结果归因**

```mermaid
flowchart TD
  X["异常结果"] --> E{"证据确认外部前置缺失？"}
  E -->|"是"| ENV["confirmed_environment"]
  E -->|"否"| T{"证据确认测试实现错误？"}
  T -->|"是"| TEST["test_issue"]
  T -->|"否"| P{"稳定复现且违反公开契约？"}
  P -->|"是"| BUG["confirmed_product_bug"]
  P -->|"否"| UNK["unconfirmed"]
```

测试状态和发布判断必须分开：

| 字段 | 回答的问题 | 取值 / 作用 |
|---|---|---|
| `FINAL_VERDICT` | 这轮实际跑出了什么 | `PASS`、`FAIL`、`BLOCKED`、`FLAKY`、`SKIPPED` 及覆盖完整度 |
| `RELEASE_DECISION` | 这轮异常是否阻塞发布 | 读取异常结果的 `release_assessment`；只有 `confirmed_product_bug` 阻塞发布 |

归因要求：

- `confirmed_product_bug`：本轮可复现、违反公开契约，已排除夹具、权限、模型、环境和执行器问题；阻塞发布。
- `confirmed_environment`：证据确认凭据、权限、配额、依赖或测试环境配置缺失；保留异常，不自动阻塞。
- `test_issue`：证据确认断言、夹具、执行器或报告实现有误；保留异常，不自动阻塞。
- `unconfirmed`：证据不足、偶发未复现或尚未覆盖；不自动阻塞，但不能声明完整验收通过。

日志关键词、HTTP 5xx 或单次超时不能单独证明归因；节点级环境 marker 只能描述该节点，包含多个 spec 的 job 必须用 JUnit/Ginkgo JSON 做 spec 级核对。`release_assessment` 必须带原因和属于同一用例的证据 URL。

### 6.1 固定报告

1. `make report-input` 扫描报告目录内的 Ginkgo JSON，按实际选中规格生成 `report-input.json` 骨架；逐用例结果优先用稳定的 `CORE-*` 标签作为 ID，没有独立标签时用源码路径和行号。
2. 执行器或 builder 补充无法从机器证据推导的人工归因。
3. `make publish-report` 用固定 renderer 生成 `report.html`，并生成 `report.html.manifest.json`。
4. 校验器重新渲染并逐字节比对，manifest 记录输入、模板和 HTML 的 SHA-256；禁止手写或二次编辑 HTML。

报告导入只纳入 `NumAttempts > 0` 的实际选中规格：标签过滤产生的零次执行 Skip 不进入报告；运行时环境 Skip 单独展示为 `BLOCKED`。

## 7. 环境、隔离与清理

- 每轮生成唯一 RunID；所有写入资源名称携带 RunID。
- 写操作经过三重门禁：登记环境、固定测试空间、`E2E_ALLOW_WRITE=true`。
- 只清理由本轮创建的资源；共享前置在使用期间不删除，只在用例明确授权时恢复原状态。
- 无删除能力的对象记录精确 ID、状态和风险，不中断其他可安全执行分支。
- 清理失败与业务结果同时保留，不能互相覆盖。
- 环境变量在 Workflow Instance Node 创建时保存快照；修改环境配置后要刷新节点快照或新建 Sandbox，不能假设旧实例自动生效。
- 第二成员身份、可重置 HITL、OAuth 外部集成等需要专用夹具；缺少时按环境阻塞，不临时发明变量或用主账号硬跑。

## 8. 核心业务链路

| 链路 | 目标闭环 | 关键完成条件 |
|---|---|---|
| 需求链路 | Chat → 真实 Task → Workflow Instance → 全部节点终态 → 产物与效果 | 同一对象链；预期节点全部成功；HITL 按 InteractionID 去重；不能只验证 Conversation 或 Bot 回复 |
| 定时自动化链路 | 创建配置 → 真实 cron → 唯一 Execution → HITL → 成功终态 → 删除 | 不调用“现在执行”冒充 cron；用独占配置、计划时间窗和唯一 ExecutionID 证明；清理顺序为停用 → 停止 → 删执行 → 删配置 → 回查 |
| 产品上下文链路 | 冻结源事实 → 触发生成 → 关联本轮产物 → 规则核对 → 语义判断 | 结果绑定本轮 ProductID、仓库和版本；先做确定性规则，再做语义判断；历史文件可打开或 HTTP 200 不算本轮正确 |
| CLI Bot 链路 | 公开 Bot 入口 → 意图和参数 → 请求受理 → 对象关联 | 只覆盖公开支持的命令或自然语言入口；结果必须关联真实 Task、AutomationConfig 或上下文任务；与定时自动化分开配置 |

公共初始化按“隔离空间 → 成员与角色 → 流程 → Skill / MCP → Agent 模板 → 节点配置”组织。后续分支必须消费本轮初始化得到的真实 ID，单独复跑时重新创建所需夹具，不依赖其他用例残留。

## 9. 探针与 SLO

执行分层：

| 层 | 内容 | 触发 | 阻断力 |
|---|---|---|---|
| smoke | 预检与只读健康检查 | 高频拨测、部署后 | 部署后阻断 |
| gate | 固定 DAG 的写入、L3 和核心 Journey | 常规拨测、发版前 | 默认 shadow，达标后可晋级 |
| regression | 写入扩展与全量队列 | 夜间、手动 | 告警和趋势 |
| exploratory | UI manifest / profile | 版本节点、手动 | 人工判定 |

`run-probe.sh` 提供原子目录锁、陈旧锁接管、启动抖动、INT/TERM 子进程组终止、结构化告警和 summary 校验；退出码如下：

| 退出码 | 含义 | 默认处置 |
|---|---|---|
| `0` | 本轮通过 | 写趋势 |
| `1` | 产品问题或无法归类 | P1；保留证据，不自动重试掩盖 |
| `20` | 环境、凭据、网络或夹具阻塞 | P3；有界重试后继续批次 |
| `21` | 上一轮仍在运行，本轮跳过 | 不计有效样本 |
| `22` | 被中断或上一轮超过锁 TTL | P3；接管锁后最多重跑一次 |
| `2` | 参数、配置或运行器契约错误 | 修正配置后最多重跑一次 |

稳定性指标由去重 RunID 的白名单历史记录计算：`success_rate`、`environment_blocked_rate`、`flaky_rate`、`p95_ms`。`E2E_SLO_THRESHOLDS` 只能收紧不能放宽；观察窗低于最低样本数时自动抬升。晋级顺序固定为 `shadow → warn → block`，需要足够独立样本、`slo-gate` 通过、调度和告警路由生效，以及人工审批启用发布阻断。重复写同一个 RunID 不增加样本。

## 10. 当前状态与缺口

截至 2026-12-23，当前结论：

| 维度 | 状态 | 说明 |
|---|---|---|
| 离线质量门禁 | 可用 | build、vet、race、Ginkgo dry-run、Action 覆盖、UI 规范、runner 和文档治理由 `scripts/ci-gate.sh` 检查 |
| API 核心 P0 | 可执行 | 固定 `core-p0` label 可在真实环境运行，结果必须来自当前提交 |
| UI 核心链路 | 部分可执行 | 两段式执行已接入；外部需求系统能力和可访问 MCP 仍可能形成环境阻塞 |
| 报告 | 可用 | 固定 renderer 生成并校验 HTML 和 manifest；测试状态与发布判断分离 |
| 发布判断 | 有条件可用 | 只有带本轮证据的 `confirmed_product_bug` 阻塞发布；环境问题和待核查项不改写原始状态 |
| 稳定性准入 | 未完成 | 仍需按探针规则累积有效样本并满足 SLO |

最新有效验证：核心 API 集合在候选分支完整执行通过；UI 核心 profile 完成一轮结果收集；部分外部前置仍阻塞；固定报告完成结构化归因并通过发布校验。

当前缺口：

1. 真实流程导入需要外部需求系统官方工具能力和独立认证上下文。
2. 需要经批准、无需敏感凭据且可从测试环境访问的 MCP endpoint。
3. 需要串起 Chat 创建的真实 Task、Task 全节点终态、产品上下文生成和 CLI Bot 受理四条完整业务分支。
4. 需要第二成员身份、可重置 HITL、OAuth 外部集成等专用夹具。
5. 需要累积符合要求的独立样本，达到 SLO 晋级条件。
6. MR/PR 开关真实事件、沙箱事件派发、工作流评估唤醒等专项已有设计或用例，但真实执行和证据仍待补齐。

## 11. 和评测体系的关系

E2E、离线评测和节点评估不是互相替代的关系：

- 离线评测回答“这批评测集上，Agent 或工作流候选得分有没有变化”。
- 节点评估回答“工作流执行中的某个节点是否满足门禁”。
- E2E 回答“把真实产品链路跑一遍，这一版能不能进入发布判断”。

离线评测可以拦截负向实验，E2E 负责系统级可观察行为和发布准入，线上业务指标负责最终业务效果。相关背景见[评测功能全流程逻辑](evaluation-flow.md)和[其他项目评测经验与实现对照](agent-evaluation-practices.md)。

## 12. 快速命令

```bash
# 离线质量门禁
bash scripts/ci-gate.sh

# API 真实只读 / 写入
cd api-e2e
make test-smoke
E2E_ALLOW_WRITE=true make test-core-p0
make check-coverage

# UI 两段式执行
cd ui-e2e
./scripts/run-suite.sh --emit-plan --profile core-ui6 --run-id <RunID>
# Agent 逐条执行并 emit-result 后：
./scripts/run-suite.sh --collect --profile core-ui6 --run-id <RunID>

# 质量门禁 / 探针
cd ../api-e2e
./scripts/run-quality-gate.sh quality-gate.shadow.json -run-id <RunID>
./scripts/run-probe.sh quality-gate.shadow.json

# 固定报告
make report-input REPORT_DIR=<报告目录>
make publish-report REPORT_DIR=<报告目录>
```
