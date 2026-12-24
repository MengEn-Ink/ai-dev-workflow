# Agent 体系学习地图：六阶段路线、课程与开源资料

整理日期：2026-12-24。回答「想系统学 Agent、准备面试，按什么顺序学、看什么、练什么」。本文把 [Agent 开发知识地图](agent-development-knowledge-map.md) 的七层能力、[Agent 工作流实践补编](agent-workflow-practice-2026-12.md) 的一线经验和外部课程放进同一条学习路线；不替代它们。按这份地图重排的整本书在 [《Agent 工程体系》](../../work-context/docs/book/README.md)（站点版：[book.html](../../work-context/site/book.html)）。

## 一、先看结论

1. **按能力依赖学，不按框架学。** 顺序是：模型接口 → 单 Agent 与工具 → 上下文与记忆 → 运行时与 Harness → 编排与多 Agent → 评测、E2E 与生产化。框架只是外壳，换一个框架不该把前面的知识清零。
2. **面试官想确认四件事。** 能不能把概率性模型放进确定性系统；能不能控制上下文和循环；能不能用评测证明变好；能不能讲清故障、边界和取舍。
3. **课程只选三类。** 一门成体系的入门课补概念和代码骨架（Hugging Face、Microsoft、DeepLearning.AI）；一份工程原则补判断（Anthropic《Building effective agents》、12-factor agents）；一个能读源码的最小实现补手感（mini-swe-agent、OpenAI Agents SDK、LangGraph）。
4. **内部文章补 2026 年的一线实践。** 课程讲概念，内部文章讲踩坑：长任务续跑、上下文压缩、多 Agent 轮询、评测配比反转、Harness 的运行时边界。两者对照看。
5. **每层都要有产出。** 30 秒讲清一个概念、画一张图、写一个最小实现、答三道追问。只看不练，面试时讲不出细节。

## 二、六阶段主线与前沿专题

| 阶段 | 要解决的问题 | 核心概念 | 完成标准 |
|---|---|---|---|
| L0 模型接口 | 怎么稳定地调用模型 | 消息角色、Token、采样、Structured Output、Function Calling、Prompt 模板 | 能解释 JSON Mode、Structured Output、Function Calling 的差别 |
| L1 单 Agent 与工具 | 怎么让模型循环做事 | ReAct、工具 Schema、错误分类、步数 / Token / 超时预算、终止条件 | 手写一个 100 行以内的 Agent Loop，能回放每一步 |
| L2 上下文与记忆 | 每一步让模型看到什么 | Context Engineering、压缩、工作集、记忆分层、RAG、Prompt Cache | 能设计一套压缩与恢复方案，并说出会丢什么 |
| L3 运行时与 Harness | 长任务怎么持续、恢复、可控 | Workspace、Checkpoint、幂等、Lease、HITL、审批、沙箱、权限 | 能给 Loop 加上恢复、幂等和审批，并做一次崩溃恢复演练 |
| L4 编排与多 Agent | 复杂任务怎么分工 | 五种 Workflow 模式、Plan-Execute、Dynamic Workflow、Handoff、Agent-as-tool、MCP / A2A / AG-UI | 能比较单 Agent 与多 Agent 的成功率、成本、延迟 |
| L5 评测、E2E 与生产化 | 怎么证明变好了、能发布 | 评测五层、评分器、Judge 校准、pass@k / pass^k、轨迹评测、基准、E2E 门禁 | 能搭一个 20 题的小评测集和一条 E2E 回归链路 |
| 前沿专题 | 看下一步往哪走 | Agent RL、Self-Harness、Dynamic Workflow、Computer Use、长期记忆 | 能说出一个方向的收益、代价和适用边界 |

### L0 模型接口与提示词

- **要抓住的概念**：messages 的 role 与优先级；Token 预算；温度与采样；JSON Mode 只保证「像 JSON」，Structured Output 才约束字段和类型；Function Calling 在结构化输出之上增加「调用哪个能力」的语义；Prompt 模板要版本化。
- **内部文章**：《从零开始的Agent之旅：初识Agent》（10-07）、《Agent 开发核心概念：从聊天机器人到自主智能体》（03-25）、《Agent智能体：从概念到实践的思考》（09-05）。
- **外部课程**：Anthropic Courses 的 API Fundamentals、Prompt Engineering；OpenAI《A practical guide to building agents》的模型与指令部分；Hugging Face Agents Course Unit 1。
- **动手练习**：写一个带 Structured Output 的调用，做 Schema 校验；校验失败时把错误信息回给模型重试一次；记录每次请求的 Token 与延迟。
- **自测**：JSON Mode、Structured Output、Function Calling 有什么区别？Prompt 模板为什么要版本化？

### L1 单 Agent 与工具调用

- **要抓住的概念**：ReAct 的「思考 → 行动 → 观察」循环；工具描述决定模型何时想到它；Schema 决定怎么表达；执行器决定是否真的允许做；循环必须有显式的步数、Token、耗时、超时、重复检测、取消和失败分类。
- **内部文章**：《所有 Agent 架构都是 ReAct》（07-17）、《Agent 设计模式》（10-01）、《Agent 架构浅析》（06-26）、《聊聊 Agent 架构 - Single Agent / MCP / Multi-Agent》（03-31）、《AI Agent 新手上路指南》（08-07）、《聊一聊Agent开发常见问题》（10-07）。
- **外部课程**：Anthropic《Building effective agents》（2024-12-19）；OpenAI《A practical guide to building agents》；Hugging Face Agents Course Unit 1–2；12-factor agents 的 Factor 1、4、8、9。
- **动手练习**：只给一个只读工具（查文件 / 查天气 / 查数据库），手写 Agent Loop：最大步数、总 Token、单工具超时、重复调用检测、最终答案校验；把每步写进 JSONL 轨迹。
- **自测**：ReAct 什么时候不适合？工具调用失败后，怎么决定重试、改参、降级还是转人工？

### L2 上下文、记忆与 RAG

- **要抓住的概念**：上下文是有限资源，Token 越多注意力越稀释（context rot）；上下文要按「稳定规则 → 任务 → 检索结果 → 最近对话 → 摘要 → 草稿」组织；压缩要区分必须原样保留的事实、可摘要的过程、可重新检索的外部知识；记忆分短期、长期、业务状态，不能混成一个字段；Prompt Cache 依赖稳定前缀。
- **内部文章**：《Agent 上下文管理：多轮工具调用中什么该留、什么该清》（12-09）、《各家 Coding Agent 的上下文压缩策略》（09-11）、《长任务中断续跑 35 轮实测：压缩失真、提前交卷与外置状态机》（12-22）、《个人 AI 记忆怎么分层：Memory、Wiki 与 Skill 的分工》（12-16）、《Skill 和 MCP 塞得越多，Agent 反而越像健忘实习生》（12-21）、《八成 token，上一轮已经付过》（12-05）、《Coding Agent 怎样用好 Prompt Cache》（10-14）。
- **外部课程**：Anthropic《Effective context engineering for AI agents》（2025-09-29）；Hugging Face Agents Course Unit 3（Agentic RAG）；Microsoft AI Agents for Beginners 的 Context Engineering 与 Managing Agentic Memory 两课。
- **动手练习**：拿一段 20 轮以上的工具调用对话做压缩：保留事实清单、过程摘要和可回查引用；压缩前后各跑一遍同一组任务，比较通过率和 Token。
- **自测**：压缩会丢什么？长期记忆写入前要判断什么？Prompt Cache 为什么会被改 tools 破坏？

### L3 运行时与 Harness

- **要抓住的概念**：Harness 是让模型能持续做事的运行时：循环控制、上下文管理、工具执行、状态存储、沙箱、审批、观测和评测钩子；长任务靠状态而不是摘要；checkpoint、稳定 run/thread ID、幂等工具、版本化状态、lease / fencing 是恢复语义的前提；有副作用的动作要审批和审计。
- **内部文章**：《从 Tool Agent 到 Harness Engineering：一个 Agent工程师的升级路径》（03-20）、《编码智能体Harness研究全景与研究路线》（11-16）、《Codex 运行机制与工程实践指南》（12-16）、《用最直白最不绕弯子的方式讲清楚 Pi 的 Harness》（12-21）、《自建 agent loop 方案》（08-13）、《从零开始的Agent之旅：初识Agent》（10-07）。
- **外部课程**：Anthropic《Effective harnesses for long-running agents》（2025-11-26）；Claude Agent SDK；OpenAI Agents SDK 的 Sessions / HITL / Sandbox agents；LangGraph 的 Durable execution 与 Interrupts；12-factor agents 的 Factor 5、6、8、12。
- **动手练习**：给 L1 的 Loop 加三样东西：每步落 checkpoint、工具幂等键、写操作前的人工审批；在任意一步杀进程，验证能从上一个 checkpoint 恢复且不重复副作用。
- **自测**：为什么摘要不能替代状态？lease 和 fencing 解决什么问题？Workspace Runtime 和沙箱的边界在哪？

### L4 编排与多 Agent

- **要抓住的概念**：五种 Workflow 模式（Prompt chaining、Routing、Parallelization、Orchestrator-workers、Evaluator-optimizer）；ReAct、Plan-Execute、Dynamic Workflow 的差别；Handoff 是转交控制权，Agent-as-tool 是主 Agent 保持控制；每增加一个 Agent 都会增加消息传递、状态同步、错误归因、Token、延迟和评测组合；MCP 连工具，A2A 连 Agent，AG-UI 连前端。
- **内部文章**：《多 Agent 架构，解决人的注意力瓶颈》（12-24）、《Persona 任务工作台：多 Agent 并发的设计思想》（12-17）、《多 Agent 编排优化：从高频轮询到事件流，总体 token 消耗实测降低 65%》（08-25）、《也许到了需要多个模型合作的时候》（12-21）、《Session 越开越多之后，我换了一种开发范式》（11-16）、《把一件事交给 Coding Agent，我还得说几遍「继续」？》（12-23）、《Agent 长程任务的三大局限与七大 Agent 框架解法》（07-14）、《Agent Self-Harness 调研：从 Workflow 到 Agent 再到 Dynamic Workflow》（07-27）、《AI 智能体协议全景解析：AG-UI、A2A 与 MCP》（04-01）。
- **外部课程**：Anthropic《Building effective agents》与《How we built our multi-agent research system》；OpenAI Agents SDK 的 Handoffs / Agents as tools；LangGraph 的 Subgraphs / Multi-agent；Microsoft AI Agents for Beginners 的 Planning、Multi-Agent、Metacognition 三课；Hugging Face Agents Course Unit 2。
- **动手练习**：做一个「主 Agent + 两个专家」的小任务（检索 + 写报告，或查代码 + 改代码），和单 Agent 版本对比成功率、Token、延迟；把主 Agent 的轮询等待改成事件流或阻塞调用。
- **自测**：多 Agent 为什么可能比单 Agent 更差？Handoff 和 Agent-as-tool 的区别？什么时候该用 Dynamic Workflow？

### L5 评测、E2E 与生产化

- **要抓住的概念**：评测五层（组件、轨迹、结果、系统、安全）；capability eval 与 regression eval；代码评分器、模型评分器、人工评分器的分工；LLM-as-a-judge 的偏差与校准；pass@k 与 pass^k；EDD（评测驱动开发）；轨迹评测；SWE-bench、Terminal-Bench、τ-bench / τ²-bench、GAIA、WebArena、OSWorld、AgentBench、Harbor；E2E 的固定环境、隔离、重放、证据链、门禁和归因。
- **内部文章**：《Agent评测方法论梳理》（01-12）、《Agent轨迹评测与分析》（03-23）、《Agent调优分享：Evals助力LeapAgent建立数据评估体系》（2025-12-30）、《评估的评估：新版分数高了 5 个百分点，人机一致率 90%，为什么还要暂缓上线？》（12-21）、《评分器实现：为什么复杂任务不只是让 LLM 打个分？》（11-30）、《评分细则设计：为什么拆了维度、写了标准，还是判不一致？》（10-26）、《从零开始，搭建业务 Agent 的评测系统》（11-29）、《开源评测集到底评的是什么：主流大模型评测集调研》（12-02）、《TTADK客户端 Harness模型评测》（11-24）、《AI Coding 时代的「最后一公里」——抖音验证体系最佳实践》（12-21）。
- **外部课程**：Anthropic《Demystifying evals for AI agents》（2026-01-09）；OpenAI Evals；Inspect AI；promptfoo；DeepEval；Ragas；LangSmith / Langfuse 的评测文档；Hugging Face Agents Course 的 Bonus Unit 2（Observability and Evaluation）与 Unit 4（Final Project）。
- **动手练习**：写 20 条任务（含正常、边界、失败回放），配三类评分器（确定性断言、LLM rubric、人工抽检），输出一份带逐项翻转和区间的报告；给一个已有 Agent 加一条 E2E 回归（固定环境 + 重放 + 终态断言）。
- **自测**：90% 人机一致率为什么不能支撑上线？为什么只看最终输出会漏掉安全违规？E2E 的「测试事实」和「发布判断」为什么要分开？

### 前沿专题：RL、Self-Harness、Dynamic Workflow 与 Computer Use

- **内部文章**：《Agent Self-Harness 调研：从 Workflow 到 Agent 再到 Dynamic Workflow》（07-27）、《Agent RL之RAGEN学习笔记》（07-14）、《端到端强化学习在LLM Agent中的应用》（09-01）、《Agent 的超级进化：从零打造只属于你的超级 Agent》（03-24）、《Hermes Agent 深度原理剖析》（08-05）、《Agent Memory 简述》（08-20）、《Agent 长程任务的三大局限与七大 Agent 框架解法》（07-14）。
- **外部参考**：Berkeley LLM Agents MOOC（Fall 2024、Spring 2025、Fall 2025 三季）；ReAct、Reflexion、Tree of Thoughts、SWE-agent 等论文；Anthropic《How we built our multi-agent research system》。
- **怎么看**：先问它解决三大约束里的哪一个（上下文爆炸、误差积累、目标漂移），再问代价（训练成本、评测难度、可控性）。没有单一框架能同时强解三个约束。

## 三、外部课程与系统资料

以下状态与星数按 2026-12-24 查询，引用前回读官方仓库。

| 资料 | 形态 | 结构 | 适合阶段 | 怎么用 |
|---|---|---|---|---|
| [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) | 工程博客，2024-12-19 | Workflow 与 Agent 的边界；五种 Workflow 模式；Agent 的适用条件；工具设计附录 | L1、L4 | 先读，建立「Workflow 优先、Agent 按需」的判断 |
| [Anthropic: Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) | 工程博客，2025-09-29 | Context Engineering、context rot、注意力预算、上下文各部分怎么写 | L2 | 配合内部《Agent 上下文管理》一起读 |
| [Anthropic: Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents) | 工程博客，2025-09-11 | 工具是确定性系统与非确定性 Agent 之间的契约；工具评估 | L1 | 写工具前对照检查 |
| [Anthropic: Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) | 工程博客，2025-11-26 | 长任务的两个失败模式；Initializer Agent；功能清单；增量推进 | L3 | 讲长任务恢复时引用 |
| [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | 工程博客，2026-01-09 | task / trial / grader / transcript / outcome 的定义；三类评分器；从零到一的八步 | L5 | 评测面试的主参考 |
| [Anthropic: How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system) | 工程博客 | Orchestrator-worker；LeadResearcher 与 Subagent；Memory 与引用 | L4 | 多 Agent 面试的例子 |
| [Anthropic Courses](https://github.com/anthropics/courses) | GitHub，5 门课，已归档（2026-08） | API Fundamentals、Prompt Engineering、Real World Prompting、Prompt Evaluations、Tool Use | L0、L1 | 按顺序做练习，别只看 |
| [Hugging Face Agents Course](https://github.com/huggingface/agents-course) | GitHub / 免费在线课 | Unit 1 入门；Unit 2 smolagents / LlamaIndex / LangGraph；Bonus 可观测与评测；Unit 3 Agentic RAG；Unit 4 用 GAIA 做结业项目 | L1–L5 | 有代码有 benchmark，适合从零走一遍 |
| [Microsoft AI Agents for Beginners](https://github.com/microsoft/ai-agents-for-beginners) | GitHub，18 课，MIT | 入门、框架、设计模式、工具、Agentic RAG、可信、规划、多 Agent、元认知、生产、MCP / A2A / NLWeb、上下文工程、记忆、Agent Framework、Computer Use、部署、本地、安全 | L1–L5 | 按主题挑课，不必 18 课全看 |
| [DeepLearning.AI: Agentic AI](https://learn.deeplearning.ai/courses/agentic-ai/information) | 在线课（Andrew Ng） | Reflection、Tool Use、Planning、Multi-Agent 四个设计模式，从第一性原理写 Python | L1、L4 | 补「设计模式」的直觉 |
| [LangChain Academy: Introduction to LangGraph](https://academy.langchain.com/courses/intro-to-langgraph) | 免费在线课 | LangGraph 的状态、边、checkpoint、HITL、memory | L3、L4 | 学「有状态编排」 |
| [Berkeley LLM Agents MOOC](https://rdi.berkeley.edu/education) | 公开课，三季 | Fall 2024 LLM Agents；Spring 2025 Advanced LLM Agents；Fall 2025 Agentic AI | L4、前沿 | 挑讲座看，覆盖研究和产业 |
| [OpenAI: A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) | PDF，34 页 | 什么时候该做 Agent；模型 / 工具 / 指令三要素；单 Agent 与多 Agent；guardrails | L1、L4 | 适合面试前快速过一遍 |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | 开源框架 + 文档 | Agents、Handoffs、Agents as tools、Guardrails、HITL、Sessions、Tracing、Sandbox agents | L1、L3、L4 | 读 README 和 examples |
| [12-factor agents](https://github.com/humanlayer/12-factor-agents) | 开源原则清单 | 拥有 Prompt、拥有上下文窗口、统一状态、暂停恢复、联系人类、错误压缩、无状态 reducer 等 12 条 | L3 | 用它的 12 条检查自己的设计 |
| [Prompt Engineering Guide](https://github.com/dair-ai/Prompt-Engineering-Guide) | 开源指南 | 提示词、上下文工程、RAG、Agent 的论文与技巧合集 | L0、L2 | 当字典查 |

## 四、开源代码：按什么顺序读

| 仓库 | 规模（2026-12-24） | 先看什么 | 对应阶段 |
|---|---|---|---|
| [SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) | 约 1.1 万星 | 约 100 行的 Agent 类；只有 bash 一个工具；线性历史；`subprocess.run` 独立执行 | L1 |
| [openai/openai-agents-python](https://github.com/openai/openai-agents-python) | 约 3.2 万星 | Agent / Runner、Handoff、Guardrail、Session、Tracing | L1、L3、L4 |
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | 约 4.7 万星 | 状态图、checkpoint、Durable execution、Interrupts（HITL） | L3、L4 |
| [anthropics/claude-agent-sdk-python](https://github.com/anthropics/claude-agent-sdk-python) | 约 0.9 万星 | Harness 原语、子 Agent、hooks、上下文压缩 | L3 |
| [anthropics/anthropic-cookbook](https://github.com/anthropics/anthropic-cookbook) | 官方示例集 | Tool use、customer service agent、sub-agents、automated evaluations、prompt caching | L1、L5 |
| [SWE-agent/SWE-agent](https://github.com/SWE-agent/SWE-agent) | 约 2.1 万星 | Agent-Computer Interface、工具界面、轨迹浏览 | L4、L5 |
| [OpenHands/OpenHands](https://github.com/OpenHands/OpenHands) | 约 9.6 万星 | 完整 Coding Agent 的平台化实现 | L4、L5 |
| [browser-use/browser-use](https://github.com/browser-use/browser-use) | 约 12.4 万星 | 浏览器 Agent 的工具与状态设计 | L4 |
| [browserbase/stagehand](https://github.com/browserbase/stagehand) | 约 2.6 万星 | 浏览器自动化 SDK | L4 |
| [google/adk-python](https://github.com/google/adk-python) | 约 2.3 万星 | 代码优先的 Agent 工具包 | L4 |
| [microsoft/agent-framework](https://github.com/microsoft/agent-framework) | 新仓库（AutoGen 已归档） | 多 Agent 编排、Python / .NET | L4 |
| [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI) | 约 6.2 万星 | 角色化多 Agent 编排 | L4 |
| [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) | 约 2.5 万星 | MCP Server / Client 的最小实现 | L4 |
| [a2aproject/A2A](https://github.com/a2aproject/A2A) | 约 2.7 万星 | Agent Card、任务委派、流式与异步通知 | L4 |
| [ag-ui-protocol/ag-ui](https://github.com/ag-ui-protocol/ag-ui) | 约 2.4 万星 | Agent 与前端的双向事件流 | L4 |
| [NirDiamant/GenAI_Agents](https://github.com/NirDiamant/GenAI_Agents) | 约 2.5 万星 | 50 多个从入门到多 Agent 的教程 | L1–L4 |

读源码的顺序：先读 `mini-swe-agent` 建立最小循环的直觉，再读 OpenAI Agents SDK 看现代框架的抽象，然后读 LangGraph 看状态与恢复，最后读 Claude Agent SDK / OpenHands 看 Harness 的完整形态。

## 五、评测与端到端测试资料速查

### 1、公开基准

| 基准 | 评什么 | 怎么判分 | 要注意 |
|---|---|---|---|
| SWE-bench Verified | 真实 GitHub issue 的修复 | fail-to-pass / pass-to-pass 测试 | 环境稳定性与题目清晰度决定公平性 |
| Terminal-Bench | 终端里的端到端技术任务 | 容器内测试 | 任务描述不清会让 Agent 无辜失败 |
| τ-bench / τ²-bench | 多轮对话 + 工具使用 | UserAgent 模拟用户；终态检查与领域规则 | 模拟用户本身有噪声 |
| GAIA | 真实世界问答与多步任务 | 答案比对 | 适合看 Deep Research 类能力 |
| WebArena / OSWorld | 浏览器 / 桌面操作 | 环境终态与任务检查 | 环境重、成本高 |
| AgentBench | 多环境 Agent 综合评测 | 各环境任务指标 | 覆盖广，单环境深度有限 |
| Harbor | 容器化评测执行框架 | 统一任务 / 评分器格式，批量 Trial | 解决执行与格式，不替代业务指标 |

### 2、评测与可观测工具

| 工具 | 侧重 | 适合拿来做什么 |
|---|---|---|
| [OpenAI Evals](https://github.com/openai/evals) | 评测框架 + 基准注册表 | 自建评测套件的骨架 |
| [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) | 评测框架 | 数据集、执行、评分、日志聚合 |
| [promptfoo](https://github.com/promptfoo/promptfoo) | Prompt / Agent / RAG 测试与红队 | 放进 CI 的回归与对抗测试 |
| [DeepEval](https://github.com/confident-ai/deepeval) | LLM 评测框架 | 单测风格的断言与指标 |
| [Ragas](https://github.com/vibrantlabsai/ragas) | RAG 指标 | 忠实度、相关性、上下文质量 |
| [LangSmith](https://www.langchain.com/langsmith) / [Langfuse](https://github.com/langfuse/langfuse) | Trace + 评测平台 | 轨迹记录、数据集、离线 / 在线评测 |
| [Arize Phoenix](https://github.com/Arize-ai/phoenix) | 可观测与评测 | Trace、评测、实验对比 |

### 3、端到端测试的做法

- **测试金字塔**：组件测试（Schema、检索、工具）→ 轨迹测试（步数、工具选择、重复调用）→ 沙箱 E2E（固定环境、终态断言）→ 线上探针（影子 / 告警 / 阻断分阶段晋级）。
- **固定四件事**：环境快照、数据与物料、版本（模型 / Prompt / 工具 / 代码）、评分口径。任何一项漂移，结论都不可比。
- **两条断言**：终态断言（数据库里有没有那条记录、文件有没有生成）比「Agent 说完成了」可靠；轨迹断言只查必要条件，别锁死工具顺序。
- **证据链**：报告、日志、Trace、截图、校验和；测试事实（通过 / 失败 / 阻塞）和发布判断（是否阻断发布）分开。
- **Flaky 治理**：同题多 Trial 看分布；环境问题与产品问题分开归因；先 shadow 再 warn 再 block。

## 六、社区面试题库怎么用

以下仓库为社区维护，题目和答案质量参差，适合用来练表达和查漏，不适合背答案。

| 仓库 | 规模（2026-12-24） | 说明 |
|---|---|---|
| [wdndev/llm_interview_note](https://github.com/wdndev/llm_interview_note) | 约 1.5 万星 | 大模型算法 / 应用面试笔记，覆盖 LLM 基础 |
| [km1994/LLMs_interview_notes](https://github.com/km1994/LLMs_interview_notes) | 约 2700 星 | 大模型面试题整理 |
| [aceliuchanghong/FAQ_Of_LLM_Interview](https://github.com/aceliuchanghong/FAQ_Of_LLM_Interview) | 约 2100 星 | 大模型应用基础问答 |
| [jackaduma/awesome_LLMs_interview_notes](https://github.com/jackaduma/awesome_LLMs_interview_notes) | 约 1300 星 | LLM 面试笔记与参考答案 |
| [oujingzhou/agent-interview-questions](https://github.com/oujingzhou/agent-interview-questions) | 约 140 星 | AI Agent 开发面试题 |
| [landedjobs/ai-agent-interview-questions](https://github.com/landedjobs/ai-agent-interview-questions) | 新仓库 | 2026 版 114 题，含系统设计与 Python 代码 |
| [anticipate218/llm-agent-interview-bank](https://github.com/anticipate218/llm-agent-interview-bank) | 新仓库 | 大模型与 Agent 题库，含在线刷题 |
| [Meko1/llm-interview-guide](https://github.com/Meko1/llm-interview-guide) | 约 50 星 | 按岗位与主题组织的能力地图 |

用法：先用自己的话答一遍，再看参考答案；把答不顺的题记进 [Agent 体系面试题库](../../work-context/docs/book/part-07-interview.md) 对应的章节，用「结论 → 为什么 → 例子 → 边界」重答。

## 七、四周学习计划

| 周 | 主题 | 必读 | 动手 | 周末验收 |
|---|---|---|---|---|
| 第 1 周 | L0 + L1 | Anthropic《Building effective agents》；《所有 Agent 架构都是 ReAct》；《从零开始的Agent之旅：初识Agent》 | 手写 Agent Loop + 一个只读工具 + JSONL 轨迹 | 白板画出 Loop，讲清 5 个控制项 |
| 第 2 周 | L2 + L3 | Anthropic 上下文工程、长任务 Harness；《Agent 上下文管理》《长任务中断续跑 35 轮实测》 | 给 Loop 加压缩、checkpoint、幂等、审批；做一次崩溃恢复 | 讲清压缩丢什么、恢复靠什么 |
| 第 3 周 | L4 + L5 | Anthropic 评测文章；《Agent评测方法论梳理》《评估的评估》；Microsoft / HF 课程的相关单元 | 20 题评测集 + 三类评分器 + 一条 E2E 回归 | 解释 90% 一致率为什么不够、E2E 门禁怎么归因 |
| 第 4 周 | 项目复盘 + 模拟面试 | [面试速查](../../work-context/docs/interview/interview-cheatsheet.md)、[Agent 体系面试题库](../../work-context/docs/book/part-07-interview.md)、[评测问答](../../work-context/docs/interview/evaluation-qa.md)、[E2E 问答](../../work-context/docs/interview/e2e-qa.md) | 两次模拟面试：一次项目深挖，一次系统设计 | 30 秒 / 2 分钟介绍能脱口而出 |

## 八、口径与来源

- 外部课程、仓库状态和星数按 2026-12-24 查询，会随时间变化；引用前回读官方仓库或课程页。
- 内部文章来自技术社区，链接不公开；带链接的核对稿留在仓库外 archive。本文只保留标题、日期和结论。
- 学习阶段按能力依赖划分，不是行业统一标准；每个人可以按岗位跳过已掌握的部分。
- 相关：[Agent 开发知识地图](agent-development-knowledge-map.md) · [Agent 工作流实践补编](agent-workflow-practice-2026-12.md) · [Agent 实现模式（第三篇 运行时与 Harness）](../../work-context/docs/book/part-03-runtime.md) · [Agent 体系面试题库](../../work-context/docs/book/part-07-interview.md) · [研究索引](README.md)
