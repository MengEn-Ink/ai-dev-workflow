# work-context

个人工作上下文库的公开部分：把项目背景、指标口径、Agent 评测、端到端测试、技术架构、智能客服研究和面试准备，整理成可检索、可复用的文档与离线知识站。随 `ai-dev-workflow` 仓库维护，放在 `work-context/` 子目录。

## 定位

`work-context/` 回答「我做过什么、怎么理解这些系统、如何讲清楚」，服务于复盘、面试讲解和公开知识沉淀。

| 位置 | 定位 | 内容 |
|---|---|---|
| `ai-dev-workflow/` 根目录 | AI 开发工作流程 | 从需求到发布的流程与阶段门禁、Skill、CLI、平台适配、开源参考 |
| `work-context/`（本目录） | 工作内容与上下文库 | 项目介绍、评测与 E2E 实现细节、技术架构、智能客服研究、名词表与面试准备 |

工作流程管「怎么做事」；`work-context/` 沉淀「做过什么、事实与口径是什么」。两者同仓维护、各管一层。

## 当前工作重点

| 方向 | 入口 | 一句话 |
|---|---|---|
| Agent 工程体系（全书） | [全书目录](docs/book/README.md) · [全书总览](site/book.html) | 按 Agent 体系学习地图重排的七篇三十章：模型接口、上下文、运行时、编排、评测与 E2E、项目实战、面试复盘；含封面、篇首漫画和 17 张新图示 |
| 看板建设与度量 | [数据看板项目介绍](docs/projects/dashboard.md) | 平台特性、客户经营、研发效能三条看板线，以及指标口径、数仓建模与数据质量 |
| Agent 端到端测试 | [项目资料](docs/projects/e2e.md) · [全流程逻辑](docs/interview/e2e-flow.md) · [实现细节问答](docs/interview/e2e-qa.md) | API / UI E2E、两段式 Agent 执行、固定质量门禁、测试事实与发布判断分离 |
| 评测功能 | [全流程逻辑](docs/interview/evaluation-flow.md) · [实现细节问答](docs/interview/evaluation-qa.md) · [其他项目评测经验](docs/interview/agent-evaluation-practices.md) · [评测公开资料补编](docs/interview/agent-eval-public-update-2026-12.md) | 问题池 → 优化任务 → 评测集 → 评测报告 → 回放 → 工作流优化采纳；EDD、Judge 元评估、轨迹与 RAG 路由评测 |
| DeliveryAI 技术架构 | [技术架构与实现细节](docs/architecture/deliveryai-architecture.md) · [公有云与私有化部署架构](docs/architecture/deliveryai-public-cloud-architecture.md) · [项目介绍](docs/projects/deliveryai.md) | 六仓地图、控制面 / 执行面、Workflow、AgentSession / Turn、Daemon、模型网关、多租户、Artifact、评测与 E2E 接入；公有云 / 私有化部署、Manager、SSO、Sandbox 与系统集成、客户账号资源与鉴权 |
| 智能客服资料 | [智能客服实践](docs/research/ai-customer-service-practice.md) · [RAG 链路拆解](docs/research/rag-knowledge-retrieval-dialogue.md) · [AI 工作流平台退潮](docs/research/ai-workflow-platform-shift.md) · [2026 智能客服格局](docs/research/customer-service-landscape-2026.md) | 四阶段演进、RAG → 生产级 Harness、电商与本地生活差异、记忆 / 评测 / 沙箱；RAG 对话入口、三索引、Rerank、角标溯源、缓存与降级 |
| 技术背景与名词 | [背景技术讲解](docs/knowledge/tech-background.md) · [技术名词表](docs/knowledge/tech-glossary.md) | FaaS、沙箱、Turn、Harness、RAG、Lease、Outbox、Artifact 等概念与项目用法 |
| Java 后端开发面试 | [讲义目录](docs/interview/java-backend/README.md) · [在线阅读](https://mengen-ink.github.io/ai-dev-workflow/java-backend-interview.html) | 34 章，含 LeetCode Hot 100、牛客字节面经、Java、数据库、系统设计和大数据 |
| Java 面试全解析 | [专栏目录](docs/interview/java-interview-column/README.md) · [在线阅读](https://mengen-ink.github.io/ai-dev-workflow/java-interview-column.html) | 37 篇，收敛为 Java 技术面试内容，配 19 张原创漫画与 9 组讲解图 |
| 页面体系 | [页面体系与知识地图](docs/knowledge/knowledge-system.md) · [知识站总览](site/index.html) | 功能页分组、图示约定、阅读路径、生成流水线与维护清单 |

## 目录

| 目录 | 内容 |
|---|---|
| [docs/](docs/README.md) | 对外文档：全书、项目介绍、评测与 E2E、技术架构、智能客服研究、技术背景、名词表 |
| [docs/reviews/](docs/reviews/README.md) | 年度复盘：工作主线、工作项主题、文档索引与 MR 主题复盘（公开脱敏版） |
| [context/](context/README.md) | 工作上下文：任务卡、指标口径正本、数据集手册索引、来源清单与过期冲突登记（公开脱敏版） |
| [site/](site/README.md) | 离线静态知识网站：评测、E2E、技术架构、智能客服、面试速查 |
| [scripts/](scripts/README.md) | 公开脚本：`build_site.py`、`build_task_index.py` |
| `.staging/` | 本地抓取缓存（gitignore） |

简历、年度复盘、任务卡与指标口径正本都以公开脱敏版维护；仅 TRAE durable memory 与依赖内部平台 CLI 的抓取脚本保留在本机。

## 文档导航

| 想做什么 | 读哪里 |
|---|---|
| 打开本地知识网站 | [site/index.html](site/index.html)：按主题阅读评测、E2E、技术架构、智能客服和面试速查 |
| 看项目介绍 | [docs/projects/README.md](docs/projects/README.md)：看板、DeliveryAI、E2E |
| 看简历与面试口径 | [docs/projects/resume.md](docs/projects/resume.md) · [resume-analysis.md](docs/projects/resume-analysis.md) |
| 看年度复盘 | [docs/reviews/README.md](docs/reviews/README.md)：工作主线、工作项主题、文档索引、MR 主题复盘 |
| 看工作上下文 | [context/README.md](context/README.md)：任务卡、指标口径正本、数据集手册索引、来源清单、过期冲突登记 |
| 看 DeliveryAI 技术架构 | [docs/architecture/README.md](docs/architecture/README.md)：六仓、控制面 / 执行面、工作流、Agent 执行、模型网关、多租户、公有云与私有化部署 |
| 补背景知识 / 查名词 | [docs/knowledge/README.md](docs/knowledge/README.md)：FaaS、沙箱、Turn、Harness、RAG、Lease、Outbox 等 |
| 看智能客服资料 | [docs/research/README.md](docs/research/README.md) |
| 准备评测 / E2E 方向面试 | [docs/interview/README.md](docs/interview/README.md)：全流程逻辑 + 实现细节问答 + A 面四维 + 其他项目经验对照 |
| 查术语 | [docs/glossary.md](docs/glossary.md) |

## 结构

```text
docs/                     公开文档
  projects/               项目介绍：看板、DeliveryAI、E2E、简历与简历分析
  reviews/                年度复盘：工作主线、工作项主题、文档索引、MR 主题复盘
  research/               研究资料：智能客服实践、RAG 链路、平台退潮、产品格局
  interview/              面试准备：评测 / E2E 全流程逻辑 + 实现细节问答 + 其他项目经验
  architecture/           技术架构：六仓、控制面 / 执行面、工作流、Agent 执行、多租户
  knowledge/              知识库：技术名词表 + FaaS / 沙箱 / Turn / RAG 等背景技术
  glossary.md             术语表
context/                  工作上下文：任务卡、指标口径正本、来源清单、过期冲突登记
scripts/build_site.py     静态知识站生成器
scripts/build_task_index.py  任务索引生成器
site/                     静态知识网站（由 build_site.py 生成）
```

## 约定

1. **脱敏约定。** 公开内容不写内部链接、系统 ID、工单号、人名、邮箱、账号与内部代号；数字 ID 用 `[ID]`、MR 号用 `[MR]`、文档 token 用 `[TOKEN]` 占位。
2. **平台回读优先。** 状态都带日期；要动代码或改口径，先回读平台当前值，文档只当线索。
3. **结论可验证。** 评测、E2E 和架构结论都要说明版本、证据、边界与未闭环项，不把计划写成已完成。

## 维护

```bash
python3 work-context/scripts/build_site.py   # 重建静态知识网站
python3 work-context/scripts/build_task_index.py   # 打印任务索引，加 --write 才覆盖 README
```

## 面试复习站点

打开[复习首页](site/index.html)，按 Java 高频面试、Agent 面试考点和简历项目深挖复习。全书、讲义、题库和专题仍可从[资料库](site/review-library.html)查阅。
