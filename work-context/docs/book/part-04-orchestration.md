# 第四篇 编排与多 Agent

> 对应学习地图 L4。固定路径用 Workflow，动态决策才用 Agent；多 Agent 是组织问题，不是银弹。

## 第 13 章 Workflow 的五个模式

**本章导读**：Anthropic 在《Building effective agents》里把常见的编排模式总结成五种。先能用 Workflow 解决，就不要上 Agent。

| 模式 | 做什么 | 适合什么 | 代价 |
|---|---|---|---|
| Prompt chaining | 把任务拆成固定顺序的步骤，中间加校验门 | 步骤清晰、可分解的任务 | 串行延迟 |
| Routing | 先分类，再分发到专门的提示、工具或模型 | 类别分明、可准确分类 | 分类错了全错 |
| Parallelization | 拆独立子任务并行（sectioning）或同一任务多跑几次投票（voting） | 子任务可并行，或需要多视角 | 成本翻倍 |
| Orchestrator-workers | 中心模型动态拆任务，分给 worker，再汇总 | 子任务数量不确定 | 编排复杂、延迟高 |
| Evaluator-optimizer | 一个模型生成，另一个按标准评价并反馈 | 有清晰评价标准、迭代能提升 | 需要稳定评价标准 |

选择顺序：能一次生成就一次生成；能固定路径就 Workflow；子任务不确定才用 Orchestrator-workers；评价标准清楚才用 Evaluator-optimizer。

**本章小结**

- 五种模式是积木，不是框架；可以组合使用。
- Workflow 换的是稳定性和可预测性，Agent 换的是处理开放任务的能力。
- 能用简单方案解决，就不要上复杂编排。

**面试自测**

1. 常见的 Workflow 模式有哪几种？各自适合什么场景？
2. 什么时候该用 Orchestrator-workers，而不是固定并行？
3. 为什么说「先 Workflow，后 Agent」？

**延伸阅读**：[Agent 开发知识地图](../../../docs/research/agent-development-knowledge-map.md) · [Agent 体系学习地图](../../../docs/research/agent-learning-roadmap.md)

## 第 14 章 多 Agent 与 Dynamic Workflow

**本章导读**：多 Agent 解决的是「上下文隔离、工具专注、权限分离、并行」的问题；它也带来新的协调成本。

### 14.1 什么时候值得多 Agent

- 角色上下文差异大：需求分析、实现、评审各自需要不同的上下文和工具。
- 任务可以并行：多条只读调研、多个模块的小步改码。
- 权限需要隔离：不同 Agent 拿不同的凭证和工具。
- 不同团队独立部署、独立演进。

反例：改几行 bug 用多 Agent，花的时间可能是单 Agent 的几十倍，结果一样。

### 14.2 Handoff 与 Agent-as-tool

| 方式 | 谁保持控制 | 适合 |
|---|---|---|
| Handoff | 控制权转交给另一个 Agent | 客服转接、专家接管 |
| Agent-as-tool | 主 Agent 保持控制，子 Agent 只交回结果 | 主流程编排、子任务委派 |

### 14.3 多 Agent 的坑

- 上下文撕裂、职责边界模糊、状态不同步、错误归因难。
- 主模型高频轮询子 Agent：每轮都要重放整段上下文。一次实测改成事件流后，总 Token 从 360,024 降到 125,914，降 65%。
- 多 Agent 的成功率是乘出来的：每个环节的失败都会放大。

### 14.4 Dynamic Workflow

Dynamic Workflow 是 Workflow 和 Agent 之间的第三条路：把 Agent 的自由决策压缩到「生成执行结构」阶段，之后按生成的结构执行。它保留了灵活性，又恢复了代码级别的可控性，适合高价值、复杂、可复用的任务；代价是生成的结构需要验证，失败时要能回退。

**本章小结**

- 先单 Agent；多 Agent 只在该分工的时候用。
- Handoff 是转交控制权，Agent-as-tool 是主 Agent 保持控制。
- 多 Agent 不要高频轮询，改成事件流或阻塞调用。

**面试自测**

1. 多 Agent 为什么可能比单 Agent 更差？
2. Handoff 和 Agent-as-tool 有什么区别？
3. 什么是 Dynamic Workflow？它解决什么问题？

**延伸阅读**：[Agent 工作流实践补编](../../../docs/research/agent-workflow-practice-2026-12.md) · [Agent 开发知识地图](../../../docs/research/agent-development-knowledge-map.md)

## 第 15 章 协议：MCP、A2A、AG-UI

**本章导读**：三个协议各管一段：MCP 连工具，A2A 连 Agent，AG-UI 连前端。它们互补，不是替代关系。

| 协议 | 发起方 | 解决的问题 | 关键概念 |
|---|---|---|---|
| MCP | Anthropic | Agent 与外部工具、数据源的标准化连接 | Host、Client、Server；tools / resources / prompts |
| A2A | Google，已捐给 Linux 基金会 | 独立 Agent 之间的任务委派与协作 | Agent Card 能力发现；长任务、流式、异步通知 |
| AG-UI | CopilotKit | Agent 与前端应用的实时双向通信 | 事件流 |

MCP 的三个角色：Host 承载用户体验与策略，Client 维护协议连接，Server 暴露具体能力。MCP 不解决工具质量、租户隔离、权限、Prompt Injection 或审计。

连接第三方 Server 前要校验来源；敏感工具在 Host 侧做 allowlist、租户鉴权和审批；返回内容视为不可信数据。

**本章小结**

- MCP 连工具，A2A 连 Agent，AG-UI 连前端。
- 协议解决连接与发现问题，不自动解决安全与质量。
- 任何外部返回内容都按不可信数据处理。

**面试自测**

1. MCP 的 Host、Client、Server 分别做什么？
2. MCP 与 A2A、AG-UI 的边界是什么？
3. MCP 是安全边界吗？为什么？

**延伸阅读**：[Agent 开发知识地图](../../../docs/research/agent-development-knowledge-map.md) · [技术名词表](../knowledge/tech-glossary.md)

## 第 16 章 研发工作流与平台集成

**本章导读**：把 Agent 放进真实研发流程，问题从「怎么调模型」变成「怎么让流程可恢复、可审核、可交付」。

### 16.1 从需求到发布的主线

```text
需求 → 方案 → 实现 → 验证 → 审核 → MR → 环境验收 → 合并发布 → 恢复与改进
```

每个阶段都有入口、产物、门禁和人工介入点。Agent 可以做方案草稿、编码、测试、评审和验收辅助，但关键决策和终态判定要留给人或确定性门禁。

### 16.2 阶段门禁

- **入口校验**：未知外部数据在边界校验一次，内部传递已确定类型的值。
- **可验证完成**：每一步要有完成标准，不能靠「看起来好了」。
- **证据链**：命令输出、测试报告、截图、diff、trace 都要能回查。
- **失败恢复**：状态可暂停、可恢复、可回滚。

### 16.3 Skill、CLI 与平台适配

- **Skill**：把一类任务的做法、步骤、约束和脚本封装成可复用说明，按需加载。
- **CLI 优先**：能用命令行完成的事，先用 CLI；原始 API 次之，浏览器兜底。
- **平台适配**：不同代码托管、需求、流水线平台的入口和权限不同，适配层负责转换，核心流程不绑死平台。

### 16.4 多 Agent 分工

Leader 负责澄清、拆分、验收；角色 Agent 各管一段（方案、实现、评审、验证）；权限和工具按角色隔离；所有交接都有产物和状态，不靠聊天记录。

**本章小结**

- 研发工作流的本质是状态、门禁和证据，不是提示词。
- Skill 教怎么做，CLI 给能力，平台适配隔离差异。
- 关键决策和终态判定留给人和确定性门禁。

**面试自测**

1. 一个 AI 开发工作流应该有哪些阶段和门禁？
2. Skill、MCP、CLI 在研发工作流里各自扮演什么角色？
3. 多 Agent 分工时，怎样避免职责重叠和状态不一致？

**延伸阅读**：[AI 开发工作流开源参考](../../../docs/research/ai-development-workflows.md) · [CLI 优先与平台工具](../../../docs/cli-first.md) · [DeliveryAI 技术架构](../architecture/deliveryai-architecture.md)

---

> **上一篇**：[第三篇 运行时与 Harness](part-03-runtime.md) · **下一篇**：[第五篇 评测与端到端测试](part-05-quality.md) · [目录](README.md)
