# 评测功能全流程逻辑

> 面试准备用。把评测相关的三套系统放在一张图里讲清楚，重点是评测优化系统。素材来自代码、接口契约与工作沉淀（截至 2026-12-23）；与代码冲突时以代码为准。

## 1. 先分清三套系统

| 系统 | 做什么 | 何时发生 | 上游 / 执行 | 代码根 |
|---|---|---|---|---|
| 离线评测（评测中心） | 把评测集、评估器提交成实验，跑分并聚合报告 | 事后 | 内部评测平台 API → 评测执行服务 | 离线评测领域与应用服务 |
| 工作流节点评估（门禁） | 工作流节点级 gate 评估，产出 passed / failed 判定 | 工作流执行中 | 评测沙箱内跑 Agent | 工作流评估领域与应用服务 |
| 评测优化系统（评测与改进） | 问题池 → 生成评测集 → 基线 → 分析 → 优化候选 → 复评 → 报告 → 采纳 | 人工发起 | 生成 Agent + AgentKit 评测中心 + 工作流优化 | 评测优化应用服务与领域 |

两个容易混的点：节点评估、离线评测、评测优化是三套不同的服务边界；评测优化是最上层的改进闭环。

## 2. 端到端链路

**图 1：评测优化端到端链路（完整版，补上生成、校验和导入细节）**

```mermaid
flowchart TD
  Q["问题池<br/>人工录入 · 需求中心节点反馈 · 对话添加"] --> T["创建优化任务<br/>冻结题目 / 目标模板与版本 / 仓库上下文"]
  T --> G["启动生成<br/>绑定生成对话 · 组装首轮输入"]
  G --> A["生成 Agent 产出 bundle<br/>manifest.json + validation.json + 评测集 zip"]
  A --> S["提交产物<br/>校验 manifest / 哈希 / 覆盖全部冻结问题"]
  S --> I["上传评测集包 → AgentKit 导入<br/>Benchmark / 版本 / Case"]
  I --> R["READY：可发起工作流优化"]
  R --> B["baseline-evaluation<br/>基线评测（system 节点）"]
  B --> AN["analyze-report<br/>诊断 Agent 产出分析报告"]
  AN --> O["optimize-candidate<br/>优化 Agent 产出候选工作流 + 编辑提案"]
  O --> E["evaluate-candidate<br/>候选复评（system 节点）"]
  E --> F["最终报告<br/>comparison + gate_pass_rate + workflow_changes"]
  F --> AD["人工采纳<br/>改名 · eval→custom · 记录 adopted_workflow_id"]
```

整条链路分三段：**生成与导入**（问题池 → 优化任务 → 评测集 READY）、**工作流优化**（基线 → 诊断 → 候选 → 复评 → 最终报告）、**人工采纳**（改名、切来源、写回 ID）。

### 2.1 八段拆解：输入、动作、产物、失败处理

| 阶段 | 输入 | 核心动作 | 产物 | 失败与恢复 |
|---|---|---|---|---|
| 问题池 | 人工录入、需求中心节点反馈、对话添加 | 收集问题、忽略 / 恢复、按更新时间倒序 | 待处理问题（PENDING） | 软删保留；已忽略归入已处理 |
| 创建优化任务 | 1~100 个问题、一个或多个同模板同版本的需求实例 | 校验归属、冻结题目 / 模板版本 / 仓库上下文 | 优化任务（PENDING_GENERATION） | 幂等；同 token 换请求 409；失败可原地重置 |
| 启动生成 | 冻结输入、可选模型 / 推理档位 | 绑定生成对话、组装首轮输入、启动生成 Agent | 生成对话 + 生成工作流实例 | 缺仓库上下文 400；推理档位失效回退默认档位 |
| 提交产物与导入 | 生成 Agent 产出的 bundle | 校验 manifest / 哈希 / 覆盖全部冻结问题，上传并导入 AgentKit | 评测集 READY（Benchmark / 版本 / Case） | 结果不明保留阶段对账；明确 4xx 进 FAILED |
| 基线评测 | 冻结评测集、源工作流 | system 节点调评测服务、轮询并校验报告 | 基线 ReportDocument | 报告不可用或 Case 不全不进入 comparison |
| 诊断与优化候选 | 基线报告、完整来源上下文 | 诊断 Agent 产出 findings；优化 Agent 产出候选工作流 + 编辑提案 | 分析报告 + 独立候选工作流 | 诊断 / 优化隔离；编辑提案由平台校验 |
| 候选复评与最终报告 | 候选工作流、同一评测集 | system 节点复评；后端组装最终报告 | comparison + gate_pass_rate + workflow_changes | 不可比不生成 comparison；缺值写 null |
| 人工采纳 | 最终报告、候选工作流 | 校验管理员 / 报告 / 变更，事务内改名、eval→custom、写回 ID | 新的 custom 工作流 | 重复调用幂等返回；并发用行锁收敛 |

两条状态线不要混：**优化任务**管「评测集有没有准备好」，状态是 `PENDING_GENERATION → GENERATING → UPLOADING → IMPORTING → READY`；**工作流优化**管「工作流改得怎么样」，阶段是 `baseline-evaluation → analyze-report → optimize-candidate → evaluate-candidate → COMPLETED`。评测集 READY 之前不能发起工作流优化；工作流优化结束后，采纳是单独的人工动作。

### 2.2 谁在干活：system 节点、Agent 节点和人工动作

- **system 节点**：`baseline-evaluation`、`evaluate-candidate`。由 orchestrator 调评测服务、轮询并校验报告，不创建 Agent 会话。
- **Agent 节点**：`analyze-report`（诊断师）、`optimize-candidate`（优化师），以及前面产出评测集 bundle 的生成 Agent。
- **人工动作**：创建优化任务、启动生成、最终采纳。创建只冻结输入，启动才产生副作用，采纳必须由人确认。

## 3. 阶段一：问题池

- 接口：`ListOptimizationQuestions`（读）、`UpsertOptimizationQuestion`（写）、`IgnoreOptimizationQuestions`（批量忽略 / 恢复）、`DeleteOptimizationQuestions`（批量删除）。
- 主要字段：QuestionId、ProductId、Category、Title、Prompt、RubricJson、Enabled、Revision、Source、Status、RequirementId、Stage、Workflow、WorkflowInstanceNodeId、SubmitterId、SubmitterName、TriageState。
- 来源：本期只允许 `USER_FEEDBACK`（用户反馈）；历史 `AUTO_DETECTION` 只保留读取。
- 状态：
  - Status：`PENDING` 待处理 → `PROCESSED` 已处理；进入优化任务即置为已处理，任务后续失败也不回退。
  - TriageState：`ACTIVE` / `IGNORED` / `DELETED`；已忽略在统计和筛选中归入已处理，列表标签仍显示「已忽略」。
  - Counts：Pending、Processed（含已忽略）、Ignored；历史状态字段保留并固定返回 0。
- 排序：更新时间倒序 + 问题 ID 倒序（同时间戳按 ID 倒序）。
- 幂等与并发：ClientToken + RequestDigest 走共享回执；Revision 乐观并发（ExpectedRevision）；编辑来源冲突 409。
- 权限与归属：普通成员只能编辑本人反馈；归档产品、已删除条目禁止写入；节点反馈按 RequirementId（DA TaskID）+ WorkflowInstanceNodeId 关联，服务端校验归属并保存首次来源快照。
- 脱敏：问题正文、关键词、提交人、共享回执在 SQL / HTTP / 网关观测副本里脱敏，业务内容保留原值。

## 4. 阶段二：优化任务

### 4.1 状态机

```mermaid
stateDiagram-v2
  [*] --> PENDING_GENERATION
  PENDING_GENERATION --> GENERATING: 绑定生成对话
  GENERATING --> UPLOADING: 产物校验通过
  UPLOADING --> IMPORTING: 上传完成
  IMPORTING --> READY: 全部评测集 READY
  GENERATING --> FAILED: 生成明确失败
  UPLOADING --> FAILED: 上传明确失败
  IMPORTING --> FAILED: 导入明确失败
  PENDING_GENERATION --> CANCELLED: 取消
  GENERATING --> CANCELLED: 取消
  UPLOADING --> CANCELLED: 取消
  IMPORTING --> CANCELLED: 取消
  FAILED --> PENDING_GENERATION: 原地重置
  CANCELLED --> PENDING_GENERATION: 原地重置
  FAILED --> UPLOADING: 显式重新提交产物
  READY --> [*]
  FAILED --> [*]
  CANCELLED --> [*]
  note right of UPLOADING
    结果不明时保留原阶段与写入意图，
    等待对账；只有显式重试才清过期意图
  end note
```

- 全部冻结评测集 READY 才算任务 READY；任一评测集 FAILED 任务 FAILED。
- 结果不明（超时等）不推进，保留原阶段等待对账；显式重新提交产物可重建评测集子集回到 UPLOADING。

### 4.2 创建（冻结输入）

- `CreateOptimizationTask(ProductId, ClientToken, WorkflowInstanceId, QuestionIds[1..100], WorkflowInstanceIds[可选，多需求合并])`。
- 校验：产品管理员；所有来源实例同产品、同流程模板、同模板版本；题目的需求归属必须在来源实例集合内（多实例无法归属则拒绝）。
- 冻结：目标模板 / 版本、题目快照（Revision、标题、Prompt、Rubric、来源上下文）、工作区、生成配置（请求摘要、输入摘要、模板、模型、镜像）。
- 进入优化任务即把题目置为 PROCESSED。
- 幂等：ClientToken；同 token 换请求 409。

### 4.3 启动生成

- `StartOptimizationTaskGeneration(ProductId, OptimizationTaskId, ClientToken, 可选 AgentTemplateID / ModelID / ReasoningLevel)`。
- 后端读取冻结的仓库上下文、组装首轮输入并启动生成，返回 ConversationId + GenerationWorkflowInstanceId。
- 缺少仓库上下文 → 400；产品管理员才能调用；幂等摘要排除 Top 等传输字段；回执提交后立即 Reconcile。

### 4.4 生成契约与模型兜底

- 生成契约 `benchmark-profile/v1`：Required 裁判 + 运行时环境变量绑定；保留原评分协议。
- 裁判失败不回退程序评分、不发布数值分数；纯程序评分用字符串 `None`。
- 生成器注入模型连接配置（默认 `chat_completions`）；模型连接项需同时配置。
- 模型兜底：`ResolveWithFallbackAndDefaultReasoning` —— 模型可用但推理档位失效时回退到模型默认档位；离线评测与优化候选共用。

### 4.5 提交产物与导入

- `SubmitOptimizationTaskArtifact(ArtifactId, ClientToken)`：只消费绑定到本任务生成实例的受控 bundle（`entry=manifest.json`）。
- 校验：manifest.complete=true、任务 ID / 输入摘要 / 镜像一致、仓库上下文与冻结输入一致、文件列表安全且不重复、manifest.json + validation.json 齐全、文件大小与 SHA256 一致、数据集覆盖全部冻结问题、Case 引用的题目 revision 一致。
- 导入：每个评测集 `UPLOADING → IMPORTING → READY`；聚合出任务状态。
- 外部写入三态：发送前失败（RequestNotSent）撤销意图可重试；明确 4xx 拒绝 → 评测集 FAILED；结果不明 → 保留阶段 + ErrorCode 等待对账，只有显式重试才清过期意图。
- 读驱动推进：`GetOptimizationTask` 在到期时推进一次导入（每任务 30s 节流，缓存上限 1024），避免 Agent 停止轮询后任务不收敛。

### 4.6 重新发起 = 原地重置

- `ResetOptimizationTask(ClientToken)`：仅 FAILED / CANCELLED 可重置；原任务 ID 不变，旧轮次归档隐藏，`attempt_no` + 1，回到 `PENDING_GENERATION`。
- 表结构：任务表加 `attempt_no`；评测集回执表唯一键改为 `(optimization_task_id, attempt_no, dataset_key)`；新增轮次历史表。
- `GetOptimizationTask` 返回 `AttemptNo`；旧轮次仍可反查归属。

### 4.7 任务历史

- `ListOptimizationTasks` 筛选：Keyword、Statuses（生成状态）、CreatedAfter / CreatedBefore（RFC3339 闭区间）、OverallStatuses（未发起优化按生成状态，已发起按绑定工作流实例状态；与 Statuses 取交集）。
- 摘要字段：DatasetName、CreatedBy、QuestionTitle、WorkflowName、WorkflowOptimizationStatus、WorkflowOptimizationDisplayStage、WorkflowOptimizationResult、OptimizationId、ErrorMessage 等。
- `DeleteOptimizationTask` 软删任务历史，详情与子表保留。

## 5. 阶段三：工作流优化（四阶段）

- 阶段：`baseline-evaluation → analyze-report → optimize-candidate → evaluate-candidate`；全部 succeeded / skipped 后 CurrentStage = `COMPLETED`。
- 节点 key：`baseline_node` / `analyze_node` / `optimize_node` / `evaluate_node`。
- 实例状态：pending / running / awaiting_user / succeeded / failed / cancelled。
- 结果：`FINAL_REPORT` / `NO_CHANGES` / `COMPLETED_WITHOUT_REPORT`。
- 接口：
  - `StartWorkflowOptimization`：ProductId、ClientToken、WorkflowTemplateId、EvaluationSetId、EvaluationSetVersionId、WorkspaceId、EvaluatorIds / VersionIds、CaseTimeoutSeconds、OptimizationTaskId → CandidateWorkflowId、ConversationId、WorkflowInstanceId、OptimizationId。
  - `GetWorkflowOptimization(OptimizationId)`：CurrentStage、Status、Nodes、Artifacts、BaselineEvaluationTaskId / RunId、BaselineReportUrl、FinalReportUrl、BenchmarkId / VersionId。
  - `ApplyWorkflowOptimizationPatch`：产品管理员把最终报告里选定的 RFC 6902 操作应用到源工作流模板（校验报告来源、操作顺序、冻结定义、拓扑版本）。
  - `AdoptWorkflowOptimization`：采纳候选为新流程（见阶段五）。
- 约束：一个评测优化任务只对应一次工作流优化；源工作流只读，优化只作用于独立候选工作流；候选保留不自动回收。

**图 2：工作流优化四阶段与页面五步**

```mermaid
flowchart TB
  subgraph PAGE["页面五步"]
    direction LR
    P1["setup<br/>评测集设置"] --> P2["process<br/>评测过程"] --> P3["suggestions<br/>评测与优化建议"] --> P4["replay<br/>回放与采纳"] --> P5["merged<br/>合入结果"]
  end
  subgraph STAGE["后端阶段"]
    direction LR
    S1["baseline-evaluation<br/>基线评测"] --> S2["analyze-report<br/>诊断报告"] --> S3["optimize-candidate<br/>优化候选"] --> S4["evaluate-candidate<br/>候选复评"] --> S5["COMPLETED<br/>最终报告"]
  end
  P1 -->|"READY 后发起"| S1
  P2 --- S1
  P3 --- S2
  P3 --- S3
  P4 --- S4
  P4 --- S5
  P5 --- S5
```

### 诊断师 / 优化师边界

- 诊断师读完整来源，产出完整报告（schema_version 2：evaluation_task_ids、summary、findings、unlocated、external_issues）；findings 每项含 symptom / root_cause / evidence / change / expected_effect / acceptance。
- 平台从每条 finding 构造独立请求 `{id, change, expected_effect, acceptance}`，change 只描述行为缺口与修复目标，不给具体改法。
- 优化师只看候选、独立请求和必要编辑上下文，不拿源定义、完整报告、证据、轨迹、基线。
- 优化师通过 `SubmitWorkflowEditProposal` 提交类型化 `WorkflowEditOperation`；稳定 node_key、字段掩码、最终定义校验由平台落实。

## 6. 阶段四：报告与对比

- 报告由后端生成（不是 Agent 写）：基线报告在基线评测后，最终报告在分析、优化、复评后。
- `ReportDocument`（schema_version 1）：
  - `workflow`{id, version}
  - `evaluation`{task_id, experiment_id, run_id, status, benchmark_id, benchmark_version_id, workspace_id, evaluators[], started_at, finished_at, summary{completeness, scored_cases, unscorable_cases, average_duration_ms}}
  - `scores`{overall, metrics[]}
  - `usage`{duration_ms{total, average}, tokens{input, output, total}}
  - `cases`[]（case_id、task_key、status、error、scoring_status、duration_ms、metrics、tokens、trace_id、evidence_files）
  - `analysis`{summary, findings[], external_issues[], unlocated[]}
  - `comparison`{baseline_evaluation_task_id, baseline_failed_cases[], metrics[{key, aggregation, baseline, candidate, delta}]}
  - `workflow_changes`{source, candidate, patch}
- 可比性 `ReportsComparable`：两边都可用（非 results_pending、有 evaluation_task_id / experiment_id / run_id、cases 数量 = case_count 且 item_key 唯一）、同 benchmark ID + 版本、同 case 数、同 case 集合；用例是否成功不参与判断。
- comparison 只列差异（delta），不判断好坏。
- `workflow_changes.patch` 是源定义到候选定义的 RFC 6902 JSON Patch。
- `gate_pass_rate`：按评测全部 Case 关联需求任务的工作流节点合计，一次通过节点数 / 节点总数，口径与 `GetTaskGateFirstPassRate` 一致；任一 Case 找不到需求任务或无实例节点时不写该指标；最终报告对比带出前后差值。
- 未取到的值为 null，不估算。

**图 3：报告生成与可比性校验**

```mermaid
flowchart TD
  B["基线评测结果"] --> G["后端组装 ReportDocument"]
  C["候选复评结果"] --> G
  G --> C1{"两边报告都可用？"}
  C1 -->|"否"| NA["不生成 comparison<br/>保留原始报告"]
  C1 -->|"是"| C2{"同 benchmark ID + 版本？"}
  C2 -->|"否"| NA
  C2 -->|"是"| C3{"case 数相同、case 集合一致？"}
  C3 -->|"否"| NA
  C3 -->|"是"| CMP["生成 comparison<br/>只列 baseline / candidate / delta"]
  CMP --> OUT["最终报告<br/>可取时附 gate_pass_rate"]
```

## 7. 阶段五：采纳

- `AdoptWorkflowOptimization(ProductId, OptimizationTaskId, Name)`：
  1. 校验产品管理员、产品未归档；
  2. 任务已发起优化且候选存在；
  3. 最终报告存在、`evaluation.status = SUCCEEDED`、`workflow_changes` 非空；
  4. 事务内锁任务行 → 锁候选工作流 → 候选改名、来源 `eval` → `custom` → 记录 `adopted_workflow_id`。
- 幂等：重复调用返回已采纳工作流，不改名、不 409。
- `GetOptimizationTask` 返回 `AdoptedWorkflowId`；结果页跳新工作流。
- 未采纳候选保留（12-21 起不再自动回收）。

**图 4：采纳事务与幂等返回**

```mermaid
sequenceDiagram
  autonumber
  participant U as 用户
  participant API as 后端
  participant DB as 任务与工作流存储
  U->>API: AdoptWorkflowOptimization(任务, 名称)
  API->>API: 校验管理员、产品、候选和最终报告
  API->>DB: 锁任务行
  API->>DB: 锁候选工作流
  alt 已经采纳
    DB-->>API: 返回已采纳工作流
    API-->>U: 幂等返回同一结果
  else 首次采纳
    API->>DB: 候选改名；eval → custom；写 adopted_workflow_id
    API-->>U: 返回新工作流
  end
```

## 8. 状态与字段速查

| 对象 | 状态 / 字段 |
|---|---|
| 评测优化任务 | PENDING_GENERATION / GENERATING / UPLOADING / IMPORTING / READY / FAILED / CANCELLED |
| 评测集（Benchmark） | UPLOADING / IMPORTING / READY / FAILED（+ ErrorCode / DatasetName） |
| 工作流优化阶段 | baseline-evaluation / analyze-report / optimize-candidate / evaluate-candidate / COMPLETED |
| 工作流实例 | pending / running / awaiting_user / succeeded / failed / cancelled |
| 优化结果 | FINAL_REPORT / NO_CHANGES / COMPLETED_WITHOUT_REPORT |
| 门禁评估（节点） | 1 Queued / 2 Running / 3 Completed / 4 Failed / 5 TimedOut / 6 CancelRequested / 7 Cancelled |
| 页面五步 | setup（评测集设置）→ process（评测过程）→ suggestions（评测与优化建议）→ replay（回放与采纳）→ merged（合入结果） |

## 9. 数据表（评测优化）

| 表 | 用途 |
|---|---|
| 优化任务表 | 优化任务（状态、目标、工作区、优化 ID、采纳工作流 ID、attempt_no） |
| 题目快照表 | 冻结题目快照 |
| 评测集回执表 | 评测集（Benchmark）导入回执 |
| 轮次历史表 | 轮次历史（旧轮次指针与隐藏标记） |
| 问题池表 | 问题池 |
| 离线评测相关表 | 任务、Case、数据集、评估器与集合版本等 |

## 10. 接口清单（评测优化相关）

| 分类 | Action |
|---|---|
| 问题池（离线评测 / 工作流优化） | ListOptimizationQuestions、UpsertOptimizationQuestion、IgnoreOptimizationQuestions、DeleteOptimizationQuestions |
| 优化任务（离线评测 / 工作流优化） | CreateOptimizationTask、GetOptimizationTask、StartOptimizationTaskGeneration、SubmitOptimizationTaskArtifact、CheckOptimizationTaskImport、ListOptimizationTasks、DeleteOptimizationTask、ResetOptimizationTask |
| 工作流优化（产品管理 / 流程优化） | StartWorkflowOptimization、GetWorkflowOptimization、ApplyWorkflowOptimizationPatch、AdoptWorkflowOptimization |
| 门禁统计（任务管理） | GetTaskGateFirstPassRate |

## 11. 卡点、难点与解决方案（面试版）

> 面试里最容易被追问的不是「链路是什么」，而是「哪里难、你怎么解决、怎么证明它真的解决了」。下面按「现象 → 根因 → 方案 → 取舍 → 怎么验证」整理，最后给真实踩坑、未闭环项和追问速答。

### 11.1 六个硬问题

| 卡点 | 现象 / 根因 | 解决方案 | 取舍 / 边界 |
|---|---|---|---|
| 外部写入结果不明 | 上传 / 导入超时后不知道资源有没有创建；直接重试可能重复创建，直接失败会误杀成功导入 | 三态处理：发送前失败撤销意图可重试；明确 4xx 进 FAILED；超时 / 网络错误保留阶段和意图，写 deadline 等待对账，过期后只有显式 retry=true 才清意图 | 不自动重试；对账和重试由明确状态驱动 |
| 任务不收敛 | 生成 Agent 不一定会继续轮询导入接口，任务可能停在 UPLOADING / IMPORTING | `GetOptimizationTask` 到期推进一次导入（每任务 30s 节流，缓存上限 1024）；用任务自己的账号和操作人身份 | 读接口有受控副作用，但幂等、节流、不继承调用方身份 |
| 重新发起裂历史 | 新建任务会跳转、历史裂成两条、旧轮次数据归属乱 | 原地重置：任务 ID 不变，旧轮次归档隐藏，`attempt_no` + 1，唯一键改为 `(optimization_task_id, attempt_no, dataset_key)`，新增轮次历史表 | 仅 FAILED / CANCELLED 可重置；旧轮次仍可反查 |
| 报告不可比 | 基线 / 候选 benchmark、版本、case 集合不一致，或报告缺 task / experiment / run | `ReportsComparable` 校验报告可用、同 benchmark + 版本、同 case 数与 case 集合；不可比不生成 comparison，只保留原始报告 | 用例是否成功不参与判断；comparison 只列 delta，不判好坏；缺值写 null |
| 门禁通过率虚高 | 只算有门禁记录的节点，跳过没跑门禁的节点，比例可能到 100% | 分母用当前工作流实例全部节点（含无门禁记录节点）；分子是首次判定 passed 的节点；同一节点多次评估取 id 升序第一条 | 人工 / 系统 / 条件分支跳过的节点都算未通过；无节点时省略比例 |
| 采纳并发 / 重复点击 | 重复采纳、并发采纳、改名冲突、写回 ID 不一致 | 事务内锁任务行 → 锁候选工作流 → 改名、eval→custom、写 `adopted_workflow_id`；重复调用幂等返回同一工作流 | 源工作流只读；候选保留不自动回收；采纳不自动启动 |

### 11.2 外部写入三态：为什么不直接重试

- 上传评测包、导入 Benchmark 都是外部副作用。调用超时的时候，本地拿不到「对方到底建没建」的确定答案。
- 三种结果分开处理：
  - **发送前失败（RequestNotSent）**：请求根本没出去，撤销 `UploadStarted` / `ImportStarted` 意图，可以重试。
  - **明确 4xx（非 408 / 429）**：平台明确拒绝，评测集 `FAILED`，记录 `ErrorCode`，重试也不会变好。
  - **超时 / 网络错误**：结果不明。保留原阶段和已知资源，写 `WriteDeadlineMillis` 和 `ErrorCode`，等待对账；有效期内不重试，过期后只有显式 `retry=true` 才清过期意图重新上传，不自动重建。
- 为什么这么做：自动重试可能重复创建评测集 / 导入任务；直接失败又会把已经成功的导入判死。把「不知道」当成一个明确状态，用对账收敛。
- 怎么验证：对账确认成功 → 推进下一阶段；确认失败 → `FAILED`；仍不明 → 继续保留。

### 11.3 读接口推进导入：任务怎么收敛

- 正常路径是生成 Agent 提交产物后继续调 `CheckOptimizationTaskImport` 轮询导入状态。但不能假设 Agent 一定会调：模型可能停、进程可能断、用户可能关页面。
- `GetOptimizationTask` 在任务非终态且到期时推进一次导入；每个任务 30s 节流，缓存上限 1024；推进时使用任务自己的账号和操作人身份，不继承调用方身份。
- 这样前端轮询也能让任务收敛，不需要额外后台扫描任务；读接口的副作用是幂等的状态推进，不是业务写入。
- 面试追问「为什么读接口会写数据」：回答这是读驱动推进（read-driven reconciliation），有节流、有上限、身份隔离，目标是让状态机收敛。

### 11.4 原地重置：为什么不是新建任务

- 失败 / 取消后重新发起，如果新建任务：任务历史裂成两条、前端要跳转、旧轮次和题目 / 评测集的关系难对。
- 方案：`ResetOptimizationTask` 在原任务 ID 上重置：仅 `FAILED` / `CANCELLED` 可重置；旧轮次归档隐藏；`attempt_no` + 1；回到 `PENDING_GENERATION`。
- 表结构配套：任务表加 `attempt_no`；评测集回执唯一键改为 `(optimization_task_id, attempt_no, dataset_key)`；新增轮次历史表；`GetOptimizationTask` 返回 `AttemptNo`；旧轮次仍可反查归属。
- 取舍：唯一键变复杂，但任务历史不裂、前端不跳转、并发不会串轮次。

### 11.5 报告可比性与门禁通过率

- 报告由后端生成（不是 Agent 写），字段固定：`workflow` / `evaluation` / `scores` / `usage` / `cases` / `analysis` / `comparison` / `workflow_changes`；拿不到的值写 `null`，不估算。
- 可比性 `ReportsComparable`：两边都可用（非 `results_pending`、有 `evaluation_task_id` / `experiment_id` / `run_id`、`cases` 数量 = `case_count` 且 `item_key` 唯一）；同 benchmark ID + 版本；case 数相同；case 集合相同。用例是否成功不参与判断——基线有失败用例正是优化要解决的。
- `comparison` 只列 `baseline` / `candidate` / `delta`，不判断好坏；指标方向、阈值、业务容忍度没定之前，后端不替用户下结论。
- `gate_pass_rate`：按评测全部 Case 关联需求任务的工作流节点合计，一次通过节点数 / 节点总数，口径与 `GetTaskGateFirstPassRate` 一致；任一 Case 找不到需求任务或没有实例节点时不写该指标。
- 为什么分母是全部实例节点：只算有门禁记录的节点会虚高，没跑门禁的节点被排除后比例可能到 100%；人工 / 系统 / 条件分支跳过的节点都算未通过。
- 边界：有实例节点但无门禁记录 → 0 / false / `Nodes=[]`；实例无节点或不存在 → 省略比例与布尔值；尚无明确判定 → 计入分母、不算通过、Verdict 省略；任务未绑定工作流实例 → 空结构不是请求失败。

### 11.6 采纳：锁顺序与幂等

- `AdoptWorkflowOptimization(ProductId, OptimizationTaskId, Name)`：
  1. 校验产品管理员、产品未归档；
  2. 任务已发起优化且候选存在；
  3. 最终报告存在、`evaluation.status = SUCCEEDED`、`workflow_changes` 非空；
  4. 事务内锁任务行 → 锁候选工作流 → 候选改名、来源 `eval` → `custom` → 记录 `adopted_workflow_id`。
- 幂等：重复调用返回已采纳工作流，不改名、不 409；并发采纳用任务行锁 + 条件更新收敛。
- 为什么锁顺序固定：任务行先于候选工作流，和重置 / 导入回执的锁顺序一致，避免交叉加锁死锁。
- 采纳后候选变成用户可见的 custom 流程，默认名「原名（副本）」；源工作流只读，候选保留不自动回收，采纳不自动启动。

### 11.7 真实踩坑与失败样例

| 类别 | 现象 | 处理 / 结论 |
|---|---|---|
| 生成失败 | 评分契约缺逐项评分路径、误用 scenario 豁免、目录结构问题、409「generation input is already frozen」 | 这些应该在生成侧就拦住；后端只消费通过契约校验的 bundle |
| 评测运行失败 | `task evaluation data plane is not configured`（trace 有记录但页面 0 个已评分）、轨迹聚合不稳定（找不到评测平台轨迹、指定 turn 缺 runtime session） | 按阶段拆验收；不以 HTTP 200 或生成自检当验收 |
| 环境问题 | 沙箱快照上限 64MiB → 500M；Benchmark 固定预算不允许 CaseTimeoutSeconds 覆盖；ClientToken 冲突；缺仓库上下文；工作流归属报错 | 夜间联调放宽沙箱配额 50→500、单账号 QPS 10→100；接口返回明确错误码 |
| 采纳页面 | 按钮灰显「暂无采纳结果」「报告未提供可采纳的结果编号」 | 没有采纳成功或合入成功证据；不能说采纳闭环 |
| 产品口径 | PRD v2.0（自动检测、克隆灰度、四指标）与一期正本（人工录入、不做独立灰度、采纳保存新流程）并存 | 覆盖关系待产品确认；四指标窗口 / 样本 / 阈值未定义 |

### 11.8 还没闭环的部分

- AgentKit 自动导入失败，无可消费版本与 Case；真实评测优化、模型透传、采纳未验收。
- 评测集生成 / 运行失败样例仍存在（见上表）。
- PRD v2.0 与一期正本的覆盖关系待确认；四指标窗口 / 样本 / 阈值未定义。
- 报告 task_id 与群分享页面任务 ID 不一致，缺平台映射。
- 表述红线：说「主流程跑通、能力已上线」，不说「完整闭环验收」。

### 11.9 面试怎么讲

**30 秒版**

我负责 DeliveryAI 的评测优化系统：把人工录入的问题变成可复跑的评测集，对工作流做基线 / 候选对比，产出优化报告，最后由人决定是否采纳。链路是「问题池 → 优化任务 → 生成评测集 → 导入 AgentKit → 基线评测 → 分析 → 优化候选 → 复评 → 报告 → 采纳」。我主要做后端接口与状态机：问题池、优化任务、评测集导入、报告里的门禁通过率、重新发起、多需求合并、采纳接口。

**2 分钟版**

DeliveryAI 是一个多 Agent 协作的研发交付平台。评测优化系统解决的是「工作流跑完一轮，怎么知道哪里不好、怎么改、改完有没有变好」。

流程分五段。第一段是问题池：人工录入或从需求中心节点反馈、对话里收集问题，状态只有待处理 / 已处理两态，按更新时间倒序。第二段是优化任务：选中 1~100 个问题、指定一个或多个同模板同版本的需求实例，创建时冻结题目、模板版本、仓库上下文；创建只冻结输入，启动才真正让生成 Agent 产出评测集 bundle。第三段是评测集导入：bundle 里有 manifest、validation 和 zip 包，后端校验哈希、覆盖全部冻结问题后，上传 AgentKit 并轮询导入成 Benchmark。第四段是工作流优化：基线评测 → 诊断报告 → 优化候选工作流 → 候选复评，四个阶段在一个工作流实例里跑，最终报告由后端生成，带 comparison、workflow_changes（RFC 6902 patch）和门禁一次通过率。第五段是采纳：人工确认新流程名字，候选流程改名、来源从 eval 改成 custom，并把新流程 ID 写回任务。

工程上我处理了几类硬问题：幂等（ClientToken + 请求摘要）、并发（Revision 乐观锁、任务行锁、候选工作流行锁）、外部写入的未知结果（上传 / 导入意图 + 对账，不盲目重试）、状态机收敛（读驱动推进导入）、重新发起的原地重置（attempt_no + 唯一键调整），以及多需求合并、模型兜底、门禁一次通过率这些增量能力。

**答题顺序**：结论 → 背景 → 实现 → 验证 → 取舍 / 风险。

**高频追问速答**

| 追问 | 一句话回答 |
|---|---|
| 幂等键冲突怎么处理？ | 同 ClientToken 同请求返回原结果；同 token 换请求返回 409。 |
| 为什么用乐观锁 Revision？ | 问题池是人工编辑场景，冲突概率低；Revision 不匹配直接 409，避免覆盖别人的修改。 |
| 为什么用任务行锁？ | 采纳、重置、导入回执都要串行化同一任务的状态变更，锁任务行再动子表。 |
| 外部写入超时怎么办？ | 不盲目重试；保留意图和阶段，写 deadline，等对账或显式重试。 |
| 为什么读接口会写数据？ | `GetOptimizationTask` 的读驱动推进是幂等的状态收敛，按 30s 节流，避免 Agent 不轮询时任务卡住。 |
| 为什么重新发起不新建任务？ | 任务历史不裂、前端不跳转；用 attempt_no 和唯一键区分轮次。 |
| 为什么采纳要二次命名？ | 采纳后候选变成用户可见的 custom 流程，默认名「原名（副本）」，避免和原流程重名。 |
| 门禁通过率为什么不是 100%？ | 分母是全部实例节点，人工 / 系统 / 条件分支跳过的节点都算未通过。 |
| 报告为什么不由 Agent 写？ | 字段稳定、口径可复算、可比性可校验；Agent 只写 analysis 素材。 |
| 怎么判断优化有效？ | 同 benchmark、同 case 集合的基线 vs 候选对比，看 delta 和 gate_pass_rate；是否更优由人判断。 |

**如果重做会改什么**

- 把「问题 → 评测集 → 报告 → 采纳」的验收按阶段拆开（生成、导入 READY、真实评测、报告、回放、采纳分别验收），不要用 HTTP 200 或生成自检当验收。
- 更早定义四指标（人工接管率、门禁通过率、端到端耗时、Token 消耗）的窗口 / 样本 / 阈值，报告直接按它算。
- 评测集生成产物加更严格的契约校验（评分契约缺逐项评分路径、误用 scenario 豁免这类问题应该在生成侧就拦住）。
- 把采纳的 UI 状态从本地缓存挪到服务端字段（当前前端曾用 localStorage 判断已采纳）。

更细的接口、字段和边界见[评测实现细节问答](evaluation-qa.md)。

## 12. 和其他评测实践的关系

其他项目（客服平台、离线评测中心、节点评分器池、E2E 门禁）的做法和横向对照见[其他项目评测经验与实现对照](agent-evaluation-practices.md)。
