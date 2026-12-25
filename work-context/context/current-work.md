# 当前工作总览

> 截至 2026-12-23。公开脱敏版：保留方向、方法和状态结构，移除内部链接、真实资源 ID、人名、内部指标和具体安全细节。动手前仍以当前平台回读为准。

## 一、看板建设与度量方向

### 三条看板线

| 看板 | 覆盖 | 关键指标 | 当前状态 |
|---|---|---|---|
| 平台特性使用看板 | 集群规模、节点 / GPU、组件版本、节点池、Profiling、自服务、弹性、存储、故障自愈 | 节点 / GPU 渗透率、版本分布、托管覆盖率、升级成功率、组件覆盖率、Profiling 调用与覆盖、弹性耗时 | 持续迭代；上游数据质量仍需巡检 |
| 客户经营看板 | 新增 / 流失 / 活跃 / 非活跃客户、腰尾部客户、数据库 / EIP / 对象存储、自服务 / 自愈 | 客户明细宽表，统一最近 30 天口径 | 以客户经营数据平台实现为准 |
| 研发效能周会大盘 | 过程页、结果页、汇报线 / 产品线集成、北极星指标 | 交付率、插入率、如期交付率、积压率、吞吐量、交付时长 P80 / P90、需求基线、未如期交付、冻结后终止 / 删除 | 核心口径已落地；部分口径和链路仍在迭代 |

### 指标口径与事实正本

- [研发效能指标口径](facts/engineering-effectiveness-metrics.md)：集合定义、交付率 / 插入率 / 如期交付率 / 积压率 / 吞吐量 / 交付时长公式、冻结基线与月结边界。
- [平台看板指标口径](facts/platform-board-metrics.md)：特性使用、预置控制面、存储、组件风险、e2e、故障与自愈、集群规模与客户。
- [数据集手册索引（上）](facts/dataset-catalog.md)、[数据集手册索引（下）](facts/dataset-catalog-2.md)：数据集检查清单、口径和常见坑。
- [看板建设规则与 Badcase 约束清单](tasks/charts-dashboard-rules.md)：用户要求、业务专属、Badcase 和待确认建议四层规则。
- [过期 / 冲突登记](obsolete.md)：口径冲突、重复文档和数据疑点。

### 数仓建模与数据链路

- **分层**：ODS → DWD → DWS → ADS。
- **宽表**：需求明细宽表（需求描述、状态、规划月份、优先级、流程、来源、模块、分级、版本、参与人员、标签、MR 信息等）；需求聚合表（端到端耗时、研发耗时、人力投入、插入 / 如期交付等）。
- **其他**：客户明细宽表、统一日成员数据集、月度结果数据集。
- **链路**：Kafka → FaaS → 数仓；日结 / 月结调度依赖；多地域发布后按同一口径对账。

### 数据质量与巡检

- 上游 Hive 表巡检：分区产出时间、行数波动、字段空值率、主键重复、枚举异常和口径一致性。
- 常见问题：ETL 停摆、表废弃、字段为空、重复、口径不一致、分区滞后。
- 看板巡检：先查上游分区和任务，再查数据集 SQL、调度依赖、图表固定日期和筛选条件。

### 任务卡（charts）

| 任务 | 状态 |
|---|---|
| [冻结后终止/删除口径修复与月度结算恢复](tasks/charts-frozen-termination-and-settlement.md) | 阻塞：口径和月结回归未闭环 |
| [月度结算恢复与空图排查](tasks/charts-settlement-recovery.md) | 阻塞：月结和补数待回读 |
| [研发过程数据日事实改造](tasks/charts-date-fact-refactor.md) | 阻塞：过程快照与日事实待统一 |
| [需求交付率与积压率等结果指标集成](tasks/charts-requirement-delivery.md) | 进行中：结果指标和筛选树待补齐 |
| [平台特性使用看板建设与预置控制面扩展](tasks/platform-feature-board.md) | 进行中 |
| [平台看板上游数据异常排查](tasks/platform-upstream-incident.md) | 进行中：问题模式化跟踪 |
| [存储方向埋点与存储特性看板](tasks/platform-storage-instrumentation.md) | 采集链路已有上线证据；看板验证待补 |
| [GPU Profiling 可视化报表](tasks/gpu-profiling-report.md) | 计划中 |
| [客户经营核心联络人与数据库新流失口径](tasks/customer-ops-contact.md) | 口径以客户经营数据平台为准 |
| [组件风险版本与 e2e 测试指标](tasks/platform-addon-risk.md) | 待验证 |
| [集群规模与客户资源指标](tasks/platform-capacity-customer.md) | 待验证 |
| [containerd 版本分布图表规格](tasks/containerd-version.md) | 待验证 |
| [故障大类与自愈成功率看板](tasks/platform-fault-selfheal.md) | 待验证 |
| [看板建设规则与 Badcase 约束清单](tasks/charts-dashboard-rules.md) | 有效 |

## 二、Agent 端到端测试

- **任务卡**：[端到端测试体系与核心 P0 链路门禁](tasks/deliveryai-e2e.md)
- **项目资料**：[项目资料](../docs/projects/e2e.md) · [全流程逻辑](../docs/interview/e2e-flow.md) · [实现细节问答](../docs/interview/e2e-qa.md)
- **一句话**：API、UI、质量门禁、固定报告和拨测已形成体系；核心 API 可执行，UI 核心部分可执行，报告可用，发布判断有条件可用，稳定性准入未完成。
- **模块**：API E2E（Go + Ginkgo）、UI 两段式 Agent 协议、固定质量门禁 DAG、固定报告、探针与 SLO。
- **关键设计**：登记环境 + 固定测试空间 + 写开关；required 节点只有 PASSED 放行；`FINAL_VERDICT` 与 `RELEASE_DECISION` 分离；只有带本轮证据的 `confirmed_product_bug` 阻塞发布；探针按 `shadow → warn → block` 晋级。
- **当前缺口**：外部依赖、专用夹具、真实流程导入和稳定性样本仍需补齐。

## 三、评测功能

- **任务卡**：[评测优化系统（问题池 / 评测集 / 报告 / 采纳）](tasks/deliveryai-evaluation.md)
- **流程与问答**：[评测全流程](../docs/interview/evaluation-flow.md) · [实现细节问答](../docs/interview/evaluation-qa.md)
- **横向对照**：[其他项目评测经验](../docs/interview/agent-evaluation-practices.md) · [评测公开资料补编](../docs/interview/agent-eval-public-update-2026-12.md)
- **链路**：问题池 → 优化任务（创建冻结输入 → 启动生成 → 校验 → 导入）→ 评测集 → 基线 / 候选评测 → 报告 → 回放 → 人工采纳。
- **关键实现**：创建与启动分离、幂等键、重新发起原地重置、多需求合并、报告可比性、门禁一次通过率、采纳克隆和模型兜底。
- **当前状态**：问题池、优化任务、报告与回放已跑通；部分导入、真实模型链路和完整业务闭环仍在验收中。

## 四、智能客服资料

- **智能客服实践**：[演进、RAG、生产级 Harness、业务差异与评测](../docs/research/ai-customer-service-practice.md)
- **RAG 链路**：[检索、Rerank、角标溯源、缓存与降级](../docs/research/rag-knowledge-retrieval-dialogue.md)
- **平台退潮**：[从 Coze 企业版下线看 AI 工作流平台退潮](../docs/research/ai-workflow-platform-shift.md)
- **产品格局**：[2026 智能客服产品格局与工程落地现状](../docs/research/customer-service-landscape-2026.md)

## 五、其他在办任务

| 方向 | 任务卡 | 状态 |
|---|---|---|
| 工作流 / 任务系统集成 | [节点与工作流集成](tasks/task-workflow.md)、[工作项字段补齐](tasks/task-data-model.md)、[工作台可见性](tasks/workbench-requirement.md)、[节点鉴权](tasks/onboard-auth.md) | 待验收 / 阻塞 |
| 安全与稳定性 | [安全治理复盘](tasks/proxy-security.md) | 方法复盘；具体细节不公开 |
| Demo 空间 | [多平台 Demo 集成](tasks/deliveryai-demo-integration.md) | 部分通过 |
| 架构资料 | [六仓架构地图](tasks/agent-platform-architecture.md) | 文档可用 |
| 待推进 MR | [多仓待推进 MR](tasks/pending-mrs.md) | 待合并 / 已归档 |
| 规范 | [MR 评论闭环与描述规范](tasks/work-methods.md) | 可用 |
| 规范 | [MR 评审自动化](tasks/mr-review-automation.md) | 可用（经验未采纳） |

## 相关入口

- [技术架构](../docs/architecture/deliveryai-architecture.md)
- [公有云与私有化部署架构](../docs/architecture/deliveryai-public-cloud-architecture.md)
- [背景技术](../docs/knowledge/tech-background.md) · [技术名词表](../docs/knowledge/tech-glossary.md)
- [看板项目介绍](../docs/projects/dashboard.md) · [DeliveryAI 项目介绍](../docs/projects/deliveryai.md)
- [年度复盘](../docs/reviews/2026-work-review.md)
- [知识站总览](../site/index.html) · [任务索引](tasks/README.md)
