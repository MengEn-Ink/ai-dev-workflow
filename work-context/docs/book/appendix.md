# 附录

> 名词、背景技术、学习地图、研究索引和页面维护说明。需要查具体定义时看链接的专题页。

## 附录 A 技术名词表（摘选）

| 名词 | 一句话解释 | 详见 |
|---|---|---|
| Agent | 模型决策 + 上下文 + 工具 + 状态机 + 约束 + 反馈闭环 | [技术名词表](../knowledge/tech-glossary.md) |
| Harness | 让模型持续做事的运行时：循环、上下文、工具、状态、沙箱、审批、观测 | [技术名词表](../knowledge/tech-glossary.md) |
| Turn | Agent 的一次执行轮次，可恢复、可观测 | [技术背景](../knowledge/tech-background.md) |
| Lease | 带过期时间的执行权，配合 heartbeat 与 fencing | [技术背景](../knowledge/tech-background.md) |
| Outbox | 先写状态和待发事件，再异步投递，保证一致性 | [技术背景](../knowledge/tech-background.md) |
| Artifact | 任务产物：Spec / File / Commit / Link / Bundle | [技术名词表](../knowledge/tech-glossary.md) |
| FaaS | 函数即服务，项目里用于事件与数据链路 | [技术背景](../knowledge/tech-background.md) |
| RAG | 检索增强生成：采集 → 解析 → 切分 → 索引 → 召回 → 重排 → 生成 → 引用 | [RAG 链路](../research/rag-knowledge-retrieval-dialogue.md) |
| MCP | Agent 与工具 / 数据源的标准连接协议 | [技术名词表](../knowledge/tech-glossary.md) |
| A2A | 独立 Agent 之间的任务委派协议 | [技术名词表](../knowledge/tech-glossary.md) |
| EDD | 评测驱动开发：先定义好、先写 eval、再改 Agent | [评测公开资料补编](../interview/agent-eval-public-update-2026-12.md) |
| pass@k / pass^k | 跑 k 次至少成功一次 / k 次全部成功 | [评测公开资料补编](../interview/agent-eval-public-update-2026-12.md) |

## 附录 B 技术背景

### B.1 FaaS 与沙箱

- **FaaS**：函数即服务。项目里用于事件处理和数据链路；不用自己管服务器，但要注意冷启动、超时和执行环境限制。
- **沙箱**：隔离的执行环境。限制 CPU、内存、磁盘、时间、网络、文件系统和命令；执行前做权限与危险命令检查。
- **microVM**：比容器更强的隔离，启动快、密度高，常用于代码执行和浏览器 Agent。

### B.2 Turn、Lease、Outbox

- **Turn**：Agent 的一次执行轮次。一个 Session 可以有多轮 Turn；每轮有输入、状态、输出和证据。
- **Lease**：带过期时间的执行权。Daemon 领取任务后持有 lease 并定期 heartbeat；旧 lease 通过 fencing token 失效。
- **Outbox**：先写业务状态和待发事件，再异步投递；失败重试、对账和补偿，不把外部调用放进数据库事务。

### B.3 评测相关概念

- **评分器（grader）**：给 Agent 的表现打分的逻辑；一个任务可以有多个评分器和多条断言。
- **轨迹（transcript / trace）**：一次 Trial 的完整记录：输出、工具调用、推理、中间结果。
- **终态（outcome）**：Trial 结束时环境的最终状态；「说完成了」不等于终态正确。
- **Trial**：对同一个任务的一次尝试；非确定性系统要跑多次看分布。

### B.4 安全概念

- **Prompt Injection**：不可信内容影响高权限决策；不能只靠 Prompt 解决。
- **硬护栏**：用确定性代码执行的边界：权限、金额、租户、路径、状态迁移、审批。
- **最小权限**：只暴露当前任务需要的能力；凭证按用户和租户隔离。

**延伸阅读**：[技术背景](../knowledge/tech-background.md) · [技术名词表](../knowledge/tech-glossary.md)

## 附录 C 学习地图与课程清单

### C.1 六阶段主线

| 阶段 | 要解决的问题 | 核心概念 | 对应章节 |
|---|---|---|---|
| L0 模型接口 | 怎么稳定地调用模型 | 消息、Token、Structured Output、Function Calling | 第 2 章 |
| L1 单 Agent 与工具 | 怎么让模型循环做事 | ReAct、工具 Schema、预算、终止条件 | 第 3–4 章 |
| L2 上下文与记忆 | 每一步让模型看到什么 | Context Engineering、压缩、记忆、RAG、Prompt Cache | 第 5–8 章 |
| L3 运行时与 Harness | 长任务怎么持续、恢复、可控 | Workspace、Checkpoint、幂等、Lease、审批、沙箱 | 第 9–12 章 |
| L4 编排与多 Agent | 复杂任务怎么分工 | 五种 Workflow 模式、Handoff、Dynamic Workflow、MCP / A2A / AG-UI | 第 13–16 章 |
| L5 评测与 E2E | 怎么证明变好了、能发布 | 评测五层、评分器、Judge 校准、E2E 门禁 | 第 17–22 章 |

### C.2 外部课程与资料

| 资料 | 形态 | 适合阶段 |
|---|---|---|
| Anthropic《Building effective agents》 | 工程博客 | L1、L4 |
| Anthropic《Effective context engineering for AI agents》 | 工程博客 | L2 |
| Anthropic《Writing effective tools for agents》 | 工程博客 | L1 |
| Anthropic《Effective harnesses for long-running agents》 | 工程博客 | L3 |
| Anthropic《Demystifying evals for AI agents》 | 工程博客 | L5 |
| Anthropic Courses（5 门课） | GitHub 课程 | L0、L1 |
| Hugging Face Agents Course | 免费在线课 | L1–L5 |
| Microsoft AI Agents for Beginners（18 课） | GitHub 课程 | L1–L5 |
| DeepLearning.AI《Agentic AI》 | 在线课 | L1、L4 |
| LangChain Academy《Introduction to LangGraph》 | 免费在线课 | L3、L4 |
| Berkeley LLM Agents MOOC | 公开课 | L4、前沿 |
| OpenAI《A practical guide to building agents》 | PDF | L1、L4 |
| 12-factor agents | 开源原则 | L3 |

### C.3 开源代码阅读顺序

1. `mini-swe-agent`：约 100 行的 Agent 类，只有 bash 一个工具，线性历史。
2. `openai-agents-python`：Agent / Runner、Handoff、Guardrail、Session、Tracing。
3. `langgraph`：状态图、checkpoint、Durable execution、Interrupts。
4. `claude-agent-sdk-python`：Harness 原语、子 Agent、hooks、上下文压缩。
5. `SWE-agent` / `OpenHands`：完整 Coding Agent 的平台化实现。

**延伸阅读**：[Agent 体系学习地图](../../../docs/research/agent-learning-roadmap.md)

## 附录 D 研究资料索引

| 文档 | 主题 |
|---|---|
| [Agent 开发知识地图](../../../docs/research/agent-development-knowledge-map.md) | 七层能力、生产架构、故障排查、安全边界与 30 个高频问题 |
| [Agent 体系学习地图](../../../docs/research/agent-learning-roadmap.md) | 六阶段路线、课程清单、开源资料、四周学习计划 |
| [Agent Plan 成本与模型评测](../../../docs/research/agent-plan-cost-and-model-eval.md) | 三因子公式、模型分层、评测口径、Token 计费与缓存 |
| [Agent 工作流实践补编](../../../docs/research/agent-workflow-practice-2026-12.md) | 账单实测、272K 悬崖线、上下文瘦身、长任务续跑、评审偏差 |
| [AI 开发工作流开源参考](../../../docs/research/ai-development-workflows.md) | Superpowers、Spec Kit、OpenSpec、Codex、OpenHands、mini-swe-agent |
| [AI 编程规范参考](../../../docs/research/ai-coding-standards.md) | 仓库级 Agent 指令、行为纪律、依赖与供应链 |
| [研究索引与分类体系](../../../docs/research/README.md) | A–G 七类文章索引与维护方式 |

## 附录 E 页面体系与维护

- 站点由 `work-context/scripts/build_site.py` 从 `work-context/docs/` 的 Markdown 生成；Markdown 是唯一源文档，不手改 HTML。
- 页面分导航组：全书、总览、Agent 评测、端到端测试、技术架构、智能客服、知识库、面试。
- 图示使用统一的 HTML / CSS 组件，不依赖外部图片或 CDN；正文里的 Mermaid `sequenceDiagram` 会渲染成 `seq` 组件。
- 维护流程：改源文档 → 改生成器里的页面登记 → 运行 `build_site.py` → 检查链接、移动端、深色模式和搜索索引 → 脱敏检查。

**延伸阅读**：[页面体系与知识地图](../knowledge/knowledge-system.md) · [知识站总览](../../site/index.html)

---

> **上一篇**：[第七篇 面试与复盘](part-07-interview.md) · [回到全书目录](README.md)
