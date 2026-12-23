# DeliveryAI 端到端测试体系

> 项目资料（脱敏）。整理日期：2026-12-23。素材来自 E2E 测试仓库文档、工作沉淀和项目复盘；具体数量、RunID、提交和证据以仓库最新报告为准。

## 1. 项目背景

DeliveryAI 是多 Agent 协作的研发交付平台，功能横跨空间、成员、流程、Agent 模板、Skill / MCP、需求执行、自动化任务、产品上下文、评测中心和外部集成。功能一多，单测和接口测试很难回答“整条用户链路有没有跑通”，发布前需要一个可审计的系统级关卡。

项目要解决三个问题：

1. **链路长**：一次需求交付会跨 Conversation、Task、WorkflowInstance、节点、产物和清理，任何一个环节断掉都不能算通过。
2. **入口多**：Manager API、EndUser API、EndUser UI、CLI Bot 的认证和可观察行为不同，不能互相替代。
3. **结论要可信**：环境阻塞、测试实现问题和真实产品缺陷混在一起时，发布判断会失真；每条结论都要能回到提交、用例、结果和证据。

## 2. 目标与边界

| 目标 | 边界 |
|---|---|
| 用公开 API 和真实浏览器验证核心用户链路 | 不调用内部接口绕过产品边界，不跑生产环境 |
| 建立可复跑的质量门禁、探针和固定报告 | 不把离线 CI 通过当成真实环境验收 |
| 区分测试事实和发布判断 | 不把环境问题、测试问题改写成 PASS，也不自动阻塞发布 |
| 所有写入可隔离、可清理、可审计 | 不删除非本轮资源，不把凭据写进日志、报告或截图 |

Manager UI 不在当前 UI E2E 范围内；Manager 管理控制面由 API E2E 覆盖。CLI Bot 作为独立链路记录，不混进普通网页 Chat。

## 3. 方案总览

仓库分为 `api-e2e`、`ui-e2e`、`docs` 和 `scripts` 四部分，整体按“事实源 → 执行 → 证据 → 判定”四层组织。

**图 1：DeliveryAI E2E 分层**

```mermaid
flowchart TB
  F["事实源<br/>IDL pin · Action scope · EnvRegistry<br/>Ginkgo labels · UI manifest / profile"] --> X["执行<br/>API Ginkgo · UI agent-browser<br/>quality-gate DAG · probe"]
  X --> E["证据<br/>JUnit / JSON · 截图 · 日志<br/>fixture / cleanup 账本"]
  E --> D["判定<br/>FINAL_VERDICT · 失败归因<br/>RELEASE_DECISION · 固定报告"]
```

| 模块 | 技术栈 / 组成 | 主要职责 |
|---|---|---|
| `api-e2e` | Go、Ginkgo v2、Gomega | Manager / EndUser API 用例、配置与认证、质量门禁、报告、拨测 |
| `ui-e2e` | Markdown 用例、manifest/profile、`agent-browser` | EndUser 页面自然语言用例、两段式 Agent 执行、结果契约与证据校验 |
| `cmd/e2ectl` | Go CLI | 增量 / 夜间选择、契约漂移、历史查询、SLO gate、报告辅助 |
| `docs` / `scripts` | Markdown、Bash、Python | 架构与当前状态、覆盖台账、离线 CI 和文档治理 |

## 4. 关键实现

### 4.1 API E2E

- 通过公开接口驱动：Manager 使用服务端签名凭据，EndUser 默认使用用户级访问令牌，不可用时才回退 Cookie。
- 真实环境用例带 `e2e` build tag；普通 `go test ./...` 只跑离线检查。
- 用例使用 `SpecContext`、`SpecTimeout`、`Eventually`、`Serial` 和 `DeferCleanup`，保证异步状态有界等待、写用例串行隔离、创建后立即登记逆序清理。
- 写操作经过三重门禁：登记环境、固定测试空间、`E2E_ALLOW_WRITE=true`；所有资源名称带唯一 RunID。
- Action 覆盖用钉版 IDL、`contracts/action-scope.json` 和真实用例三方对账；无法在共享用户态安全执行的 Action 登记到 gate 外台账，写清原因、Owner 和解封条件，不用占位 SKIP 冒充覆盖。

### 4.2 UI E2E 两段式 Agent 协议

UI 用例是 Markdown 自然语言，没有选择器和可执行步骤；调度环境又无法把 Agent 当成同步可执行文件调用。项目采用两段式协议：

1. `--emit-plan` 做会话预检，生成 `plan/<case_id>.json` 和 `plan/index.json`；预检不通过写 BLOCKED，绝不产出 PASSED。
2. 执行 Agent 按 `plan/index.json` 串行操作真实页面，逐步断言，写截图、console、network、errors 和 cleanup 证据，再用 `emit-result.sh` 回传结果。
3. `--collect` 用同一 RunID / profile 回收，校验结果结构、证据路径、时间戳、cleanup / residual 和 release assessment，最后写 `summary.json`。

结果契约要求 `PASSED` 必须有真实证据和完整 closure；证据只能位于本轮 RunID 目录，禁止绝对路径、`..` 和软链越界；结果缺失记 BLOCKED，非法结果或伪造 PASSED 记 FAILED。重试恢复的结果标 `FLAKY`，不能冒充稳定通过。

### 4.3 质量门禁与探针

固定 DAG 为 `gate-static-readonly → (gate-write ∥ gate-l3) → gate-journey → gate-aggregate`。required 节点只有 PASSED 放行，NOT_RUN、缺失、未知、超时或证据不可信都 fail-closed；`gate-aggregate` 无条件执行并保留上游失败原因。

探针在门禁外增加原子目录锁、陈旧锁接管、启动抖动、INT/TERM 子进程组终止、结构化告警和稳定退出码；趋势记录按去重 RunID 计算 `success_rate`、`environment_blocked_rate`、`flaky_rate`、`p95_ms`。门禁按 `shadow → warn → block` 顺序晋级，需要独立样本、`slo-gate` 通过、调度和告警路由生效，再人工审批启用发布阻断。

### 4.4 测试事实与发布判断

项目把两个结论分开：

- `FINAL_VERDICT`：本轮真实跑出的 PASS、FAIL、BLOCKED、FLAKY、SKIPPED 和覆盖完整度。
- `RELEASE_DECISION`：读取异常结果的 `release_assessment`；只有带本轮证据的 `confirmed_product_bug` 阻塞发布。

异常归因分四类：`confirmed_product_bug`、`confirmed_environment`、`test_issue`、`unconfirmed`。环境问题和测试问题保留原始异常但不自动阻塞；待核查不等于通过，也不能声明完整验收完成。

### 4.5 固定报告与证据

`make report-input` 扫描 Ginkgo JSON，按实际选中规格生成结构化输入；`make publish-report` 用固定 renderer 生成 HTML 和 manifest。manifest 记录输入、模板和 HTML 的 SHA-256，校验器重新渲染并逐字节比对，禁止手写或二次编辑 HTML。

报告只纳入 `NumAttempts > 0` 的实际选中规格；标签过滤产生的 Skip 不进入报告，运行时环境 Skip 映射为 BLOCKED。报告保留原始测试状态，不把环境或测试问题改写成 PASS。

## 5. 难点与取舍

1. **自然语言 UI 用例 vs 可执行确定性**：自然语言便于评审和维护，但执行结果不稳定；项目用两段式协议、结果契约、证据目录、路径校验和 fail-closed 把不确定性收住。
2. **测试状态 vs 发布决策**：二态门禁无法区分产品失败和环境问题；项目拆成 `FINAL_VERDICT` 和 `RELEASE_DECISION`，只有确认的产品缺陷阻塞发布。
3. **覆盖数量 vs 真实覆盖**：把 Action 登记成 blocked 不等于覆盖；项目把 gate 外 Action 做成可追踪台账，真实断言数量由 `make check-coverage` 动态计算。
4. **自动化 vs 隔离**：共享测试空间里并行写会互相污染；项目用唯一 RunID、`Serial`、逆序清理和 residual 记录换取可复跑性。
5. **门禁强度 vs 误伤**：一上来 blocking 容易误伤发布；项目先 shadow 观察，再用 SLO 和人工审批晋级。

## 6. 当前状态

截至 2026-12-23，当前结论：

| 维度 | 状态 | 说明 |
|---|---|---|
| 离线质量门禁 | 可用 | 构建、静态检查、单测、dry-run、Action 覆盖、UI 规范、runner 和文档治理由 `ci-gate.sh` 检查 |
| API 核心 P0 | 可执行 | 固定 `core-p0` label 可在真实环境运行，结果必须来自当前提交 |
| UI 核心链路 | 部分可执行 | 两段式执行已接入；外部需求系统能力和可访问 MCP 仍可能形成环境阻塞 |
| 报告 | 可用 | 固定 renderer 生成并校验 HTML 和 manifest |
| 发布判断 | 有条件可用 | 只有带本轮证据的 `confirmed_product_bug` 阻塞发布 |
| 稳定性准入 | 未完成 | 仍需累积独立样本并满足 SLO |

最新有效验证：核心 API 集合在候选分支完整执行通过；UI 核心 profile 完成一轮结果收集；部分外部前置仍阻塞；固定报告完成结构化归因并通过发布校验。

当前缺口：

- 真实流程导入需要外部需求系统官方工具能力和独立认证上下文。
- 需要经批准、无需敏感凭据且可从测试环境访问的 MCP endpoint。
- 需要串起 Chat 创建的真实 Task、Task 全节点终态、产品上下文生成和 CLI Bot 受理四条完整业务分支。
- 需要第二成员身份、可重置 HITL、OAuth 外部集成等专用夹具。
- 需要累积独立样本，达到 SLO 晋级条件；MR/PR 开关事件、沙箱事件派发、工作流评估唤醒等专项也还需要真实执行证据。

## 7. 项目价值

- 把散落的 API、UI 和外部集成验证收口到一套可审计的 E2E 体系。
- 用唯一 RunID、清理账本和证据目录保证测试结果可追溯、可复跑。
- 用固定 DAG、fail-closed、固定报告和 SLO 门禁支撑发布准入。
- 把“产品失败、环境阻塞、测试问题、待核查”分开，减少发布判断中的误判。
- 把 Action 覆盖、blocked 处置和当前缺口变成可持续维护的工程资产。

## 8. 相关文档

- [端到端测试体系全流程逻辑](../interview/e2e-flow.md)
- [端到端测试实现细节 · 面试问答](../interview/e2e-qa.md)
- [评测功能全流程逻辑](../interview/evaluation-flow.md)
- [其他项目评测经验与实现对照](../interview/agent-evaluation-practices.md)
