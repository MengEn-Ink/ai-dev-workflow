# DeliveryAI 技术架构与实现细节

> 整理日期：2026-12-23。素材来自 DeliveryAI 相关仓库的架构、需求、设计和运行文档，以及项目复盘；已做脱敏。具体接口、表结构、状态枚举和部署配置以仓库当前代码与契约文档为准。

## 1. 先给结论

DeliveryAI 是一套面向企业研发交付的 Agent 平台。它不是“一个聊天框加几个 Prompt”，而是把需求、工作流、数字助理、Skill / MCP、运行环境、自动化、产物、评测和发布门禁组织成一套可配置、可执行、可观测、可治理的系统。

从工程上看，最重要的五个判断是：

1. **控制面与数据面分离。** API 负责鉴权、领域状态、编排和查询，不直接在请求进程里跑 LLM 或执行代码；真正的 Agent 执行下沉到 Orchestrator、Daemon、Sandbox 和代理服务。
2. **工作流是统一执行载体。** 需求任务、自动化任务、通用对话和部分评测流程，最终都可以落到“工作流实例 → 节点 → Agent 执行”这条主链路上。
3. **Agent 领域不反向依赖 Workflow。** Workflow 保存 `agent_session_id` 和 `agent_turn_id`，Agent 领域只关心会话、轮次、事件和运行目标，避免两个领域互相耦合。
4. **所有状态变化都要有幂等、锁和恢复路径。** 创建、领取、完成、重试、取消、回滚、外部写入和事件投递，都不能假设“调用一次就成功”。
5. **评测和 E2E 是平台的一部分，不是外挂脚本。** 评测复用工作流、Agent 执行、产物和报告；E2E 从外部验证真实 API、页面和发布门禁，两者分别回答不同问题。

**图 1：DeliveryAI 的产品与工程分层**

```mermaid
flowchart TB
  subgraph PRODUCT["产品层"]
    UI["Manager / EndUser Web / 桌面端"]
    SPACE["空间 · 成员 · 流程 · 数字助理"]
    WORK["需求中心 · 自动化 · 通用对话 · 评测中心"]
  end
  subgraph CONTROL["控制面"]
    API["API Server<br/>鉴权 · 领域状态 · 查询 · 幂等"]
    ORCH["Orchestrator<br/>工作流推进 · 调度 · 事件 · 评估"]
  end
  subgraph DATA["执行与数据面"]
    DAEMON["CLI / Daemon<br/>领取 Turn · 心跳 · 回传"]
    SANDBOX["Sandbox / 代理服务<br/>Agent 进程 · Skill · 工具"]
    MODEL["模型服务 / 模型网关"]
    STORE["MySQL · 对象存储 · 队列 / 缓存"]
  end
  UI --> API
  SPACE --> API
  WORK --> API
  API --> STORE
  API --> ORCH
  ORCH --> STORE
  ORCH --> DAEMON
  DAEMON --> SANDBOX
  SANDBOX --> MODEL
  SANDBOX --> API
```

## 2. 产品全景与六仓地图

### 2.1 产品侧的两端

DeliveryAI 有管理端和用户端两类入口：

- **管理端**：面向企业管理员，配置 SSO、用户与权限、模型、沙箱模板、企业集成和全局开关，不承载具体研发业务。
- **用户端**：独立的 Web 页面和桌面客户端，承载空间创建、成员管理、流程配置、数字助理、需求处理、自动化、知识库和评测中心。

用户端以“空间”为业务边界。空间里有流程、成员、Agent 模板、Skill、MCP、运行环境、自动化配置、知识、上下文和需求任务。产品空间与个人空间通过 `scope_type + scope_id` 表达归属，空间之间的资源和引用不能随意穿透。

部署形态分公有云（火山引擎 AgentKit 托管）和私有化（客户自有云 VPC）两种。公有云部署、Manager 管理端、用户登录认证、AgentKit Sandbox 对接、需求系统 / 代码仓库集成、客户账号资源与鉴权、研发治理见 [DeliveryAI 公有云与私有化部署架构](deliveryai-public-cloud-architecture.md)。

### 2.2 六个核心仓库

| 仓库 | 主要技术栈 | 核心职责 | 依赖关系 |
|---|---|---|---|
| API 服务 | Go、Kitex、Hertz、MySQL | 空间与权限、工作流编排、Agent 调度、对话、自动化、产物、评测、鉴权 | 被 Web、CLI、E2E 调用；通过 RPC 调代码检索 |
| Web 端 | React、Rspack、Electron | 需求看板、流程画布、Agent / Skill / MCP 配置、评测页面、桌面端 | 调 API |
| 代码检索服务 | Go、Hertz、Kitex | 维护代码副本、建实体索引、按自然语言定位文件和符号 | 被 API 调用 |
| CLI / Daemon | TypeScript / Node | 登录、初始化 Workspace、提交任务、Daemon 心跳与领取 Turn、注入 Skill | 调 API，驱动代理服务 |
| 代理服务 | Go 反向代理、Python FastAPI | 拉起 Agent 进程、HTTP 与 ACP 转换、注入 Skill 与上下文、会话快照、产物回传 | 运行在 Sandbox 内，连接 Agent 与 API |
| E2E 测试仓库 | Go、Ginkgo、agent-browser | 公开 API、真实 UI、质量门禁、固定报告、定时拨测 | 从外部调 API 和页面，不进入业务进程 |

**图 2：六仓依赖方向**

```mermaid
flowchart LR
  WEB["Web / 桌面端"] --> API["API 服务"]
  CLI["CLI / Daemon"] --> API
  E2E["E2E 测试仓库"] --> API
  API --> NAV["代码检索服务"]
  API --> DB["MySQL / 对象存储"]
  API --> ORCH["Orchestrator"]
  ORCH --> CLI
  CLI --> PROXY["Sandbox 代理服务"]
  PROXY --> AGENT["Agent 进程 / 模型"]
  PROXY --> API
```

这里最容易混的是“控制面”和“执行面”的边界：

- API 负责“这件事现在是什么状态、能不能做、下一步该派给谁”，不在请求线程里长时间跑模型。
- Orchestrator 负责推进工作流、扫描待执行节点、处理事件和评估，把耗时的执行交给 Daemon 或 Sandbox。
- Daemon 负责领取任务、维持租约、回传事件和结果；它不决定业务状态，只执行控制面分配的 Turn。
- Sandbox / 代理服务负责把 Agent 进程真正跑起来，把 Skill、上下文、工具、模型和产物接到一次执行里。

## 3. 核心领域模型

### 3.1 从“人、空间、流程”到“会话、轮次、产物”

DeliveryAI 的领域对象可以分成四组：

| 分组 | 代表对象 | 解决的问题 |
|---|---|---|
| 租户与权限 | Account、Product、ProductUser、Principal、SecurityContext | 谁能看什么、能改什么、数据属于哪个租户和空间 |
| 配置资产 | WorkflowTemplate、AgentTemplate、Skill、MCP、Environment、Knowledge、RepositoryGuideline | 流程怎么跑、用什么 Agent、工具和环境是什么 |
| 执行对象 | WorkflowInstance、WorkflowNode、NodeExecution、AgentSession、AgentTurn、Interaction、Artifact | 一次需求或自动化如何从开始走到终态 |
| 改进闭环 | Conversation、EvaluationTask、EvaluationRun、OptimizationTask、Report、E2E Gate | 怎么发现问题、怎么评估、怎么优化、怎么发布 |

**图 3：核心对象关系**

```mermaid
flowchart TB
  ACCOUNT["Account 租户"] --> PRODUCT["Product / 空间"]
  PRODUCT --> MEMBER["ProductUser 成员与角色"]
  PRODUCT --> FLOW["WorkflowTemplate 流程模板"]
  PRODUCT --> AGENT["AgentTemplate 数字助理"]
  PRODUCT --> SKILL["Skill / MCP / Environment"]
  PRODUCT --> KNOW["Knowledge / 产品上下文"]
  FLOW --> INSTANCE["WorkflowInstance 流程实例"]
  INSTANCE --> NODE["WorkflowNode 节点"]
  NODE --> EXEC["NodeExecution 执行"]
  EXEC --> TURN["AgentTurn 轮次"]
  TURN --> SESSION["AgentSession 会话"]
  TURN --> EVENT["AgentSessionEvent 事件"]
  TURN --> ARTIFACT["Artifact 产物"]
  EXEC --> INTERACTION["Interaction 人工交互"]
  PRODUCT --> TASK["Task / WorkItem 需求任务"]
  TASK --> INSTANCE
  PRODUCT --> CONV["Conversation 通用对话"]
  CONV --> INSTANCE
  PRODUCT --> AUTO["AutomationConfig 自动化"]
  AUTO --> INSTANCE
  INSTANCE --> REPORT["评测 / 报告 / 门禁"]
```

### 3.2 关键不变量

这些不变量决定了系统是否会出现“看似能跑、实际状态不可信”的问题：

1. **租户不变量**：租户级数据的 `account_id` 必须来自可信安全上下文；Product 子资源同时带 `account_id + product_id`。
2. **工作流不变量**：节点状态、执行状态、门禁结论和人工交互是不同事实，不能用单一“成功”字段混在一起。
3. **Agent 不变量**：一个 AgentSession 是连续 Workspace 的生命周期；一个 Turn 是一次调用；Session 的 BootstrapSpec 创建后冻结，Turn 的 Prompt / Input 创建后冻结。
4. **执行目标不变量**：Turn 通过不可变的 `agent_registration_id` 找到执行 Daemon；同一 Turn 不能在运行中改绑到另一个 Registration。
5. **事件不变量**：Session 内事件序号严格递增，每个事件必须归属于一个 Turn；重复上报通过幂等和事件序号校验收敛。
6. **产物不变量**：产物内容、类型、校验和、存储位置和权限边界必须可回读；大文件走对象存储，不把二进制塞进业务数据库。

## 4. 请求入口与进程分工

### 4.1 HTTP 网关与 Thrift 契约

用户端和 CLI 主要走统一的 HTTP JSON 网关：

```text
POST /api?Action=<Action>&Version=<Version>
```

网关把 Action 分发到对应的 Kitex / Thrift 服务。契约源是 `api/**/*.thrift`，生成代码和 API catalog 由工具生成，不手工改生成物。这样做的好处是：

- 前端、CLI、E2E 使用同一套 Action 契约，不各自维护一套接口定义。
- 权限、审计、限流和错误 envelope 可以统一处理。
- 新接口进入 API catalog 后，前端和测试工具可以自动发现。

不适合走统一反射的特殊入口单独注册，例如 SSO 回调、Webhook、CLI 入口、文件代理和沙箱相关路由。它们仍然遵守统一认证和权限模型，只是协议形态不同。

### 4.2 API Server 与 Orchestrator

API Server 和 Orchestrator 拆成两个进程，是这套架构里很重要的边界：

| 进程 | 负责 | 不负责 |
|---|---|---|
| API Server | 接收请求、鉴权、领域状态、查询、幂等回执、配置管理、部分轻量定时任务 | 不长时间阻塞在模型调用或代码执行上 |
| Orchestrator | 工作流推进、节点调度、Runner / Reconciler、事件消费、评估、外部 provisioning 补偿 | 不直接处理用户请求的鉴权和查询 |

这种拆分让“用户请求”和“后台推进”可以独立扩缩容，也避免一个请求线程被 Agent 执行拖住。所有后台推进都通过数据库状态、队列或 Outbox 驱动，进程重启后可以继续收敛。

### 4.3 依赖注入与工程分层

API 服务使用统一依赖注入容器装配应用服务。业务代码通常按以下层次组织：

- `api/`：Thrift 契约和请求 / 响应结构。
- `internal/application/service/`：应用服务，负责用例编排、权限、事务边界和领域端口调用。
- `internal/domain/`：领域模型、状态机、纯规则和不变量。
- `internal/infrastructure/`：数据库、对象存储、外部客户端、消息和适配器。
- `cmd/`：进程入口和启动装配。

生成物（Kitex、DAL、Mock、API catalog）由固定命令生成，不能手改。这样可以把“业务规则”和“协议 / 存储细节”分开，避免生成物和手写代码互相覆盖。

## 5. 工作流执行主链路

### 5.1 从流程模板到工作流实例

一条需求的执行通常从流程模板开始：

1. 空间里配置流程模板：节点、边、节点类型、Agent 模板、环境、提示词、负责人、门禁和自动开关。
2. 需求任务或自动化触发创建 WorkflowInstance，并把本次输入、上下文和变量冻结到实例。
3. Orchestrator 按 DAG 找到 ready 节点，创建 NodeExecution。
4. 如果节点是 AI 节点，在同一事务里创建或复用 AgentSession，并创建本次 AgentTurn，把 `agent_session_id` 和 `agent_turn_id` 分别写回节点和执行记录。
5. 事务提交后再触发 Sandbox provisioning、Daemon 派单等外部副作用；外部操作失败通过重试、补偿和状态收敛处理。

这里的关键设计是“数据库绑定先成立，外部资源后创建”。如果在事务里先调外部系统，可能出现数据库回滚但外部资源已经创建；反过来，先写绑定再创建外部资源，失败后可以通过 reconciler 收敛。

### 5.2 节点、执行、门禁和人工交互

一个 AI 节点至少有四个不同层次的状态：

| 层次 | 回答的问题 | 典型状态 |
|---|---|---|
| Node | 这个节点在流程里处于什么状态 | pending / ready / running / awaiting_user / succeeded / failed / skipped |
| NodeExecution | 本次 attempt 的主 Agent 是否完成 | running / succeeded / failed / cancelled |
| Gate / Evaluation | 这次交付是否满足门禁要求 | queued / running / passed / failed / 异常 |
| Disposition | 门禁之后要做什么 | complete / pause / rollback / 等待人工 |

门禁 v2 把“检查结论”和“处置动作”分开：先由独立评估 Agent 对当前 Turn 的冻结输入、最终输出、会话事件和证据做检查，持久化 `passed` / `failed`；再由处置阶段根据失败原因和允许的能力提出完成、暂停或回滚建议，服务端校验后执行。模型没有直接修改工作流的权限，不能把失败结论改写成完成。

主 Agent 自己请求用户输入、门禁暂停、人工手动暂停也是不同语义：

- 主 Agent 请求输入：执行层进入 `awaiting_user`，等待用户回答后继续。
- 门禁暂停：主 Agent 的 execution 可能已经成功，但节点保持等待，下游不推进。
- 人工手动暂停：保留已经成功的 execution，等待人工恢复或完成。

把这些状态拆开，排障时才能知道“是 Agent 没跑完、门禁没过，还是人在等待”。

### 5.3 DAG 推进、重试、回滚和恢复

工作流推进依靠持久化状态和后台 reconciler，而不是一次请求里递归调用：

- 节点完成后，Orchestrator 根据边和条件计算下游 ready 节点。
- 失败、超时、取消、暂停、回滚都写入明确状态和原因。
- 自动回滚受目标合法性、次数预算、当前实例状态和锁保护；并发回滚只有一个能占用最后一次预算。
- 重试会创建新的执行 attempt，保留旧执行的历史结果；门禁处置和主执行状态分开。
- 外部副作用通过 Outbox、补偿任务或事件消费者处理，失败可重放。

**图 4：一次 AI 节点执行的状态分层**

```mermaid
flowchart LR
  READY["Node ready"] --> EXEC["创建 NodeExecution<br/>+ AgentSession / AgentTurn"]
  EXEC --> RUN["主 Agent 执行"]
  RUN -->|"成功"| EVAL["门禁评估<br/>检查结论"]
  RUN -->|"失败 / 取消"| FAIL["执行失败 / 取消"]
  EVAL -->|"passed + 允许自动完成"| DONE["节点完成<br/>推进下游"]
  EVAL -->|"passed + 需人工"| REVIEW["等待人工 Review"]
  EVAL -->|"failed + 可回滚"| ROLLBACK["回滚到合法上游"]
  EVAL -->|"failed / 证据不足"| PAUSE["暂停 / 转人工"]
  REVIEW -->|"人工完成"| DONE
  ROLLBACK --> READY
```

## 6. Agent 执行：Session、Turn、Daemon 与 Sandbox

### 6.1 四层对象

Agent 执行可以拆成四个层次：

1. **AgentSession**：一个连续 Workspace 的生命周期，保存初始化配置、Skill / MCP、仓库、提示词和会话快照。
2. **AgentTurn**：一次具体调用，保存本轮 Prompt、输入上下文、附件、执行目标、租约和终态。
3. **AgentSessionEvent**：Session 内严格递增的事件流，包含消息、工具调用、命令输出、进度、错误和完成事件。
4. **AgentRegistration / Daemon**：执行目标和执行进程。Daemon 注册能力、上报心跳、领取 Turn、持有租约并回传结果。

**图 5：一次 Agent Turn 的生命周期**

```mermaid
stateDiagram-v2
  [*] --> pending: 创建 Turn
  pending --> ready: Registration active 且 Daemon 在线
  ready --> running: Claim 成功，生成 lease
  running --> cancel_requested: 请求取消
  running --> succeeded: 回传成功
  running --> failed: 回传失败
  running --> ready: lease 过期且可重试
  cancel_requested --> cancelled: 回传取消
  cancel_requested --> succeeded: 取消竞态下已成功
  cancel_requested --> failed: 取消竞态下已失败
  succeeded --> [*]
  failed --> [*]
  cancelled --> [*]
```

几个关键约束：

- 一个 AgentSession 默认同时最多一个 `running` 或 `cancel_requested` Turn。
- Turn 的 `agent_registration_id` 创建后不可变；换执行目标要创建新 Turn。
- Claim 成功时递增 `attempt_no`，生成 lease token hash 和过期时间；终态保留最后一次 hash 仅用于重放鉴权。
- 取消不是直接删除进程，而是进入 `cancel_requested`，Heartbeat 下发 stop command，最终由结果或超时收敛。
- 事件按 Session 递增，Daemon 从 Claim 返回的 `LatestSessionEventSeq + 1` 继续写；重复事件和乱序事件必须校验。
- Session 快照分为 Workspace 快照和 Agent Session 快照，用于恢复、重连和审计。

### 6.2 Daemon 的 Claim、Heartbeat 与 lease fencing

Daemon 不是简单轮询“有没有任务”，而是一套带租约的执行协议：

1. Daemon 启动后注册或激活 Registration，上报 runtime、版本和能力。
2. 周期性 Heartbeat 返回当前 AssignmentSnapshot，告诉 Daemon 有哪些 Turn 可领取、哪些需要取消。
3. Daemon 调用 Claim 领取一个 Turn；控制面在事务里检查状态、租约、能力、版本和并发，成功后把 Turn 置为 `running`。
4. Daemon 执行 Agent 进程，持续追加事件，最后调用 ReportResult 提交终态。
5. 如果 Daemon 失联，lease 过期后由 Reaper 把 Turn 放回 `ready` 或置为 `failed`；旧 token 因为 hash 被替换而失效，不能继续提交结果。

这套协议的重点是 **fencing**：旧执行者即使稍后恢复，也不能用过期 lease 覆盖新执行者的结果。只靠“状态是 running”不够，必须有 lease token hash、attempt_no 和事务校验。

### 6.3 代理服务与 Sandbox

Sandbox 里运行代理服务。它承担三类工作：

- **拉起 Agent 进程**：按 runtime 注册表启动不同的 Agent，HTTP 请求通过 ACP（stdio）转换到 Agent 进程。
- **准备工作区**：解压 Skill、写 `AGENTS.md`、准备仓库和上下文、注入环境变量和凭据引用。
- **桥接事件与产物**：把 Agent 的消息、工具调用、命令输出、文件变化和产物回传控制面。

控制面只决定“装哪些 Skill、给什么上下文、用哪个模型和凭据”，代理服务负责在 Sandbox 里落地。这样不同 runtime 可以复用同一套工作流和 Agent 调度协议。

### 6.4 模型选择与模型网关

模型配置不是简单存一个 model name，而是一条生命周期链：

- 账号或空间维护模型凭据、Provider、模型 ID、稳定模型身份和默认模型。
- 节点调度前解析并冻结本次使用的 credential / model / provider；后续默认配置变化不能悄悄影响已冻结的 Turn。
- 模型网关场景下，平台为账号、Sandbox 和创建代数绑定 Consumer、Association 和 Proxy Key；Sandbox 只拿到本轮需要的 Key 和网关地址。
- 授权更新、传播等待、失败重试、回收和补偿都有状态；日志只记录阶段、耗时、状态和脱敏标识，不记录 Key 或请求正文。
- 普通来源和网关来源有各自的 fallback 规则，不能把不同来源的模型随意互换。

模型网关解决的是“模型凭据不直接散落在 Sandbox、模型切换可控制、授权可回收”的问题，不只是换一个 Base URL。

## 7. 通用对话、需求创建与自动化

### 7.1 通用对话

通用对话是一个轻量 bounded context，不是独立的重型 Agent 系统。它复用了工作流和 Agent 执行链路：

1. 用户发首条消息，创建 `Conversation`，按 `(scene, agent)` 找到预置的单节点流程模板。
2. 创建 WorkflowInstance，把首条消息作为初始输入，启动 Agent Turn。
3. 后续消息通过 Agent Session 输入队列提交，由同一个 Session 继续多轮。
4. Agent 调用 `project-management` 等 Skill 创建 WorkItem，平台同步成 Task，并把 `result_ref` 写回 Conversation。
5. 用户可以从历史 Conversation 重新打开，读取 Turn 和事件，继续或查看结果。

这个设计的价值是“对话是入口，不是另一套执行引擎”。多轮上下文、工具、产物和权限都复用现有 Agent 能力。

### 7.2 定时自动化和代码事件自动化

自动化配置最初以 Cron 为核心，后来扩展到多触发源：

- **Cron 触发**：按计划时间创建 Execution，再启动 WorkflowInstance。
- **手动触发**：管理页“立即执行”，与 Cron 使用相同配置，但触发来源不同。
- **代码仓库事件触发**：MR/PR 评论、CI 失败、冲突等事件进入归一化事件流，匹配订阅后投递给 Workflow 或 Automation。

代码事件自动化最重要的设计是“事件事实与投递状态分离”：

1. 代码域发现事件，归一化为代码合并事件 / Outbox。
2. 为每个订阅生成独立的 delivery，记录谁需要处理、是否处理完成。
3. Workflow MR Consumer 和 Automation Consumer 各自消费，不共享一个全局 ACK。
4. Automation 用事件级 receipt + 稳定 idempotency key 保证同一配置对同一事件最多创建一个 Execution。
5. 仓库身份在事件进入系统时解析为稳定 RepoID，消费阶段不靠模糊路径比较。

这解决了“至少一次投递”下的重复执行、多个订阅互相抢 ACK、普通仓库 MR 发现不到等问题。

## 8. 多租户、认证与权限

### 8.1 三层边界

DeliveryAI 的权限边界分三层：

1. **AccountID**：一级租户边界。认证方式最终都必须产出可信 Principal，并绑定 AccountID。
2. **ProductID**：租户内的空间隔离边界。Product 子资源同时保存 `account_id + product_id`。
3. **资源与动作**：Product 成员、角色和具体 Action 决定能不能读、写、执行或管理。

`X-Top-Account-Id` 只是路由目标，不能单独证明调用方属于该租户；它必须与已验证 Principal 的 AccountID 一致。缺少 AccountID、缺少 Principal、跨租户或跨 Product 访问都要 fail-closed，并且不能通过错误信息泄露资源是否存在。

### 8.2 统一安全上下文

不同认证方式（企业 SSO、Identity Session、OAuth、CLI Token、Daemon Token、Service Identity）最终都收敛到统一的 Principal 和 SecurityContext。Service 和 Repository 使用同一安全上下文，不再各自从 `CurrentUser`、`CurrentAccountID`、Header 或请求体里拼身份。

Repository 层必须把租户条件写进查询：

```text
TenantRow.account_id == SecurityContext.AccountID
ProductChild.account_id == Product.account_id
ProductChild.product_id == Product.product_id
```

后台任务和异步队列也一样：每条任务保存租户和 Product 信封，消费时先恢复 SecurityContext，再访问租户数据；不能用无租户的上下文直接查业务表。

### 8.3 认证通道与凭据

- Manager 使用服务端签名凭据。
- EndUser 支持 SSO / OAuth / PAT / Cookie 等认证通道，具体以接口和部署配置为准。
- CLI / Daemon 使用独立的 CLI Token、Daemon Token 或运行时凭据。
- 模型、仓库、IM、对象存储等外部凭据使用加密存储或引用绑定，不进入日志、报告和命令参数。
- 预签名 URL 有短有效期和明确作用域；对象访问必须校验路径、归属和权限，防止路径穿越和越权。

## 9. 数据、产物与对象存储

### 9.1 业务数据库

业务数据以 MySQL 为主，核心表使用 `an_*` 前缀。常见数据包括：

- 空间、成员、角色、租户配置。
- 流程模板、节点、边、工作流实例、节点执行。
- Agent 模板、Skill、MCP、外部 Agent、运行环境。
- AgentSession、AgentTurn、事件、快照、租约。
- Conversation、Task、WorkItem、AutomationConfig、Execution。
- 评测集、评估器、评测任务、报告、优化任务。
- Outbox、工作队列、幂等回执、审计记录。

数据库设计不只追求“字段齐全”，还要保证：

- 唯一约束和幂等键能阻止重复创建。
- 事务边界覆盖同一业务对象的多张表。
- 行锁顺序固定，避免并发死锁。
- 状态和事实分开，历史 attempt 不被覆盖。
- 长任务不把外部调用放进数据库事务。

### 9.2 Artifact 协议 v2

产物从早期的 `file / commit / report` 扩展为五类：

| 类型 | 用途 | 存储方式 |
|---|---|---|
| `spec` | 多文件 Markdown 文档集 | 内联内容 |
| `file` | 单文件，文本或二进制 | 小文件内联，大文件走对象存储 |
| `commit` | 代码仓库 commit 信息 | 内联结构化信息 |
| `link` | 外部链接 | 只保存 URL，不抓取内容 |
| `bundle` | 多文件目录，例如 HTML 报告 | 对象存储前缀 + 服务端文件代理 |

所有产物都记录名称、类型、内容或存储 URI、大小、MIME、校验和和元数据。大文件、快照、附件和 bundle 使用对象存储；读取时通过权限校验和短有效期下载 URL 或文件代理返回。

`bundle` 使用对象存储目录而不是 zip，是为了让浏览器能直接解析相对路径的 HTML、CSS、JS 和图片；文件代理必须校验 `file_path` 在声明的文件列表里，防止路径穿越。

## 10. 可靠性、幂等与可观测性

### 10.1 幂等和并发

系统中的幂等通常分三层：

1. **请求幂等**：`ClientToken + RequestDigest` 或业务幂等键，重复请求返回原回执；同 token 换请求返回冲突。
2. **状态幂等**：重复的 Claim、ReportResult、事件投递、门禁提交和外部写入，不重复改变状态。
3. **数据约束**：唯一键、状态条件更新、行锁和 CAS 防止并发覆盖。

典型并发保护包括：

- 工作流实例和节点行锁。
- 任务行锁、候选工作流行锁。
- AgentTurn Claim 的事务条件更新和 lease fencing。
- 门禁回滚的预算锁与实例锁。
- 自动化事件 receipt 唯一约束。
- 对象存储上传的 checksum 和 HeadObject 校验。

### 10.2 Outbox、队列和恢复

外部副作用不直接依赖“请求成功”，而是通过 Outbox、工作队列或 reconciler 收敛：

- 节点完成写 Outbox，消费者推进下游或发送通知。
- 外部创建失败时保留状态和错误码，后台按预算重试。
- 结果不明时保留意图，等待对账，不盲目重复创建。
- 进程重启后从数据库状态继续，不依赖内存中的任务列表。
- 定时任务、Leader Election、锁和幂等回执保证多实例下只有一个执行者。

### 10.3 日志、指标与审计

可观测性至少覆盖四类信号：

- **请求与 Action**：Action、状态码、耗时、Request ID、错误分类。
- **工作流**：实例、节点、执行、重试、回滚、门禁、人工交互。
- **Agent 执行**：Session、Turn、Daemon、Registration、事件序号、lease、模型和 runtime。
- **外部依赖**：模型网关、Sandbox、对象存储、代码仓库、Webhook 和评测服务。

日志必须脱敏：不记录 AK/SK、Cookie、PAT、JWT、API Key、STS Token、请求正文和未脱敏的响应体。诊断时靠 Request ID、资源 ID、阶段、错误码和脱敏摘要定位，而不是打印原始凭据。

## 11. 前端架构

Web 端使用 React、Rspack，桌面端基于 Electron。前端不是简单的表单集合，它要处理多空间、多角色、长流程和实时状态：

- **路由与页面**：需求看板、需求详情、流程画布、Agent / Skill / MCP 配置、环境、自动化、知识库、产品上下文、评测中心、个人设置和空间设置。
- **API 层**：通过 BAM 生成的客户端或兼容层调用统一 Action，不手写一套与后端漂移的接口。
- **空间上下文**：当前空间、成员角色、个人 / 产品作用域影响页面可见性和可操作项；切换空间要清理旧请求，避免旧响应覆盖新页面。
- **长任务交互**：轮询或增量读取 Turn / 事件 / 执行状态，处理加载、空态、失败、重试、暂停、取消和人工交互。
- **状态恢复**：刷新后能从服务端恢复流程、会话、执行和产物，不依赖 localStorage 作为唯一真相。
- **安全展示**：凭据只显示掩码和状态，不在前端保存明文；敏感操作有确认和权限校验。

## 12. 评测与 E2E 如何接入架构

### 12.1 评测

评测体系分三层：

- **离线评测中心**：把评测集、评估器提交成实验，跑分并聚合报告。
- **工作流节点评估**：在工作流执行中做节点级门禁，决定完成、暂停或回滚。
- **评测优化系统**：问题池 → 评测集 → 基线 → 诊断 → 优化候选 → 复评 → 报告 → 人工采纳。

评测优化复用工作流和 Agent 执行：生成评测集、诊断报告、优化候选和候选复评都落到工作流节点；报告由后端生成，comparison 只列 delta，不替人判断好坏；采纳是独立事务，候选改名、来源切换、写回 `adopted_workflow_id`，重复调用幂等。

### 12.2 E2E

E2E 从外部验证系统级行为，不进入业务进程：

- API E2E 用公开接口验证资源、状态、执行、产物和清理。
- UI E2E 用自然语言用例 + agent-browser 两段式协议验证真实页面。
- 质量门禁用固定 DAG 聚合静态、只读、写入、L3、Journey 和报告。
- 测试事实 `FINAL_VERDICT` 与发布判断 `RELEASE_DECISION` 分离，只有带本轮证据的 `confirmed_product_bug` 阻塞发布。
- 探针、锁、SLO 和 `shadow → warn → block` 负责稳定性准入。

评测回答“Agent 或工作流在评测集上表现如何”，E2E 回答“真实产品链路能不能进入发布判断”，两者都需要版本冻结、证据和归因，但不能互相替代。

## 13. 关键模块实现清单

### 13.1 空间、成员与产品配置

空间是 DeliveryAI 的业务容器，成员和角色决定谁能配置流程、数字助理、环境、集成和自动化。空间初始化时会创建默认流程、默认 Agent 和系统级预置资源；产品级配置与个人级配置通过 `scope_type + scope_id` 隔离。

配置类资源的共同要求是：

- 写操作校验管理员或资源所有者，不能只靠前端隐藏按钮。
- 引用依赖时校验作用域，不能把个人 Skill 绑定到产品模板，或跨空间引用 MCP。
- 更新前冻结执行快照；运行中的实例不因模板被修改而漂移。
- 归档 / 删除要考虑引用关系，不能留下悬空 ID。

### 13.2 Agent 配置与运行时解析

Agent 模板把“角色”落到可执行配置：runtime、模型、System Prompt、Skill、MCP、外部 Agent、执行目标和工作区初始化信息。解析过程分两步：

1. **配置解析**：按当前空间和模板 ID 读取模板及依赖，校验权限、作用域、模型、Skill / MCP 可用性。
2. **运行时冻结**：在节点第一次创建 AgentSession 时生成 `AgentSessionBootstrapSpec`，冻结仓库、Prompt、Skill / MCP、环境引用、模型和执行目标；后续 Turn 不重新读取最新模板。

这样做的原因是“模板会变，执行要可复现”。如果每个 Turn 都重新解析模板，同一次任务的前后轮次可能使用不同配置，排障时无法判断结果差异来自哪里。

执行目标有两种：平台管理的 Sandbox runtime，或已登记的 AgentRegistration。前者由平台按 RuntimeType 创建 Sandbox，后者使用已登记设备的 runtime。两种目标通过互斥字段校验，避免同时给出两个执行目标。

### 13.3 工作流、节点与门禁

工作流模板是 DAG：节点描述职责、执行者、依赖和配置，边描述推进关系。工作流实例是模板在某一轮需求上的冻结副本。节点执行时，平台保存节点状态、执行 attempt、AgentSession、AgentTurn、人工交互和产物。

门禁 v2 的职责边界值得单独记：

- 主 Agent 执行成功只是“候选交付完成”，不等于节点完成。
- 独立评估 Agent 读取冻结的节点配置、上下文、最终输出、事件和产物，先提交不可覆盖的检查结论。
- 处置阶段再根据检查结论和允许动作提出完成、暂停或回滚建议；服务端校验权限、预算、合法目标和当前状态后执行。
- 人工放行是独立的覆盖操作，不把 `failed` 改写成 `passed`。
- 检查异常、证据不可读、模型超时和真实不通过分开处理，不能把运行异常伪装成质量结论。

### 13.4 知识、产品上下文与仓库规范

知识库和产品上下文服务于 Agent 的上下文供给：

- 知识文档、仓库规范、设计系统、产品上下文和附件通过不同资源类型管理。
- 仓库上下文来自代码仓库和版本快照，不是临时读取当前工作区。
- 产品上下文生成需要冻结源事实、触发执行、关联本轮产物，再做人审或规则核对；历史文件能打开不代表本轮生成正确。
- 知识引用进入 Agent 工作区时，要记录来源、版本和权限，不能把不可见知识注入给无权用户。

### 13.5 自动化与事件

自动化配置由触发源、执行主体、Agent、仓库范围、环境、提示词和会话策略组成。触发源包括 Cron、手动和代码仓库事件。执行时创建 AutomationExecution，再启动 WorkflowInstance；执行记录、产物、事件和清理分开保存。

代码仓库事件的关键实现是：

- 代码域负责发现、归一化和事件 Outbox；自动化域只做订阅匹配和执行。
- 每个订阅独立生成 delivery，避免多个消费者抢同一个 ACK。
- 同一配置对同一事件最多创建一个 execution，靠 receipt 和稳定幂等键保证。
- 仓库身份在事件进入系统时解析为稳定 RepoID，避免消费阶段依赖模糊路径。
- 事件发现与执行解耦，事件可以先落库，消费者失败后重试。

### 13.6 评测中心与优化闭环

评测中心负责评测集、评估器、评测任务、Case 和报告；评测优化系统在其上增加问题池、优化任务、工作流优化和采纳。两者都依赖统一的执行、产物和报告能力。

评测链路里几个实现点：

- 评测集和评估器有版本冻结；基线和候选必须同 benchmark、同 case 集合。
- 报告由后端生成，comparison 只列 delta，不判断好坏。
- 门禁一次通过率按工作流实例全部节点计算，首次门禁取最早一条记录。
- 优化任务创建冻结输入，启动生成、上传、导入和评测分阶段推进；外部写入结果不明时对账，不盲目重试。
- 采纳在事务里锁任务行和候选工作流，候选改名、来源切换、写回采纳 ID，重复调用幂等。

### 13.7 集成、OAuth 与 PAT

外部集成包括代码仓库、需求系统、IM、模型、对象存储和第三方 OAuth。集成的共同边界是：

- 外部凭据加密存储或由密钥系统注入，业务表只保存引用和状态。
- 回调、Webhook 和 OAuth 绑定都要校验来源、租户、状态和幂等。
- 用户级授权与产品级授权分开，不能拿管理员授权替代用户授权。
- 授权失效、撤销和过期要有明确状态，不能静默当成成功。
- 集成写入必须可清理；无法安全自动清理的动作进入 gate 外台账或专用环境。

### 13.8 一次需求执行的完整时序

把前面的模块串起来，一次需求执行大致是这样：

1. 用户创建需求或从对话生成需求，平台创建 WorkItem / Task。
2. Task 绑定流程模板，Orchestrator 创建 WorkflowInstance 并冻结本次输入和上下文。
3. DAG 找到 ready 节点，创建 NodeExecution；AI 节点创建 AgentSession / AgentTurn，并把绑定写回节点和执行。
4. 事务提交后触发 Sandbox provisioning；Daemon 注册、心跳并 Claim Turn。
5. Sandbox 里的代理服务拉起 Agent，注入 Skill、MCP、仓库、上下文、模型和环境。
6. Agent 执行工具调用和代码操作，持续上报 SessionEvent、产物和最终结果。
7. 主 Agent 成功后进入节点门禁；门禁通过则推进下游，不通过则按处置暂停或回滚。
8. 人工交互、重试、跳过或回滚都会生成新的执行事实，不覆盖旧结果。
9. 全部节点终态后，Task 和 WorkflowInstance 汇总结果；产物、报告和证据可回读。
10. 发布前由 E2E 和固定质量门禁验证真实 API、页面和关键链路；只有确认产品缺陷阻塞发布。

### 13.9 常见失败场景与恢复

| 失败场景 | 系统行为 | 恢复方式 |
|---|---|---|
| API 请求重复 | 幂等回执返回原结果，同 token 换请求冲突 | 客户端复用原 token 或生成新 token |
| 节点 ready 后 Runner 崩溃 | 事务回滚，未留下半绑定对象 | 下一轮 reconciler 重新创建 |
| Sandbox 创建失败 | Turn 保持 pending / failed，记录错误 | 重试 provisioning 或创建新 Turn |
| Daemon 失联 | lease 过期，旧 token 失效 | Reaper 放回 ready 或置失败，新 Daemon Claim |
| Agent 执行超时 | Turn 进入失败 / 取消收敛 | 新 Turn 重试，不覆盖旧结果 |
| 门禁评估异常 | 检查运行异常，不伪造 passed / failed | 有界重试或转人工 |
| 外部写入超时 | 保留意图和阶段，等待对账 | 对账确认后推进或显式重试 |
| 评测集不可比 | 不生成 comparison，保留原始报告 | 修正 case 集合或重新生成同版本评测集 |
| E2E 结果缺失 | 记 BLOCKED，不伪造 PASS | 补跑缺失用例并重新 collect |

## 14. 架构取舍与演进方向

### 14.1 已做出的关键取舍

| 取舍 | 选择 | 原因 |
|---|---|---|
| 单体还是控制面 / 数据面分离 | 控制面与执行面分离 | 请求处理、长任务和沙箱执行的生命周期不同 |
| 对话是否独立建执行引擎 | 复用工作流 + AgentSession | 避免多套执行、工具和上下文逻辑漂移 |
| Workflow 是否感知 Agent 内部 | 不反向依赖 | 降低领域耦合，方便替换 runtime |
| 外部副作用是否放事务 | 先写状态，后执行，再补偿 | 避免长事务和跨系统不一致 |
| 产物是否都进数据库 | 小内容内联，大文件 / bundle 走对象存储 | 控制数据库体积，支持浏览器直看 |
| 评测是否让 Agent 自报分数 | 后端生成报告和校验 | 保证口径可复算、可比较 |
| 门禁是否直接阻断发布 | shadow → warn → block | 用独立样本和 SLO 降低误伤 |

### 14.2 当前风险与待补项

从架构角度，后续仍要持续关注：

- **外部依赖和夹具**：外部需求系统、MCP、OAuth、真实仓库、可重置 HITL 和运行态节点仍会影响 E2E 与自动化闭环。
- **完整业务链验证**：Chat → 真实 Task → 全节点终态、产品上下文、CLI Bot 等链路还需要真实执行证据。
- **模型网关与沙箱**：授权传播、回收、失败补偿和真实推理需要持续联调；日志只能证明准备阶段，不等于推理到达。
- **数据迁移与旧契约**：钉版 IDL、legacy contract、旧任务表和历史数据需要在版本升级时保持兼容。
- **可观测性和成本**：多 Agent、多模型、多工具后，Token、耗时、重试和失败归因需要统一口径。
- **稳定性准入**：E2E 仍需要积累独立样本，不能把单轮通过当作稳定性。

## 15. 架构面试问答

### Q1. 为什么 API 不直接跑 Agent？

Agent 执行是长任务，涉及模型、工具、Sandbox、文件、重试和取消；如果放在 API 请求线程里，会拖住请求、难以扩缩容，也无法在进程重启后恢复。API 负责状态和编排，执行下沉到 Orchestrator、Daemon 和 Sandbox。

### Q2. 为什么 API 和 Orchestrator 要拆进程？

API 面向在线请求，强调低延迟和稳定；Orchestrator 面向后台推进，强调扫描、调度、补偿和恢复。拆开后可以独立扩缩容、独立发布，也避免后台长任务占用在线请求资源。

### Q3. 为什么 Workflow 保存 AgentSession 和 AgentTurn，而 Agent 不保存 Workflow？

依赖方向要单向：Workflow 是业务编排层，Agent 是执行能力层。Workflow 保存 ID 就能关联执行；Agent 不需要知道自己是哪个流程节点，方便复用、测试和替换 runtime。

### Q4. 一次 AI 节点执行怎么保证不重复？

节点 ready 后，Runner 在事务里锁定节点、按唯一键创建 NodeExecution、必要时创建 AgentSession 和 AgentTurn，并写回绑定；外部 provisioning 在事务提交后进行。重复 Runner 会被节点状态、唯一约束和锁挡住。

### Q5. Daemon Claim 为什么需要 lease 和 fencing？

Daemon 可能失联、重启或网络抖动。只把 Turn 标成 running 不够，必须有过期时间、lease token hash 和 attempt_no；旧 Daemon 恢复后不能拿过期 token 提交结果，否则会覆盖新执行者的状态。

### Q6. 门禁为什么要分“检查结论”和“处置动作”？

“交付是否满足要求”和“接下来完成、暂停还是回滚”不是同一个事实。检查结论必须不可覆盖，处置动作要受权限、预算、当前状态和服务端校验约束；分开后模型不能把 failed 直接改成 complete。

### Q7. 多租户怎么防止越权？

三层：认证产出可信 Principal 和 AccountID；请求绑定的 AccountID 必须和 Principal 一致；Repository 查询强制带 `account_id` 和 `product_id`，Product 操作再校验成员和角色。异步任务消费时也要恢复同样的租户上下文。

### Q8. 为什么用 Outbox 和 reconciler，不直接同步调用？

同步调用跨系统时，数据库提交和外部副作用无法保证原子性。Outbox 先把“要做什么”持久化，再异步投递；失败可重试，进程重启可恢复，结果不明可以对账，避免重复创建或状态卡死。

### Q9. Artifact 为什么分五种类型？

不同产物的存储和访问方式不同：Spec 是内联 Markdown，File 可能很大，Commit 是结构化信息，Link 只保存地址，Bundle 是多文件目录需要浏览器直接访问。拆类型后可以分别校验、存储、下载和做权限控制。

### Q10. 评测和 E2E 为什么要分开？

评测关注评测集上的能力、回归和优化对比；E2E 关注真实 API、页面、工作流和发布准入。离线评测不能替代真实系统链路，E2E 也不能替代评测集的细粒度分析和优化闭环。

### Q11. 当前架构最大的风险是什么？

不是某一个接口，而是跨系统链路的可验证性：外部依赖多、执行状态多、模型和沙箱行为有随机性。需要靠版本冻结、证据、幂等、补偿、SLO 和真实 E2E 样本，把“看起来跑通”变成“有证据地跑通”。

### Q12. 如果只记一句话，怎么概括 DeliveryAI 架构？

用控制面管状态和编排，用工作流统一执行载体，用 AgentSession / Turn / Daemon 把 Agent 执行解耦，用租户与权限守住边界，用 Outbox、幂等和恢复保证长链路收敛，最后用评测和 E2E 把质量变成可审计的决策。

## 16. 参考来源

- DeliveryAI 相关仓库的架构、需求、设计、运行手册和代码契约（截至 2026-12-23）。
- [评测功能全流程逻辑](../interview/evaluation-flow.md)、[评测实现细节问答](../interview/evaluation-qa.md)、[其他项目评测经验与实现对照](../interview/agent-evaluation-practices.md)。
- [端到端测试体系全流程逻辑](../interview/e2e-flow.md)、[端到端测试实现细节问答](../interview/e2e-qa.md)、[DeliveryAI 端到端测试体系](../projects/e2e.md)。
- [智能客服在 AI 时代的演进与业务实践](../research/ai-customer-service-practice.md)。
- [DeliveryAI 公有云与私有化部署架构](deliveryai-public-cloud-architecture.md)。
