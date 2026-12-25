# 页面体系与知识地图

> 整理日期：2026-12-25。本文说明 GitHub Pages 知识站的页面分组、内容生产链路、图示约定、阅读路径和维护方式。站点由 `work-context/scripts/build_site.py` 从 `work-context/docs/` 的 Markdown 生成，公开地址为 `https://mengen-ink.github.io/ai-dev-workflow/`。

## 1. 这套页面体系解决什么问题

知识站不是把长文档原样搬到网页，而是把「工作内容」拆成可检索、可面试、可复盘的功能页面。每页只回答一个核心问题，页面之间用主题导航、文内链接和阅读路径连接。

页面体系有三个目标：

1. **能找得到。** 从总览、顶部导航或搜索进入，先看全景，再按问题深入。
2. **能读得懂。** 每页先给结论、快速统计和图示，再展开实现细节、状态机、失败恢复和面试问答。
3. **能维护。** Markdown 是唯一源文档，HTML 由脚本生成；改内容只改源文档，不手改生成页面。

## 2. 页面分组与职责

站点按 8 个导航组组织，共 71 个功能页面。

| 导航组 | 页面数 | 主要回答的问题 | 入口 |
|---|---:|---|---|
| 全书 | 9 | 按学习地图重排的整本书：封面、前言、七篇三十章与附录 | [全书目录](../../site/book.html) |
| 总览 | 2 | 站点有哪些内容、页面怎么组织、从哪里开始读 | [知识总览](../../site/index.html) · [页面体系](knowledge-system.md) |
| Agent 评测 | 5 | 评测系统怎么分工、优化闭环怎么走、实现细节和公开实践是什么 | [评测全景](../interview/evaluation-flow.md) |
| 端到端测试 | 5 | E2E 怎么验证真实链路、UI 两段式协议和发布门禁怎么设计 | [E2E 全景](../interview/e2e-flow.md) |
| 技术架构 | 6 | 控制面 / 执行面、Workflow、Session / Turn、多租户、可靠性，以及公有云 / 私有化部署怎么落地 | [架构全景](../architecture/deliveryai-architecture.md) |
| 智能客服 | 5 | RAG、Harness、业务差异、产品格局和平台退潮说明了什么 | [客服全景](../research/ai-customer-service-practice.md) |
| 知识库 | 2 | FaaS、沙箱、Turn、Lease、Outbox 等概念是什么，怎么在项目里用 | [背景技术](tech-background.md) · [技术名词表](tech-glossary.md) |
| 面试 | 37 | Agent 项目口述与评测问答，Java 后端基础、Hot 100 与牛客字节面经 | [面试速查](../interview/interview-cheatsheet.md) · [Java 后端讲义](../interview/java-backend/README.md) |

### 2.1 页面与图示索引

下表列出各专题入口。Java 后端讲义的 34 个章节从讲义目录进入。

| 页面 | 导航组 | 图示数 | 这页主要回答 |
|---|---|---:|---|
| [知识总览](../../site/index.html) | 总览 | 0 | 站点有哪些内容，从哪里开始读 |
| [页面体系](../../site/knowledge-map.html) | 总览 | 5 | 页面怎么分组、图示怎么读、如何维护 |
| [全书目录](../../site/book.html) | 全书 | 2 | 六阶段主线、七篇结构、三条阅读路线与插图说明 |
| [第一篇 基础](../../site/book-01-foundations.html) | 全书 | 2 | L0–L1：边界、模型接口、ReAct 循环、工具设计 |
| [第二篇 上下文](../../site/book-02-context.html) | 全书 | 2 | L2：工作集、压缩、记忆、RAG、成本与缓存 |
| [第三篇 运行时](../../site/book-03-runtime.html) | 全书 | 2 | L3：Harness 七部件、Workspace、沙箱、长任务、网关 |
| [第四篇 编排](../../site/book-04-orchestration.html) | 全书 | 2 | L4：五种 Workflow、多 Agent、协议、研发工作流 |
| [第五篇 评测与 E2E](../../site/book-05-quality.html) | 全书 | 3 | L5：评测五层、评分器、EDD、E2E 门禁、归因、Trace |
| [第六篇 项目实战](../../site/book-06-deliveryai.html) | 全书 | 2 | DeliveryAI 架构、评测优化、E2E、客服、看板 |
| [第七篇 面试与复盘](../../site/book-07-interview.html) | 全书 | 2 | 答题框架、面试题库、STAR+E 复盘 |
| [附录](../../site/book-appendix.html) | 全书 | 0 | 名词、背景技术、学习地图、课程清单、研究索引 |
| [评测全景](../../site/evaluation.html) | Agent 评测 | 6 | 三套评测系统怎么分工，优化链路怎么走，卡点和面试怎么讲 |
| [优化与报告](../../site/evaluation-optimization.html) | Agent 评测 | 3 | 优化任务、四阶段、报告可比性和采纳 |
| [评测问答](../../site/evaluation-qa.html) | Agent 评测 | 2 | 评测优化的实现细节和边界 |
| [项目经验](../../site/evaluation-practices.html) | Agent 评测 | 3 | 其他项目的评测做法和公开实践 |
| [评测资料补编](../../site/evaluation-practices-2026.html) | Agent 评测 | 4 | EDD、Judge 校准、轨迹基准和 RAG 路由评测 |
| [E2E 全景](../../site/e2e.html) | 端到端测试 | 4 | E2E 分层、API 链路、环境与核心业务 |
| [UI 两段式协议](../../site/e2e-ui.html) | 端到端测试 | 2 | emit-plan / emit-result / collect 怎么交接 |
| [门禁与报告](../../site/e2e-gate.html) | 端到端测试 | 2 | 固定 DAG、归因、报告、探针与 SLO |
| [E2E 问答](../../site/e2e-qa.html) | 端到端测试 | 1 | 端到端测试的实现细节和追问 |
| [E2E 项目资料](../../site/e2e-project.html) | 端到端测试 | 2 | 项目背景、难点、状态和缺口 |
| [架构全景](../../site/architecture.html) | 技术架构 | 4 | 六仓、领域模型、进程分工和边界 |
| [执行链路](../../site/architecture-execution.html) | 技术架构 | 2 | Workflow、Session、Turn、Daemon 和 Sandbox |
| [平台与数据](../../site/architecture-platform.html) | 技术架构 | 2 | 多租户、Artifact、可靠性和前端 |
| [架构问答](../../site/architecture-qa.html) | 技术架构 | 2 | 架构取舍、风险和 12 个高频问题 |
| [架构项目介绍](../../site/architecture-project.html) | 技术架构 | 2 | 产品两端、角色和模块地图 |
| [公有云与私有化](../../site/architecture-cloud.html) | 技术架构 | 3 | Manager、SSO、Sandbox、需求 / 代码集成、客户账号资源与鉴权 |
| [客服全景](../../site/customer-service.html) | 智能客服 | 4 | 演进、RAG 到 Harness、工具和评测 |
| [业务与底座](../../site/customer-service-practice.html) | 智能客服 | 2 | 电商 / 本地生活差异、记忆、评测和沙箱 |
| [RAG 链路](../../site/customer-service-rag.html) | 智能客服 | 4 | 检索、Rerank、角标溯源、缓存和降级 |
| [产品格局](../../site/customer-service-landscape.html) | 智能客服 | 3 | 四类玩家、选型四问和 12 周落地节奏 |
| [平台退潮](../../site/customer-service-platform-shift.html) | 智能客服 | 3 | 画布式平台退潮和 Harness 范式 |
| [背景技术](../../site/tech-background.html) | 知识库 | 2 | FaaS、沙箱、Turn、Lease、Outbox 等概念 |
| [技术名词表](../../site/glossary.html) | 知识库 | 1 | 50+ 名词的定义、项目用法和常见误区 |
| [面试速查](../../site/interview.html) | 面试 | 2 | 30 秒 / 2 分钟介绍、四步答题法和问答索引 |
| [A 面四维](../../site/agent-dev-evaluation-a-side.html) | 面试 | 2 | 项目核对、Agent 与评测基础、编程语言、105 道问答题原文 |
| [Java 后端开发面试讲义](../interview/java-backend/README.md)及 34 章 | 面试 | 2 | Hot 100、牛客字节面经、Java、数据库、系统设计与大数据 |

## 3. 页面之间的关系

页面不是孤立的目录，而是「总览 → 主题全景 → 实现细节 → 问答 / 实践」四层结构：

```mermaid
flowchart TB
  HOME["知识总览 / 页面体系"] --> EVAL["Agent 评测"]
  HOME --> E2E["端到端测试"]
  HOME --> ARCH["技术架构"]
  HOME --> CS["智能客服"]
  HOME --> BASE["知识库"]
  HOME --> INT["面试速查 / A 面四维"]
  EVAL --> EVAL2["优化与报告 / 实现问答 / 项目经验 / 公开资料"]
  E2E --> E2E2["UI 协议 / 门禁与报告 / 实现问答 / 项目资料"]
  ARCH --> ARCH2["执行链路 / 平台与数据 / 架构问答 / 项目介绍"]
  CS --> CS2["业务与底座 / RAG 链路 / 产品格局 / 平台退潮"]
  BASE --> BASE2["背景技术 / 技术名词表"]
  EVAL -.-> BASE
  E2E -.-> ARCH
  CS -.-> EVAL
  INT -.-> EVAL
  INT -.-> E2E
  INT -.-> ARCH
  INT -.-> CS
```

## 4. 每个页面的固定结构

一个功能页通常包含五段：

| 区块 | 作用 | 读者得到什么 |
|---|---|---|
| 页头 | 标题、定位、快速统计 | 先知道这页讲什么、规模多大 |
| 顶部图示 | 2–5 张 HTML / CSS 图 | 先建立结构、流程和边界 |
| 正文源文档 | 从 Markdown 抽取对应章节 | 看状态机、接口、取舍和失败恢复 |
| 文内目录 | 右侧自动生成的章节导航 | 长页可跳转，面试前可快速定位 |
| 页脚与相关入口 | 返回总览、交叉链接 | 继续读下一层，不形成死路 |

页面上的「快速统计」只做阅读导航，不是业务指标；动态数量以源文档和仓库最新命令为准。

## 5. 图示体系：七类图和三种读法

站点的图示由 `build_site.py` 生成，使用统一的 HTML / CSS 组件，不依赖外部图片或 CDN。常见七类图：

| 图示类型 | 适合回答 | 读法 |
|---|---|---|
| 流程图 `flow` | 谁先谁后、输入输出是什么 | 从左到右或从上到下，先看节点，再看分支说明 |
| 分层图 `stack` | 系统有哪几层、每层负责什么 | 从底层基础设施往上层能力读，或从入口往数据面读 |
| 对比图 `compare` | 两到三类方案、角色或阶段的差异 | 先看每列标题，再横向比较同一维度 |
| 状态图 `state` | 对象如何流转、失败后去哪里 | 先看主链路，再看 `↳` 分支和退出条件 |
| 时间线 `timeline` | 演进、里程碑、落地节奏 | 从上到下看时间顺序，注意每项的「变化 / 结果」 |
| DAG `dag` | 固定依赖、并行节点和汇聚点 | 先看入口，再看并行分支，最后看聚合节点 |
| 时序图 `seq` | 谁和谁按什么顺序交互、请求与返回 | 顶部是参与方，从上往下按编号读；实线是调用，虚线是返回 |

正文里的 Mermaid `sequenceDiagram`、`flowchart`、`stateDiagram` 由 `build_site.py` 解析后转成 `seq`、`mflow`、状态流组件渲染，源码仍折叠保留；复杂或暂不支持的语法回退为折叠源码。

三种读法：

1. **先读标题和图注。** 每张图都有标题、编号、短标签和图注；图注说明「这张图最重要的判断」。
2. **再看节点和箭头。** 节点上的小字是输入、职责或产物；箭头表示依赖、数据流或状态迁移，不代表时间长度。
3. **最后回到正文。** 图负责建立心智模型，正文负责给出接口、字段、边界和失败恢复。

颜色只做辅助：青绿色偏主链路或执行，琥珀色偏输入、风险和待确认，蓝色偏平台 / 执行面，玫红色偏决策、边界或结果。颜色不替代文字，深色模式下也保持可读。

### 5.1 移动端阅读

站点按 980px 和 640px 两个断点适配手机：

- **导航**：≤980px 侧栏变成抽屉，点菜单按钮打开；打开时有遮罩、锁定页面滚动，点遮罩、点链接、按 Esc 或放大窗口都会关闭。
- **排版**：≤640px 单列；流程图从横排改为纵向堆叠，节点高度随内容，不再出现大块留白；正文 16px、行高 1.78，标题降一级。
- **宽表**：4 列及以上的表格在窄屏下保持可读列宽、横向滚动，并在表下显示「左右滑动查看」提示；3 列及以下的表格自适应宽度。
- **代码与时序图**：超宽时在容器内横向滚动，同样显示滑动提示；复制按钮在触屏设备上常显。
- **触控**：菜单、主题按钮 38px，侧栏链接加大点击区域；顶栏固定，锚点跳转预留 88px 偏移。
- **主题**：默认跟随系统深浅色，顶栏可手动切换。

## 6. 阅读路径

| 场景 | 时间 | 顺序 | 目标 |
|---|---|---:|---|
| 面试前快速过一遍 | 30 分钟 | [面试速查](../interview/interview-cheatsheet.md) → 评测 / E2E 速答表 | 能讲清主线、边界和三个硬问题 |
| 准备项目深挖 | 1 小时 | [评测全景](../interview/evaluation-flow.md) → [E2E 全景](../interview/e2e-flow.md) → [架构全景](../architecture/deliveryai-architecture.md) | 能讲清状态机、证据和失败恢复 |
| 架构 / 方案评审 | 2 小时+ | [背景技术](tech-background.md) → [技术架构](../architecture/deliveryai-architecture.md) → 评测与 E2E 接入 | 能画系统图、说清取舍和风险 |
| 新增或维护页面 | 按需 | [页面体系](knowledge-system.md) → 对应主题源文档 → 站点构建与门禁 | 改一处源文档，生成一致页面 |

## 7. 内容生产与发布流水线

```mermaid
flowchart LR
  A["Markdown 源文档<br/>work-context/docs"] --> B["build_site.py<br/>解析章节 / 表格 / 列表 / Mermaid"]
  B --> C["HTML 页面<br/>页头 / 图示 / 正文 / 目录"]
  B --> D["search-index.js<br/>标题与章节索引"]
  C --> E["make catalog && make check<br/>结构 / 测试 / 敏感信息"]
  D --> E
  E --> F["GitHub Actions<br/>Deploy GitHub Pages"]
  F --> G["线上回读<br/>HTTP 200 / 断链检查"]
```

流水线的关键约束：

- **唯一源文档。** 页面正文来自 Markdown；改内容改源文档，HTML 重新生成。
- **生成器只使用 Python 标准库。** 不依赖 Node、外部 CDN 或构建服务，离线也能打开。
- **发布前跑门禁。** `make catalog` 更新索引，`make check` 跑结构、单测、离线评测和敏感信息扫描。
- **GitHub Pages 只托管静态文件。** 站点使用相对链接，部署在 `/ai-dev-workflow/` 子路径下。

## 8. 新增或修改页面的步骤

1. 在 `work-context/docs/` 下找到对应主题文档；没有合适文档时先补源文档，不直接写 HTML。
2. 在 `work-context/scripts/build_site.py` 的 `main_v2()` 中登记页面：slug、导航组、标题、描述、源文档章节、图示和快速统计。
3. 需要新图时，在对应 `*_diagrams()` 函数中用现有组件组合（时序图用 `seq()`）；每张图写清标题、编号、短标签和图注。
4. 在 `NAV_GROUPS` 中把页面放进正确的导航组；如果是新主题组，同时更新顶部导航、首页入口和阅读路径。
5. 运行 `python3 work-context/scripts/build_site.py` 生成站点。
6. 检查站内链接、移动端布局、深色模式和搜索索引；确认没有内部链接、真实 ID、人名、账号或安全细节。
7. 运行 `make catalog && make check`，提交并推送到 `main`；GitHub Actions 会自动部署 Pages。

## 9. 页面质量检查清单

- [ ] 页面开头能一句话说清「这页回答什么问题」。
- [ ] 至少有 1 张图或 1 张表，图注说明最重要的判断。
- [ ] 正文包含边界、失败恢复、取舍或未闭环项，不只罗列接口名。
- [ ] 页面之间有入口和出口，不留孤立页。
- [ ] 快速统计与源文档一致，动态数字带日期或口径。
- [ ] 站内链接存在，相对路径在 `/ai-dev-workflow/` 子路径下可用。
- [ ] 没有内部链接、真实资源 ID、人名、邮箱、账号、凭据或未公开的安全细节。
- [ ] 移动端不横向溢出，图表在窄屏下可读。
- [ ] `make catalog && make check` 通过，Gitleaks 无泄漏。

## 10. 常见问题

### Q1. 为什么不能直接改 `work-context/site/*.html`？

HTML 是生成物。直接改会在下次运行 `build_site.py` 时被覆盖，也会让页面和源文档不一致。改 Markdown 或 `build_site.py`，再重新生成。

### Q2. 为什么有些页面的 Mermaid 只显示源码？

正文里的 `sequenceDiagram`、`flowchart`、`stateDiagram` 会渲染成 `seq`、`mflow`、状态流组件，源码折叠保留方便复制；复杂或暂不支持的语法回退为折叠源码，页面顶部的 HTML / CSS 图承担主要解释。这样离线打开不依赖 Mermaid CDN。

### Q3. 为什么图示要用 HTML / CSS，不用图片？

HTML / CSS 图可以随主题切换、适配窄屏、支持搜索文本，也不需要额外图片资源。复杂结构再用 Mermaid 源码补充。

### Q4. 新增页面后，搜索为什么没有出现？

搜索索引由 `build_site.py` 重新生成。先运行脚本，再刷新页面；不要手改 `assets/search-index.js`。

### Q5. 页面内容和源文档冲突怎么办？

以源文档和仓库最新命令为准。先修正源文档，再重建站点；如果只是图示表达不清，改 `build_site.py` 的图和图注。

## 11. 当前站点数据

| 项 | 当前值 |
|---|---|
| 功能页面 | 71 页 |
| 导航组 | 8 组 |
| 中文字符 | 约 27.7 万 |
| 图示类型 | 流程 / 分层 / 对比 / 状态 / 时间线 / DAG / 时序 |
| HTML / CSS 图示 | 91 张 |
| 发布方式 | GitHub Actions → GitHub Pages |
| 公开地址 | `https://mengen-ink.github.io/ai-dev-workflow/` |

## 12. 相关入口

- [知识总览](../../site/index.html)
- [评测全景](../interview/evaluation-flow.md)
- [端到端测试全流程](../interview/e2e-flow.md)
- [DeliveryAI 技术架构](../architecture/deliveryai-architecture.md)
- [智能客服实践](../research/ai-customer-service-practice.md)
- [背景技术](tech-background.md)
- [技术名词表](tech-glossary.md)
- [面试速查](../interview/interview-cheatsheet.md)
