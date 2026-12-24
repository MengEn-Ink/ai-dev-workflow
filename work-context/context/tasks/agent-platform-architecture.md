---
task: Agent 平台六仓架构地图与新人阅读入口
category: CLI / Daemon
status: 文档可用（截至 2026-09-07，六仓 commit 快照；代码已前进，改动前先回读）
period: 2026-07 ~ 2026-09
owners: [本人]
---

# Agent 平台六仓架构地图与新人阅读入口

## 一句话结论

Agent 平台（Agentic Delivery）是「控制面 + 数据面」分离的六仓系统：API 服务是大脑和交通枢纽，Web 端是门户加 Electron 桌面端，repo-navigator 是代码地图，CLI/Daemon 装在开发者本机领活干活，代理服务在 Sandbox 里当 Agent 宿主和协议翻译，E2E 测试仓库站在外部做发版门禁。改东西前先用「改动归位速查」定仓，再读那个仓的技术文档。

## 目标与范围

- 目标：一张能直接用的仓库地图——每个仓库是什么、管哪块、关键接口在哪、文档在哪、新人按什么顺序读。
- 范围：六仓定位与依赖、端口与协议、关键接口、服务名、环境入口、改动归位。
- 非目标：不复述实现细节（各仓技术文档数百行，本文只做索引）；不写本地搭建与排障。
- 新人读起顺序：① 六仓全景与架构手册（架构图 + 名词表 + 端到端链路）→ ② 快速查询手册（测试环境入口、数据库控制台、Sandbox、发版流水线）→ ③ 接入手册（空间管理员 / 需求开发者 SOP）→ ④ 按要改的仓读对应技术文档 → ⑤ 用改动归位表确认落点。

## 关键决策（按时间）

| 决策 | 内容 | 依据 |
|---|---|---|
| 控制面 / 数据面分离 | API 不跑 LLM 推理和代码执行，只做编排、状态机、鉴权；真正执行下沉到 Daemon + Sandbox + 代理服务 | 全景手册第一章、api 文档系统概览（2026-09-07 / 09-02） |
| 代码检索独立成服务 | repo-navigator 单独部署，维护本地代码副本、建实体索引，被 API 通过 RPC 调；API 不自己扫代码 | repo-navigator 文档（2026-07-31） |
| 统一 Agent 执行链路 | 旧的灰度链路已下线，AI 节点只走 daemon 控制面 | api 文档工作流与 Agent 编排机制（2026-09-02） |
| apiserver / orchestrator 拆进程 | 工作流推进（Runner / Reconciler / ControlPlane / EventListener / Evaluation）只在 orchestrator，apiserver 只跑 Automation、RepositorySelection、Task、WorkItem、OAuthCron | api 文档启动流程（2026-09-02） |
| Agent 用 runtime 注册表抽象 | 换 Agent 只改运行时配置：按 stdio 拉起，不写新代码 | 代理服务文档多 Agent Provider 适配（2026-07-31） |
| Skill 由控制面定、代理服务落地 | 控制面决定装哪些 skill 并传 `WORKSPACE_SPEC`，代理服务解压到 `.agents/skills/`；市场 / 审批归 API | 代理服务文档 Skills 机制（2026-07-31） |

## 当前状态

**文档基线（截至 2026-09-07，全景手册登记的六仓 commit）**

- 六个仓库各自有 commit 基线，文档与代码存在时间差，改动前先回读。
- api 侧能力比文档更新：鉴权拆成 `oauth` / `sso` / `permission` 三块；多需求源 WorkItem（任务系统 / Jira / PingCode / 协作文档平台 Project）；Repository Selection 用 LLM 选仓；Sandbox 领域收口；Conversation 通用对话；Environment 加密环境变量；节点评估 Agent；Design System；节点回滚 / 跳过 / Hold；Agent Access Token。
- 环境入口都在跑：正式环境、任务系统测试空间、Demo 空间。
- repo-navigator、CLI、代理服务、web 四份文档都是 2026-07-31 写的，比全景手册还早，读之前先按代码核对一遍。

## 事实锚点

**六仓地图**

| 仓库 | 语言 / 栈 | 端口 | 管什么 |
|---|---|---|---|
| API 服务 | Go 1.25 / Hertz + Kitex | 6789 / 8888 | 产品空间、工作流 DAG 调度、Agent Turn 派发、AskUser、产物 / 知识库、鉴权 |
| Web 端 | React 19 + Rspack，Electron | 8080 / 8090 | 需求看板、工作流画布、Agent / Skill / MCP 配置、PAT 管理、桌面端 |
| 代码检索服务 | Go 1.25 / Hertz + Kitex | 6790 / 8889（文档口径，见待确认） | 维护代码副本、建实体索引、自然语言找文件 / 符号 |
| CLI / Daemon | TypeScript / Node ≥20 | CLI bin，Daemon 本地常驻 | 登录、初始化 workspace、提交任务、Daemon 领 Turn、注入 skill |
| 代理服务 | Go 反向代理 + Python 3.12 FastAPI | 80 / 443（Go）/ 8000（Python） | 拉起 Agent 进程、HTTP↔ACP(stdio) 转换、注入 Skills / AGENTS.md、会话快照与产物 |
| E2E 测试仓库 | Go + Ginkgo v2 / 大模型 + agent-browser | —（测试工程） | 跨 Web+API 的端到端质量门禁，发版前关卡（见 [deliveryai-e2e 卡](deliveryai-e2e.md)） |

依赖方向：Web / CLI / E2E 都指向 api；api 通过 RPC 调 nav；CLI/Daemon 驱动代理服务，代理服务再拉起 Agent 进程。api 是中心依赖，改它先看有没有被其他四个调用。

**关键接口**

| 入口 | 形态 | 说明 |
|---|---|---|
| api 对外 | `POST /api?Action=<Action>&Version=<date>` | 前端和 CLI 实际都走这个 HTTP JSON 网关，背后反射到 RPC；IDL 改完必须重新生成 |
| api 显式路由 | `/api/webhooks/*`、`/api/sso/*`、`/api/cli`、`/api/artifact-files/*`、`/api/app-update/*`、`/api/sandbox/token` | 不适合走反射的单独注册 |
| 运行时主 Action | `TriggerTaskExecution`、`GetWorkflowInstance`、`SubmitUserInteractionResponse`、`ResetWorkflowNode`、`RetryWorkflowNode`、`CancelWorkflow` | 触发、查询、人工交互、重试 |
| Daemon 控制面 Action | `ReportAgentDaemonHeartbeat`、`ClaimAgentTurns`、`AppendAgentSessionEvents`、`ReportAgentTurnResult`、`ReportAgentTurnArtifact` | Daemon 心跳、领 Turn、回流事件与产物 |
| nav 对外 | `POST :6790/api?Action=<Action>`；Thrift `RepoNavigatorService` | `ListRepos`、`ListBranches`、`GetCommitDiff`、`SearchCode`、`LocateRelevantCode`、`GetFileContent`、`RefreshRepoIndex` |
| 代理服务 | Python `/tasks`、`/sessions`、`/invoke`、`/reconnect`、`/chime-in`、`/abort`、`/internal/v1/health`；Go `/proxy/workspaces/:workspaceid/*path` | SSE 走 invoke / reconnect，Go 层把请求按 workspace_id 路由到 Sandbox 的 8000 |
| CLI | `init/doctor/run/daemon/spec/skills/artifacts` | `run` 默认 `--mode plan`；Daemon 默认 idle，要 runner 模式才领活 |

**服务与环境**

| 对象 | 说明 |
|---|---|
| api / nav 服务名 | 平台命名空间下的两个服务（测试环境 / Prod） |
| 测试环境数据库 | 独立测试库（控制台入口见快速查询手册） |
| Sandbox | 平台提供的沙箱服务（两份文档写法略有差异，见待确认） |
| 发版 | 正式流水线与测试流水线；发版权限找对应负责人 |
| 需求侧 | 任务系统测试空间、Demo 空间 |
| 排查三张核心表 | 工作流实例 → 实例节点 → 节点执行；Agent 链路再加 Agent Turn / Session |

**改动归位**

| 要改的东西 | 落在哪 |
|---|---|
| 页面、交互、前端流 | Web 端：`src/pages`、`src/components`、`src/api` |
| 接口、编排、状态机、鉴权、AskUser、产物 | API 服务：`internal/domain`、`internal/application/service`、IDL |
| 代码检索、NL 找文件 / 符号 | repo-navigator：`internal/domain/{indexer,retriever}`、`api/repo` |
| CLI 命令、Daemon 行为、Turn 申领 | CLI / Daemon：`cli/src/commands`、`cli/src/daemon` |
| Agent 拉起、ACP 协议、Skill 注入 | 代理服务：Python 应用、Go 反向代理、`skills/` |

## 未完成项与下一步

- [ ] 四份 2026-07-31 的仓文档按当前分支回读一遍，把端口、服务名、默认 runtime 的过期值改掉。
- [ ] 确认 api 主分支到底是哪一个，统一全景手册和 api 文档的表述。
- [ ] 把「本地跑工作流必须同时起 apiserver + orchestrator」写进新人上手清单；这是最容易漏的一步。
- [ ] 核对全景手册引用的《本地部署与问题排查手册》是否仍与当前启动方式一致。
- [ ] 补一张「Agent 一次执行」的最小链路图：Task → Instance → Node Execution → Session/Turn → Daemon Claim → 代理服务 → Agent，替代现在散在四份文档里的描述。

## 证据索引

| 日期 | 文档 | 用途 |
|---|---|---|
| 2026-09-07 | Agentic Delivery 六仓全景与架构手册 | 架构全景、六仓角色、名词表、端口、改动归位（最新最全，先读这篇） |
| 2026-09-07 | API 服务 技术文档（新手上手指南） | api 分层、DI、启动顺序、Action 分组、常见坑（最厚） |
| 2026-07-31 | Web 端 技术文档 | 前端路由、API 层、Electron、本地启动 |
| 2026-07-31 | 代码检索服务 技术文档 | 索引与检索链路、接口清单、端口 |
| 2026-07-31 | CLI / Daemon 技术文档 | 命令族、Daemon 目录与 Turn 申领、Skill 安装、登录 |
| 2026-07-31 | 代理服务技术文档 | Python/Go 双层、runtime 注册表、provision、Skills 落点 |
| 2026-07-31 | Agentic Delivery 快速查询手册 | 测试环境 / 数据库 / Sandbox / 发版 / FAQ |
| 2026-07-28 | Agentic Delivery 接入手册 | 产品 SOP、仓库地址、Demo 空间与体验流程 |

## 待确认

- **api 默认分支**：全景手册与 api 技术文档记录的基线分支不同，两处不能同时成立。
- **repo-navigator 端口**：全景手册与 nav 自身文档写的端口不一致，可能一个是配置值一个是历史默认值，需回读 `configs/config.yaml`。
- **Sandbox 服务名**：两份手册写法略有差异，判断不了是同一服务的别名还是两个组件。
- **代理服务默认 runtime**：代理服务文档与 CLI 文档写的默认值不同，是控制面派单与本地直跑两条不同默认值，还是版本漂移，没有直接说明。
- **CLI / Daemon-manager 是谁**：api 文档提到一个共享组件，但六仓清单里没有这个仓库。要么是文档遗留，要么真有第七个仓没进地图。
- **代理服务归属**：其余五仓都在统一组织下，代理服务在个人命名空间。是否计划迁组未知，申请依赖权限时按个人仓走。
