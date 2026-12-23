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

**图 1：评测优化端到端链路**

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

## 11. 和其他评测实践的关系

其他项目（客服平台、离线评测中心、节点评分器池、E2E 门禁）的做法和横向对照见[其他项目评测经验与实现对照](agent-evaluation-practices.md)。
