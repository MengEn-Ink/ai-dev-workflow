# RAG 知识检索与对话链路拆解

整理日期：2026-12-23。资料来自一份代码走读文档《知识检索、对话》（51 页，导出时间 2026-02-05），覆盖对话入口与检索服务的实现。已隐去内部链接、服务地址、IP、数据集 ID 和内部模型代号；内部服务名、函数名与模块路径已做泛化，保留协议字段与流程逻辑便于对照实现。原文由流程图、代码片段和配置拼成，个别流程图导出后节点顺序散乱，本文以正文伪代码和配置为准，存疑处放在「核对发现」一节。

## 一、系统定位

这套服务是通用知识问答的 RAG 对话入口，负责「收问题 → 检索知识 → 拼 Prompt → 调模型 → 返回带角标的回答」。这份资料没有涉及意图识别、工具调用、澄清续接、风控和转人工，定位上更接近 RAG 问答底座，而不是业务 Agent。

![一、系统定位](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-01.png)

[可编辑源文件](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-01.excalidraw)

### 技术栈

| 组件 | 实现 | 说明 |
|---|---|---|
| 向量检索 | Elasticsearch kNN | `dense_vector` 维度 384，按知识类型分三个索引 |
| LLM | 多家通用大模型与内部模型 | 支持流式与非流式，按模型分配不同的召回文本 token 上限 |
| Embedding | 云端 Embedding、Jina、内部 BGE | 支持按请求强制指定类型 |
| Rerank | BGE Rerank、Jina Rerank | 精排开关控制，按请求可强制指定类型 |
| 缓存 | Redis | 搜索结果缓存、文档元数据与段落缓存 |
| 对象存储 | 对象存储服务 | 存文档元数据、段落内容、图片和视频 |

## 二、请求入口与主流程

### 1、请求参数

| 参数 | 默认值 | 用途 |
|---|---|---|
| `agent_id` / `dataset_id` / `version` / `env` | 必填 | 应用、数据集、版本与环境，决定索引与配置 |
| `query` | 必填 | 用户问题 |
| `trace_id` | — | 追踪 ID |
| `label` / `dir_ids` | 可选 | 标签过滤、目录过滤 |
| `top_k` | 2 | 召回数量 |
| `threshold` | 0.4 | 分数阈值 |
| `temperature` | 0.95 | 采样温度 |
| `stream` | false | 是否流式返回 |
| `model` | 可选 | 指定 LLM 模型 |
| `image_urls` | 可选 | 图片 URL 列表，触发图片检索 |
| `complex_query_analysis` | 0 或 1 | 是否开启复杂问题分析 |
| `rank_on-off` | 1 | 精排开关，原字段名带连字符 |
| `ext.cite` | true | 溯源开关 |
| `original_query` / `trans_query` | 可选 | 原始查询、翻译查询，用于国际化与多语言召回 |
| `words` | 可选 | 词元信息，拼接成 `tokens_query` 用于词元召回 |
| `sentence_dedup` | true | 句子去重开关 |
| `force_embedding` / `force_rerank` | 可选 | 强制指定 Embedding、Rerank 类型 |

### 2、响应结构

响应外层为 `code`、`data`、`msg`。`data` 的主要字段：

| 字段 | 说明 |
|---|---|
| `content` | 模型生成的回答，含角标 |
| `chat_id` / `sentence_id` / `is_end` | 会话、句子序号与结束标记 |
| `documents` | 溯源文档列表，层级为文档 → 段落 → 句子 |
| `usage` | `prompt_tokens`、`completion_tokens`、`total_tokens` |
| `collect_image` | 回答引用到的图片 URL 列表 |
| `debug.search` | 搜索结果调试信息，流式时做裁剪 |
| `reasoning_result` | 部分模型的推理结果 |

`documents` 里每个文档带 `document_id`、`document_name`、`web_url`、`video_url`、`knowledge_type`；段落带 `segment_id`、`segment_content`、`segment_coord`、`score` 和视频时间戳；句子带 `sentence_id`、`sentence_content`、`score`。

### 3、主流程

![3、主流程](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-02.png)

[可编辑源文件](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-02.excalidraw)

要点：

1. **缓存先行**：用请求中固定字段拼 JSON，排序后取 MD5 生成缓存 key；命中直接取 `search_result` 和 `token_info`，未命中才执行检索。缓存 TTL 60 秒，单个值超过 1MB 不缓存。
2. **预处理**：国际化数据集且带 `original_query` 时用原始查询替换 `query`；`original_query`、`trans_query` 与 `query` 重复时清空，避免重复向量化；查询里出现「视频」或「video」时打开视频提权；`words` 非空时拼成 `tokens_query`。
3. **并行检索**：带 `image_urls` 时文本检索与图片检索并行，否则只做文本检索，结果合并后统一处理。
4. **内容类型处理**：段落含 Markdown 图片语法时标记 `image_res`；含 `video_url` 时合并同一视频的多个段落并标记 `video_res`；含 Markdown 表格时切换到表格专用指令模板。
5. **token 截断**：`token_limit = 模型上限 - 2000`，2000 预留给 Prompt 模板；召回文本超限按 token 截断。`documents` 为空时置为「空」并关闭溯源。
6. **流式与非流式两条出口**：流式逐 chunk 解析并下发 SSE；非流式一次性生成后返回 JSON。两条路径结束时都走角标兜底、图片收集和溯源开关过滤。

## 三、检索服务

### 1、预处理

预处理做四件事：国际化数据集用 `original_query`；相同查询只保留一个；查询含「视频」「video」开 `video_boost`；`words` 拼成 `tokens_query`。

### 2、原子检索

![2、原子检索](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-03.png)

[可编辑源文件](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-03.excalidraw)

- **向量化**：`query`、`original_query`、`trans_query` 三路并行调用 Embedding，空查询直接返回空列表。
- **多场景召回**：融合模式下带 `DOC`、`WEB`、`VIDEO` 三个元信息，借 DOC 的 ES 实例一次请求完成（`df_k` 取默认召回数的 3 倍）；独立模式按三种知识类型并行搜索。开启视频提权且存在视频结果时只返回视频。
- **精排**：调用 Rerank 批量打分，写入 `ori_score` 并更新 `score`；表格内容按 `(1 - score) × 1/4 + score` 加权（最高提升 25%），再叠加专业词加权。精排失败时退回召回分数；精排后结果为空时用原始查询重试。
- **过滤与截断**：按阈值过滤（默认 0.4），按分数排序，按文档聚合，开启 `sentence_dedup` 时按 `segment_id` 去重并保留最高分，最后取 `top_k`。
- **后置处理**：从对象存储补齐段落信息，按 `ori_score` 降序、页码、坐标 `box[1]` 升序排序，保证同一文档内的引用顺序稳定。

### 3、复杂问题分析

![3、复杂问题分析](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-04.png)

[可编辑源文件](../../site/assets/flowcharts/rag-knowledge-retrieval-dialogue-04.excalidraw)

- 拆解失败或非复杂问题都兜底回原子检索，不影响主链路。
- `MAX_CHUNKS = 24`，子查询越多，单个子查询分到的召回数越少。
- 问题类型标为「并列」或「嵌套」时，分析结果里会带上推荐模型，供上层选择更强的 LLM。
- 子查询结果的去重只按 `segment_id` 保留首个结果，不比较分数。

### 4、异常与降级

| 场景 | 处理 |
|---|---|
| Embedding 调用异常 | 记录错误码，返回空向量，主流程继续 |
| Rerank 调用异常或返回空 | 回退到召回分数继续过滤、排序 |
| 复杂问题分析异常 | 兜底走原子检索 |
| 段落拉取异常或段落缺失 | 清理 ES 中的脏文档或脏段落，返回空列表 |
| 图片理解失败 | 记录图片解析错误码，不影响文本链路 |
| LLM 返回错误 | 直接返回 `error_code` 与 `error_msg` |

## 四、存储设计

### 1、Elasticsearch 索引

三类知识各用一个索引，命名规则为 `agent_{id}_{type}_{version}_{env}`。

| 字段 | DOC | WEB | VIDEO | 说明 |
|---|---|---|---|---|
| `agent_id` / `document_id` / `document_name` / `version` | 有 | 部分 | 部分 | 应用、文档与版本 |
| `dir_id` | 有 | — | — | 目录过滤 |
| `web_url` / `video_url` | — | `web_url` | `video_url` | 网页、视频地址 |
| `segment_id` / `sentence_id` / `sentence_content` | 有 | 有 | 有 | 段落与句子 |
| `sentence_vector` | 384 维 `dense_vector` | 同左 | 同左 | 向量 |
| `score` | 有 | 有 | 有 | 分数 |
| `knowledge_type` / `available` | 有 | 有 | 有 | 知识类型、是否可用 |
| `node_type` / `label` / `is_public` / `created_at` / `expired_at` | 有 | — | — | 文档索引特有 |
| `start_timestamp_second` / `end_timestamp_second` | — | — | 有 | 视频片段起止时间 |

### 2、对象存储目录

```text
{prefix}/
└── {agent_id}/
    └── {version}/
        └── documents/
            └── {document_id}/
                ├── metadata.json
                ├── segments/{segment_id}.json
                ├── images/{image_id}.png
                └── videos/{video_id}.mp4
```

检索阶段只从 ES 拿段落索引字段，完整的段落内容、图片和视频地址在后置处理时按需从对象存储拉取，并缓存在 Redis。

### 3、Redis 缓存

- 搜索结果缓存：key 由查询、原始查询、`agent_id`、`query_id`、`dataset_id`、`top_k`、`temperature`、`threshold`、`persona`、`version`、`label`、`style`、`complex_query_analysis`、`image_urls`、`env`、`sentence_dedup` 等字段拼 JSON 后取 MD5，TTL 60 秒。
- 文档元数据与段落缓存：按文档批量取元数据、段落与句子，减少对象存储请求；对象存储拉取失败时顺手清理 ES 脏数据。

## 五、特殊知识与多模态

### 1、图片

- 请求带 `image_urls` 时，文本检索与图片检索并行；图片检索先下载图片或用多模态模型理解图片内容，再把结果并入搜索列表。
- 段落中出现 Markdown 图片语法时，标记 `image_res=True`。
- `build_images` 按角标引用到的段落提取图片链接并去重，最终在响应结束的 `collect_image` 里返回可访问的图片 URL；未被引用的段落图片不会收集。
- 导出稿里「图片理解流程」和「图片理解服务接口」两小节的代码块为空，图片理解的具体 Prompt、入参和失败策略无法从原文核对。

### 2、视频

- 同一视频的多个段落合并成一段，后续段落标记 `contact_pass` 不再单独作为段落，`video_res=True`。
- 段落和句子都携带 `start_timestamp_second`、`end_timestamp_second`，支持按片段时间点溯源。
- 查询里出现「视频」或「video」时打开视频提权，存在视频结果时只返回视频结果。

### 3、表格

- 用 `|---|` 或 `| --- |` 判断 Markdown 表格，命中后加载表格专用指令模板。
- 模板包含五类指令：拒答（无答案直接回复拒答话术）、澄清（问题模糊时反问）、表格（按列名与行结构理解后严格按表格回复）、重点标注与友好回复、引用角标（只能放在句尾标点前）。
- 表格段落在召回与精排阶段都享受分数加权，提升被选入 Prompt 的概率。
- 表格二次解析默认关闭，配置里有解析地址、700 字节的分片阈值和老版解析策略开关，属于历史兼容项。

### 4、token 控制

- 召回文本按模型上限截断，统一预留 2000 token 给 Prompt 模板。不同模型上限差距很大：内部模型多在 5k–7k，通用长上下文模型 64k、128k 甚至百万级。
- 流式响应的 `debug.search` 做减负：段落内容截断到 384 字符，并移除 `label` 字段。
- `documents` 拼装时把所有段落拼成字符串，超限后按 token 切片再拼回。

## 六、角标与溯源

### 1、角标与映射规则

- 单个角标 `^[1]^`，连续角标 `^[1][2][3]^`。
- 模型输出里的临时编号不一定从 1 连续，解析时按引用的文档和段落重新编号：同一文档聚合为一个编号，文档内按段落聚合、段落内按句子追加。
- 最终编号去重并升序排列；重复角标 `^[1][1][2]^` 变为 `^[1][2]^`，乱序 `^[3][1][2]^` 变为 `^[1][2][3]^`，空角标 `^[]^` 替换为 `^`。
- 编号超出搜索结果数量时取最后一条兜底，不报错。

### 2、流式与跨 chunk 处理

- 模型输出被切成多个 chunk，角标可能被切断，例如 chunk1 以 `text^[1` 结尾、chunk2 以 `][2]^` 开头。
- 解析前先拼回上一个 chunk 未完成的角标；句尾孤立的 `^` 先移除并留到下一轮；如果最后一个匹配标记数量不成对，同样移到下一轮拼接，最多累积 10 个 chunk 或直到角标闭合。
- 个别模型（如 DeepSeek 系列）会频繁把角标切碎，流式循环里专门做了 chunk 合并：遇到 `^` 开始累积，直到再次出现 `^`、`is_end` 或超过 10 个 chunk 再一起解析。
- 解析时先转义括号，避免替换编号时误伤已生成的角标，处理完再还原。

### 3、兜底与开关

- 角标兜底：回答不是拒答话术、`documents` 为空且存在搜索结果时，把第一条搜索结果补成溯源文档，避免有知识依据却没有引用。
- 拒答判断用关键词匹配，原文列的拒答话术包括「找不到对应答案」和引导用户转人工的提示语。
- 溯源开关 `ext.cite=false` 时，响应里的 `documents` 清空。
- 流式输出用 SSE，每条为 `data: {...}\n\n`；非流式直接返回 JSON。

## 七、配置、并发与监控

### 1、主要配置

| 配置 | 值 | 说明 |
|---|---|---|
| `embedding_type` | 云端 Embedding / Jina / 内部 BGE | 可强制指定 |
| `rerank_model` | BGE / Jina | 精排 token 上限 14000 |
| 默认 LLM | 内部 3.5 代模型 | 支持多家通用模型与内部模型 |
| `is_merge` | true | 默认融合搜索 |
| `es_default_search_top_k` | 5 | ES 层默认召回数 |
| `cache_ttl` / `cache_max_size` | 60 秒 / 1024 KB | 超过 1MB 不缓存 |
| `MAX_CHUNKS` | 24 | 复杂问题拆解后的总片段上限 |

### 2、并发与线程池

- 主线程池 50、子线程池 1 为 30、子线程池 2 为 20。
- 并行点四处：文本与图片检索并行；主查询、原始查询、翻译查询三路向量化并行；独立搜索模式下 DOC、WEB、VIDEO 三场景并行；段落信息批量填充并行。

### 3、监控与错误码

- 首个流式 chunk 到达时上报一次直方图指标，记录响应耗时；监控受独立开关控制。
- 错误码表覆盖四类：Embedding 调用失败、获取段落失败、图片解析失败、Redis 获取文档失败。

## 八、与智能客服实践资料的对照

[智能客服在 AI 时代的演进与业务实践](ai-customer-service-practice.md) 讲的是业务与 Agent 工程体系，这份资料补的是 RAG 检索与回答服务的内部实现，两者层次不同，可以互相对照，但不是同一个系统。

| 维度 | 实践资料里的客服链路 | 这份资料里的 RAG 服务 |
|---|---|---|
| 知识分类 | 平台信息、商家知识库、挖掘答案、平台 SOP 四路；本地生活另分六类 | 按载体分 DOC、WEB、VIDEO 三个 ES 索引，外加图片与表格 |
| 理解用户 | 意图体系、LLM 改写扩写、追问与选项消歧 | 复杂问题分析、子问题拆解与并发检索、增强查询；多语言走原始查询与翻译查询 |
| 召回 | 多路召回、SOP 预跑、规则知识 | 文本与图片并行检索、多场景融合或独立搜索、向量召回加 Rerank 精排 |
| 排序与冲突 | 按答案来源优先级采用，冲突走兜底或转人工 | 分数阈值、表格与专业词加权、按 `segment_id` 去重；未涉及多源冲突仲裁 |
| 生成与风控 | 安全拦截、内容风控、转人工、答案组装 | 拒答关键词、角标兜底、溯源开关；没有风控与转人工 |
| Agent 能力 | Harness 负责多轮、工具、澄清续接、观测、灰度与评测 | 以单次 query 为中心的问答入口，没有工具调用、澄清续接与评测体系 |

需要提醒的口径差异：实践资料里旧客服链路检索知识卡片的 TopK 约 20 条，这份资料接口层 `top_k` 默认 2、ES 配置默认 5，三者对应的层级和系统都不同，不能直接横向比较。

## 九、核对发现与待确认

| 项 | 原文写法 | 核对意见 |
|---|---|---|
| Embedding 维度 | 配置 `embedding_length = 380`、`embedding_output_length = 384`，ES 向量维度 384 | 两处长度不一致，疑为笔误或截断参数，需回读代码确认 |
| 默认召回数量 | 请求参数 `top_k` 默认 2，流程图默认 `default_top_k=2`；配置 `es_default_search_top_k = 5` | 应为接口层与 ES 层两个默认值，需确认调用链上谁覆盖谁 |
| 缓存 key 覆盖范围 | key 含 `query`、`dataset_id`、`top_k`、`threshold` 等 16 个字段 | 未包含 `dir_ids`、`rank_on-off`、`model`、`force_embedding`、`force_rerank`、`words`、`ext.cite`；60 秒内换过滤条件或模型可能命中旧缓存，需确认是否另有隔离 |
| 精排兜底 | 异常处理写 Rerank 失败用召回分数；流程图另有「精排后结果为空用原始查询重试」 | 是两个分支，不矛盾，但重试次数和失败后是否继续用召回分未写明 |
| 复杂问题分析字段 | 只给出 `question_type`、`question_decomposition_result`、`recommend_model` | 问题类型枚举只有「简单」「并列」「嵌套」三类示例，完整性待确认 |
| 图片理解链路 | 章节标题在，代码块与图片流程为空 | 原文该段疑为截图或折叠块，导出稿缺失；图片如何转成检索查询无法核对 |
| 流程图完整性 | 导出稿里流程图被拆成零散文字节点 | 主流程与检索流程按正文代码片段整理，个别判断顺序（如精排关闭分支）未在图上对齐，引用前最好回读代码 |
| 文档时效 | 导出时间 2026-02-05，模型列表含多家通用模型与 Gemini 系列 | 配置和模型清单可能已变更，引用具体模型名或阈值时写日期 |

## 十、可以带走的点

1. **缓存是检索链路的一等公民**：60 秒短 TTL 加 1MB 上限，先挡住重复请求，再谈优化模型。
2. **并发点要拆细**：向量化、多场景检索、文本与图片检索、段落回填各自并行，线程池分池隔离，避免一类任务打满所有线程。
3. **精排要有降级路径**：Rerank 失败退回召回分，复杂问题分析失败退回原子搜索，图片理解失败不影响文本链路。
4. **角标不是后处理小事**：跨 chunk、乱序、重复、超界、无角标兜底和引用开关，每一类都会直接影响用户看到的溯源结果。
5. **表格和视频需要专门的链路**：表格要专用指令和分数加权，视频要段落合并、时间戳和查询提权，通用文本流程兜不住。
6. **接口缓存 key 要覆盖所有影响结果的参数**：这份资料的 key 漏了过滤、模型与强制策略字段，是自查代码时值得借鉴的反面清单。

## 来源

- 内部代码走读文档《知识检索、对话》，51 页，导出时间 2026-02-05；覆盖对话入口、检索服务、数据存储、特殊场景、角标处理、配置与异常。
- 对照资料：[智能客服在 AI 时代的演进与业务实践](ai-customer-service-practice.md)（2026-12-21）、[从 Coze 企业版下线看 AI 工作流平台退潮](ai-workflow-platform-shift.md)（2026-12-24）、[2026 智能客服产品格局与工程落地现状](customer-service-landscape-2026.md)（2026-12-24）、[Agent 评测公开资料补编](../interview/agent-eval-public-update-2026-12.md)（2026-12-24，含 RAG 路由感知评测与引用核证）。
