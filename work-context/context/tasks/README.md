# 任务索引

共 26 张任务卡，覆盖度量看板、Agent 平台、评测、E2E、安全稳定性和工作方法。状态和结论都带日期，动手前回读平台当前值；公开版不保留内部链接、真实资源 ID、人名和具体安全细节。

| 任务 | 分类 | 状态 | 一句话 |
|---|---|---|---|
| [安全治理复盘：凭据与权限边界](proxy-security.md) | agentnative | 方法复盘 | 凭据管理、服务间鉴权、资源归属和启动恢复的检查清单 |
| [工作项字段补齐](task-data-model.md) | agentnative | 阻塞 | 在需求明细宽表补齐字段，统一透传和计算口径 |
| [配置注入与启动恢复复盘](onboard-auth.md) | agentnative | 方法复盘 | 配置加载、环境变量、空值语义和启动可观测性 |
| [工作台需求不可见](workbench-requirement.md) | agentnative | 阻塞 | Outbox 消费者停滞、任务状态未同步导致列表不可见 |
| [端到端测试体系与核心链路门禁](deliveryai-e2e.md) | agentnative | 进行中 | API / UI 分层、两段式协议、固定 DAG、报告与发布判断 |
| [评测优化系统](deliveryai-evaluation.md) | agentnative | 进行中 | 问题池 → 优化任务 → 评测集 → 报告 → 回放 → 采纳 |
| [任务系统节点与工作流集成](task-workflow.md) | agentnative | 待验收 | 孤儿待办、节点回滚、流程名同步和负责人对齐 |
| [六仓架构地图与阅读入口](agent-platform-architecture.md) | agentnative | 文档可用 | 控制面 / 数据面分离、六仓职责和关键接口 |
| [Demo 空间与多平台集成](deliveryai-demo-integration.md) | agentnative | 部分通过 | 一次授权、个人仓库、自动 Pages 和多平台建仓 |
| [多仓待推进 MR](pending-mrs.md) | agentnative | 待合并 / 归档 | 多仓 MR 的状态、依赖和收口顺序 |
| [冻结后终止/删除与月度结算](charts-frozen-termination-and-settlement.md) | charts | 阻塞 | 冻结基线、生命周期分类和月结恢复 |
| [月度结算恢复与空图排查](charts-settlement-recovery.md) | charts | 阻塞 | 过程快照、月结结果和空图排查 |
| [研发过程数据日事实改造](charts-date-fact-refactor.md) | charts | 阻塞 | 过程页日快照、业务时间和分区边界 |
| [平台特性看板与预置控制面](platform-feature-board.md) | charts | 进行中 | 集群、节点 / GPU、版本、节点池和预置档位 |
| [平台看板上游数据异常排查](platform-upstream-incident.md) | charts | 进行中 | ETL 停摆、断更、空值和重复数据模式 |
| [需求交付结果指标集成](charts-requirement-delivery.md) | charts | 进行中 | 结果指标、汇报线 / 产品线筛选和维度补齐 |
| [存储埋点与存储特性看板](platform-storage-instrumentation.md) | charts | 部分通过 | 加密、FSXSet、动态卷和存储迁移 |
| [GPU Profiling 可视化报表](gpu-profiling-report.md) | charts | 计划中 | Profiling 调用、覆盖和性能分析 |
| [containerd 版本分布图表](containerd-version.md) | charts | 待验证 | 版本分布、节点 / 集群口径和数据源稳定性 |
| [组件风险版本与 e2e 指标](platform-addon-risk.md) | charts | 待验证 | 风险版本登记、安装表关联和 e2e 指标 |
| [集群规模与客户资源指标](platform-capacity-customer.md) | charts | 待验证 | mGPU、Top10 客户、手工表和实测表边界 |
| [核心联络人与数据库流失口径](customer-ops-contact.md) | charts | 以平台为准 | 客户新增 / 流失、核心联络人和口径对账 |
| [故障大类与自愈成功率](platform-fault-selfheal.md) | charts | 待验证 | 故障分类、自愈执行和成功率分母 |
| [看板建设规则与 Badcase 约束](charts-dashboard-rules.md) | charts | 有效 | 用户要求、业务专属、Badcase 和建议四层规则 |
| [MR 评论闭环与描述规范](work-methods.md) | 规范 | 可用 | 评论、检查、描述和提交收口 |
| [MR 评审自动化](mr-review-automation.md) | 规范 | 可用 | 自动评审配置、数字助理实体与经验、规则要点和缺口 |

## 按分类

- **agentnative**（10）：安全治理、字段补齐、配置注入、工作台可见性、E2E、评测优化、工作流集成、架构地图、Demo 空间、多仓 MR。
- **charts**（14）：月结与生命周期、日事实、平台特性、上游异常、结果指标、存储、Profiling、containerd、组件风险、集群规模、客户经营、故障自愈、看板规则。
- **规范**（2）：MR 评论闭环与描述规范、MR 评审自动化。
