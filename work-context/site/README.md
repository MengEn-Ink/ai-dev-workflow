# DeliveryAI 工作上下文站点

这是一个离线可打开的静态知识站，使用 AI Hero 墨色 + 琥珀金主题，内容由 `work-context/scripts/build_site.py` 从 `work-context/docs/` 的 Markdown 文档生成。

## 打开方式

从[面试复习首页](index.html)进入 Java 高频面试、Agent 面试考点或简历项目深挖。先口答，再展开要点，标记「不会 / 模糊 / 熟练」。每条路线可只看待重练题；首页「继续复习」回到上次标记的题。进度保存在当前浏览器的站点存储中，不跨设备同步。

可以直接打开本地 HTML 离线阅读；跨页复习记录用 GitHub Pages 或本地 HTTP 地址验证，浏览器对 `file://` 的存储行为可能不同。

## 页面（按功能拆分）

| 分类 | 页面 | 内容 |
|---|---|---|
| 全书 | `book.html` | 全书目录：封面、前言、七篇三十章、阅读路线、插图说明 |
| 全书 | `book-01-foundations.html` | 第一篇 基础：模型接口与单 Agent（L0–L1） |
| 全书 | `book-02-context.html` | 第二篇 上下文、记忆与检索（L2） |
| 全书 | `book-03-runtime.html` | 第三篇 运行时与 Harness（L3） |
| 全书 | `book-04-orchestration.html` | 第四篇 编排与多 Agent（L4） |
| 全书 | `book-05-quality.html` | 第五篇 评测与端到端测试（L5） |
| 全书 | `book-06-deliveryai.html` | 第六篇 项目实战：DeliveryAI |
| 全书 | `book-07-interview.html` | 第七篇 面试与复盘 |
| 全书 | `book-appendix.html` | 附录：名词、背景、学习地图、研究索引、页面维护 |
| 总览 | `index.html` | 复习首页与继续复习 |
| 总览 | [Java 高频面试](review-java.html) · [Agent 面试考点](review-agent.html) · [简历项目深挖](review-resume.html) | 自测、解题要点、考点与项目互链 |
| 总览 | [资料库](review-library.html) | 全书、专题、题库、名词和阅读路径 |
| 总览 | `knowledge-map.html` | 页面体系、8 个导航组、图示读法、阅读路径、生成流水线与维护清单 |
| Agent 评测 | `evaluation.html` | 三套评测系统、优化链路、状态与接口 |
| Agent 评测 | `evaluation-optimization.html` | 优化任务、四阶段工作流、报告、采纳 |
| Agent 评测 | `evaluation-qa.html` | 44 个实现问答 |
| Agent 评测 | `evaluation-practices.html` | 其他项目经验与公开实践 |
| Agent 评测 | `evaluation-practices-2026.html` | 评测公开资料补编：EDD、Judge 元评估、轨迹基准、RAG 路由评测与安全门禁 |
| 端到端测试 | `e2e.html` | E2E 全景、API 链路、环境、核心业务 |
| 端到端测试 | `e2e-ui.html` | UI 两段式 Agent 协议、结果契约、退出码 |
| 端到端测试 | `e2e-gate.html` | 固定 DAG、归因、固定报告、探针与 SLO |
| 端到端测试 | `e2e-qa.html` | 61 个实现问答 |
| 端到端测试 | `e2e-project.html` | 项目资料、难点与当前缺口 |
| 技术架构 | `architecture.html` | 六仓、领域模型、进程分工 |
| 技术架构 | `architecture-execution.html` | Workflow、Session、Turn、Daemon、Sandbox、模型网关 |
| 技术架构 | `architecture-platform.html` | 多租户、Artifact、可靠性、前端、评测 / E2E 接入 |
| 技术架构 | `architecture-qa.html` | 架构取舍、风险与 12 个问答 |
| 技术架构 | `architecture-project.html` | DeliveryAI 项目介绍 |
| 智能客服 | `customer-service.html` | 演进、RAG、生产级 Harness |
| 智能客服 | `customer-service-practice.html` | 电商 / 本地生活差异、评测、记忆、沙箱 |
| 智能客服 | `customer-service-rag.html` | RAG 知识检索与对话链路拆解：主流程、三索引、Rerank、角标溯源、缓存与降级 |
| 智能客服 | `customer-service-landscape.html` | 2026 智能客服产品格局与工程落地现状：四类玩家、能力边界、评测指标 |
| 智能客服 | `customer-service-platform-shift.html` | 从 Coze 企业版下线看 AI 工作流平台退潮与 Workflow + Agent 分层 |
| 知识库 | `tech-background.html` | FaaS、沙箱、Turn、Lease、Outbox、RAG 等背景技术 |
| 知识库 | `glossary.html` | 50+ 技术名词：定义、项目用法、常见误区 |
| 面试 | `interview.html` | 30 秒 / 2 分钟介绍、答题模板、105 个问答索引 |
| 面试 | `agent-dev-evaluation-a-side.html` | A 面四维能力拆解、项目事实核对、原提纲修订建议、面试速记与 105 道问答题原文 |
| 面试 | [Java 后端开发面试讲义](java-backend-interview.html) | 讲义目录和 34 个章节页，含 Hot 100 与牛客字节面经对照 |
| 面试 | [Java 面试全解析](java-interview-column.html) | 专栏目录和 37 个章节页：Java 基础、集合、并发、Spring、MySQL、Redis、设计模式、算法与 JVM；含 19 张原创漫画与 9 组讲解图 |

## 重新生成

在仓库根目录执行：

```bash
python3 work-context/scripts/build_site.py
```

生成器只使用 Python 标准库，从 Markdown 按 H2 分节组成独立功能页。流程图和算法图解使用 `assets/flowcharts/` 中的 Excalidraw 源文件和 PNG 预览。页面上可点图看大图或打开源文件。更新时先改 `.excalidraw`，再导出同名 PNG 并重新生成页面。站点可离线打开，主题令牌来自 `skills/dev-aihero-theme/references/tokens.css`。

三条复习路线维护在 [`../docs/interview/review/`](../docs/interview/review/)。每道题用 `## 稳定的英文 ID | 题面` 开头；改写题面时保留 ID，已有链接和复习记录用它定位。补课链接指向现有专题，项目口径以脱敏简历和简历复盘为准。

## 发布

GitHub Pages 的部署步骤与访问地址见 [PUBLISH.md](PUBLISH.md)。

## 约定

- 全部资料已脱敏，不写内部链接、系统 ID、工单号、人名和内部代号。
- 数字和状态带日期；动态数量以仓库最新命令或报告为准。
- 站点不依赖外部 CDN、字体或脚本，断网也能打开。
- 页面关系与维护流程见 [知识地图](knowledge-map.html)，页面总数以构建输出为准。
