---
task: DeliveryAI 端到端测试体系与核心 P0 链路门禁
category: CLI / Daemon
status: 进行中（截至 2026-12-23：离线门禁和 API 核心 P0 可执行；UI 核心部分可执行；稳定性准入未完成）
period: 2026-08 ~ 2026-12
owners: [本人]
---

# DeliveryAI 端到端测试体系与核心 P0 链路门禁

## 一句话结论

体系已经从早期三态门禁演进为 API / UI 分层、两段式 UI Agent 协议、固定质量门禁 DAG、测试事实与发布判断分离、固定报告和探针 / SLO。截至 2026-12-23，离线门禁和 API 核心 P0 可执行，UI 核心部分可执行，报告可用；稳定性准入尚未完成，外部夹具和若干完整业务链路仍是主要缺口。

## 目标与范围

- 目标：用一套可审计的端到端门禁覆盖 Manager API、EndUser API 和真实浏览器 UI，作为 DeliveryAI 发版前的关卡；测试事实与发布判断分开，只有带本轮证据的确认产品缺陷阻塞发布。
- 范围：`E2E 测试仓库`（api-e2e + ui-e2e + cmd/e2ectl），登记环境 `stg` / `pre`（`test` 为历史别名）与固定测试空间；核心范围以 Ginkgo label、UI profile 和仓库文档为准，具体数量以 `make check-coverage` 与 `ui-e2e/runner/manifest.json` 为准。
- 非目标：不做 prod E2E；不把办公网或普通沙箱的网络可达当产品质量结论；不把 Markdown 用例检查当成浏览器回归；不让模型自动准出。
- 口径来源：当前以仓库 `docs/e2e-core-worklist.md`、`docs/e2e-stage-summary.md` 和 `make check-coverage` 为准；2026-09-18 的 199 条 EndUser / 45 条 P0 只作历史参考。

## 关键决策（按时间）

| 决策 | 内容 | 依据 |
|---|---|---|
| 三态门禁 | 只用 PASS / FAIL / BLOCKED；BLOCKED 默认阻断，退出码 2 | 体系文档 §6（2026-09-01） |
| 白名单收口 | 只认两个精确环境签名可 `non_blocking=true`，写成模糊关键词的一律不认；白名单必须有 owner 和过期时间 | 同上 §6.2 / 七（2026-09-01） |
| 唯一环境 | 固定 APIG + 固定 ProductID + `E2E_TARGET_ENV=test`，写操作双开关 `E2E_ALLOW_WRITE=true` | 同上 §三（2026-09-01） |
| 看门狗改按进展续期 | 15 分钟不再是硬墙：连续 300s 无输出判卡死，单阶段上限 1800s，整次 2700s | 同上 §9.3 + MR [MR]（2026-09-01） |
| 唯一 DAG | `gate-static-readonly →（gate-write ∥ gate-l3）→ gate-journey → gate-aggregate`；aggregate 必跑且不得覆盖上游红灯 | v0.6 方案 §6（2026-09-15） |
| 不认「登记＝通过」 | 194/194 只是 main@[SHA] 的 inventory 快照，不等于客户旅程跑通 | 同上 §1 / §8（2026-09-15） |
| 不直接开 blocking | 先 M4a shadow 至少 10 次完整运行，再新开 ≥30 次独立样本窗口审批 M4b | 同上 §11（2026-09-15） |
| 借 Flux 只补上层 | 补「Spec → 验收 → 用例 → 运行 → 证据」可追踪链，不重做执行器、不让模型改计划自动准出 | Flux 借鉴 §三/§五（2026-09-23） |
| BLOCKED 要拆类 | 5 项 BLOCKED 拆成误阻塞、前端竞态、可见性缺口、环境缺口、基建缺口，不再统一算环境异常 | P0 解封方案 §二（2026-09-23） |

> 2026-12-23 的现行实现已演进为分环境 `stg` / `pre`、EndUser 默认 PAT + Cookie 兜底、两段式 UI Agent 协议、`shadow → warn → block` 晋级；历史决策保留用于复盘，不再作为当前配置口径。

## 当前状态（截至 2026-12-23）

> 来源：`E2E 测试仓库` 仓库 `origin/main` 的 `docs/e2e-stage-summary.md`、`docs/functional-architecture.md` 和 `docs/e2e-core-worklist.md`。具体 RunID、提交、执行 ID 和证据链接不在任务卡维护，以最新报告 Artifact 为准。

| 维度 | 状态 | 说明 |
|---|---|---|
| 离线质量门禁 | 可用 | build、vet、race、Ginkgo dry-run、Action 覆盖、UI 规范、runner 和文档治理由 `scripts/ci-gate.sh` 检查 |
| API 核心 P0 | 可执行 | 固定 `core-p0` label 可在真实环境运行，结果必须来自当前提交 |
| UI 核心链路 | 部分可执行 | 两段式执行已接入；外部 外部需求系统 能力和可访问 MCP 仍可能形成环境阻塞 |
| 报告 | 可用 | `report-input.json` 经固定 renderer 生成并校验 HTML 与 manifest；测试状态和发布判断分离 |
| 发布判断 | 有条件可用 | 只有带本轮证据的 `confirmed_product_bug` 阻塞发布；环境问题和待核查项不改写原始状态 |
| 稳定性准入 | 未完成 | 仍需按 `e2e-probe-and-slo.md` 累积有效样本并满足 SLO |

最新有效验证：核心 API 集合在 MR 源分支完整执行通过；UI 核心 profile 完成一轮结果收集，空间初始化、成员角色和定时自动化闭环通过；真实流程导入、MCP 绑定和 外部需求系统 需求创建因外部前置缺失阻塞；固定报告对 API 与 UI 结果完成结构化归因并通过发布校验。

当前缺口：

- 真实流程导入需要 外部需求系统 官方工具能力和独立认证上下文。
- 需要经批准、无需敏感凭据且可从测试环境访问的 MCP endpoint。
- 需要串起 Chat 创建的真实 Task、Task 全节点终态、产品上下文生成和 CLI Bot 受理四条完整业务分支。
- 需要第二成员身份、可重置 HITL、OAuth 外部集成等专用夹具。
- 需要累积符合要求的独立样本，达到 SLO 晋级条件。
- MR/PR 开关真实事件、沙箱事件派发、工作流评估唤醒等专项已有设计或用例，真实执行和证据仍待补齐。

## 项目资料与问答

- [DeliveryAI 端到端测试体系](../../docs/projects/e2e.md)
- [端到端测试体系全流程逻辑](../../docs/interview/e2e-flow.md)
- [端到端测试实现细节 · 面试问答](../../docs/interview/e2e-qa.md)

## 历史基线（2026-09-23）

**框架能力（截至 2026-09-15，main@[SHA]）**

- Action 覆盖：Expected 194 / Registered 194，可执行 129，blocked 65；`go test ./...` 全绿（只是框架单测健康）。
- UI 资产：22 个 Markdown 用例 + 5 个 manifest；`run-case.sh` 固定返回 READY + NOT_RUN，`result_is_test_evidence=false`，真实浏览器 `executed = 0`（09-15 基线）。
- 执行编排：`run-all.sh` Wave 1 并行（静态、ui-contract、manager-readonly、enduser-readonly）+ Wave 2 串行写；`cmd/e2ectl` 提供增量 / 夜间选择、契约漂移、quarantine、动态分片、失败历史与 SLO。

**核心 P0 结果（截至 2026-09-23）**

| 时间 | 范围 | 结果 |
|---|---|---|
| 09-18 | API 12 + UI 7 | API 9 PASS / 3 BLOCKED，UI 1 PASS / 6 BLOCKED，合计 10 PASS / 0 FAIL / 9 BLOCKED，总判定 BLOCKED |
| 09-20~09-22 | 同一 commit `[SHA]` 连跑 5 轮 | 逐项在 PASS / FAIL / BLOCKED 之间摆动，最新轮 UI 0 PASS / 1 FAIL / 5 BLOCKED；BASIC-002 是唯一被判定为真实产品 Bug 的项（后端 GetProduct/ListProductUsers 有该成员，前端两页都不显示），但跨轮也出现过 PASS |
| 09-22 20:04 | core-ui6 | 汇总 1 PASSED / 1 FAILED / 4 BLOCKED，STATUS: FAIL |
| 09-23 | core-ui6 复跑 `e2e-20260923-[ID]-p0-ui6-rerun2` | 5 项 BLOCKED 逐项定性：需求同步是误阻塞（Task 已建，`TaskID=[ID]`、`WorkItemID=[ID]`、`Status=unready`），空间列表是前端 `useProductSpaces.ts:385-394` 冷启动竞态，自动化模板是跨凭据可见性缺口，MCP 缺正式夹具，任务系统模板池五项能力未实现 |

- 走通的部分：`enduser-smoke` 覆盖侧栏收展、空间搜索切换、刷新保持；API 侧流程创建、流程导入、Skill 上传、Agent 模板、AI 节点、对话建需求、启动执行、自动化配置与定时触发都有真实断言（09-18）。
- 门禁状态：blocking 未启用，M4a（shadow）与 M4b（blocking 审批）都没开始；`E2E_ALLOW_PRODUCT_CREATE` 默认不开，SPACE 创建类用例仍 SKIPPED。
- 平台判读陷阱：DeliveryAI 记录显示 succeeded 只代表编排跑完；业务结论要看 `summary.json`，多轮出现过「平台 succeeded、业务 FAIL」。

## 事实锚点（截至 2026-12-23）

| 对象 | 值 |
|---|---|
| 仓库 | `E2E 测试仓库`（main） |
| 子项目 | `api-e2e`（Go + Ginkgo v2 / Gomega；Manager 服务端签名凭据，EndUser 默认 PAT、Cookie 兜底）；`ui-e2e`（Markdown 自然语言用例 + agent-browser）；`cmd/e2ectl` |
| 环境 | 登记环境 `stg` / `pre`，`test` 为历史别名；`local` 用于本地服务和测试数据库；不跑生产 |
| 认证 | EndUser 默认 `E2E_ENDUSER_PAT`，PAT 不可用时 Cookie 兜底；Account ID 由 `/api/sso/me` 推导；第二成员使用独立凭据 |
| 写门禁 | 登记环境 + 固定测试空间 + `E2E_ALLOW_WRITE=true`；每轮唯一 RunID；只清理本轮资源 |
| UI 协议 | `emit-plan` → Agent 执行 → `emit-result` → `collect`；`emit-plan` 绝不产出 PASSED；缺结果记 BLOCKED |
| 退出码 | `0` PASS / `1` FAIL / `20` BLOCKED / `21` 锁占用跳过 / `22` 中断或锁超时 / `2` 配置错误 |
| 质量门禁 | `gate-static-readonly → (gate-write ∥ gate-l3) → gate-journey → gate-aggregate`；required 节点只有 PASSED 放行 |
| 结果判定 | `FINAL_VERDICT` 记录测试事实；`RELEASE_DECISION` 读取 `release_assessment`，只有 `confirmed_product_bug` 阻塞发布 |
| 证据链 | JUnit / Ginkgo JSON、`summary.json`、截图、日志、console / network、fixture / cleanup 账本；报告由固定 renderer 生成并校验 manifest |
| 关键文件 | `api-e2e/qualitygate/`、`api-e2e/config/registry.go`、`api-e2e/contracts/action-scope.json`、`ui-e2e/runner/manifest.json`、`ui-e2e/runner/core-ui6.profile.json` |
| 覆盖口径 | `make check-coverage` 动态口径；2026-12-23 的 `origin/main` 矩阵有 207 条真实断言；历史 09-15 基线为 194 expected/registered、129 可执行、65 blocked |
| 当前阶段 | 离线门禁和 API 核心 P0 可执行；UI 核心部分可执行；报告可用；发布判断有条件可用；稳定性准入未完成 |

## 未完成项与下一步

- [ ] 补齐 外部需求系统 官方工具能力和独立认证上下文，解除真实流程导入阻塞。
- [ ] 提供经批准、无需敏感凭据且可从测试环境访问的 MCP endpoint。
- [ ] 串起 Chat 创建的真实 Task、Task 全节点终态、产品上下文生成和 CLI Bot 受理四条完整业务分支。
- [ ] 提供第二成员身份、可重置 HITL、OAuth 外部集成等专用夹具。
- [ ] 按 `e2e-probe-and-slo.md` 累积独立样本，完成 `shadow → warn → block` 晋级。
- [ ] 补齐 MR/PR 开关真实事件、沙箱事件派发、工作流评估唤醒等专项的真实执行证据。
- [ ] 每个发布候选生成新的固定报告 Artifact，不拿历史报告替代本轮证据。

## 证据索引

| 日期 | 文档 | 用途 |
|---|---|---|
| 2026-12-23 | `E2E 测试仓库` 仓库 `origin/main`：`functional-architecture.md`、`e2e-core-worklist.md`、`e2e-stage-summary.md`、`e2e-probe-and-slo.md`、`ui-agent-executor-protocol.md` | 当前架构、两段式 UI 协议、固定 DAG、报告 / 发布判断、探针 / SLO 和当前缺口（现行事实源） |
| 2026-09-23 | 核心 P0 报告 BLOCKED 排查与解封方案 | 5 项 BLOCKED 逐项定性、修复顺序、复测准入（最新结论看这篇） |
| 2026-09-23 | 研发流水线平台 Flux 方法对 E2E 的借鉴与优化建议 | 四层补强方向、P0/P1 路线、不建议照搬的五条 |
| 2026-09-22 | 核心 P0 UI 用例阻塞分析 | 五轮波动矩阵、BASIC-002 唯一真实 Bug、记录被级联删除的过程证据 |
| 2026-09-18 | 核心 P0 链路测试结果汇报 | 12 API + 7 UI 逐项结果、45 条 P0 缺口分布 |
| 2026-09-15 | 端到端自动化质量卡口落地方案 v0.6 | main 基线实测、唯一 DAG、fail-closed、J1~J6、里程碑与预算（方案正本） |
| 2026-09-01 | 端到端测试体系：架构、执行门禁与优化方案 | 三态定义、环境硬门禁、环境变量、看门狗、Runbook（MR [MR]） |
| 2026-09-18 | MR [MR] | 核心 P0 用例与报告改动 |
| 2026-09-23 | MR [MR] | 解封轮代码（head `[SHA]`） |

## 历史口径与现行文档差异

以下为 2026-09 的旧口径，面试或复盘引用时要带日期；当前以 `E2E 测试仓库` 仓库 `origin/main` 文档为准。

| 项目 | 2026-09 历史口径 | 2026-12-23 现行口径 |
|---|---|---|
| Action 总数 | 09-01 记 189/189，09-15 记 194/194；统计口径变化未说明 | `make check-coverage` 是唯一动态口径；无法在共享用户态安全执行的 Action 登记到 `action-scope.json` 的 gate 外台账；2026-12-23 矩阵有 207 条真实断言 |
| 核心 P0 UI 条数 | 09-18 写 12 API + 7 UI；09-20 起为 core-ui6 | 当前以 `core-ui6` profile 和 `ui-e2e/runner/` 为准，不手工维护数量 |
| 门禁是否已接 CI | 09-22 CI 出现 E2E gate failed/succeeded，无法判断跑的是哪一层 | CI 只跑静态和离线检查；真实环境由手动任务或定时拨测执行；发布阻断按 `shadow → warn → block` 晋级，当前稳定性准入未完成 |
| 白名单 / blocked | 09-01 两个精确白名单签名；09-15 要求 65 blocked 全部 disposition | 现行用 gate 外 Action 台账 + 探针 SLO 晋级；不再把 blocked 当通过，也不再生成占位 SKIP |
| 5 小时 SLO | v0.6 §0 不批准对外承诺 5 小时，§11.3 又写 `p95 ≤ 5h` | 当前阈值在实现和测试中，`slo-gate` 按去重 RunID 的观察窗判断；不对外承诺固定 5 小时 |
| Wiki 用例映射 | 09-23 时 199 条 EndUser / 45 条 P0 与仓库 22 个 UI Markdown + 5 个 manifest 没有对账表 | 现行有 `docs/e2e-wiki-usecase-coverage.md` 维护 Wiki 场景到仓库资产的映射 |
