# 评测功能实现细节 · 面试问答

> 用法：先看 [evaluation-flow.md](evaluation-flow.md) 建立全貌，再用这里的问答练细节。回答尽量按「结论 → 为什么 → 例子」组织。素材来自 evaluation-optimization 分支代码、接口契约（thrift）、changelog 与工作沉淀，截至 2026-12-23；与代码冲突时以代码为准。

## 0. 先背两段话

**30 秒版**

我负责 DeliveryAI 的评测优化系统：把人工录入的问题变成可复跑的评测集，对工作流做基线 / 候选对比，产出优化报告，最后由人决定是否采纳。链路是「问题池 → 优化任务 → 生成评测集 → 导入 AgentKit → 基线评测 → 分析 → 优化候选 → 复评 → 报告 → 采纳」。我主要做后端接口与状态机：问题池、优化任务、评测集导入、报告里的门禁通过率、重新发起、多需求合并、采纳接口。

**2 分钟版**

DeliveryAI 是一个多 Agent 协作的研发交付平台。评测优化系统解决的是「工作流跑完一轮，怎么知道哪里不好、怎么改、改完有没有变好」。

流程分五段。第一段是问题池：人工录入或从需求中心节点反馈、对话里收集问题，状态只有待处理 / 已处理两态，按更新时间倒序。第二段是优化任务：选中 1~100 个问题、指定一个或多个同模板同版本的需求实例，创建时冻结题目、模板版本、仓库上下文；创建只冻结输入，启动才真正让生成 Agent 产出评测集 bundle。第三段是评测集导入：bundle 里有 manifest、validation 和 zip 包，后端校验哈希、覆盖全部冻结问题后，上传 AgentKit 并轮询导入成 Benchmark。第四段是工作流优化：基线评测 → 诊断报告 → 优化候选工作流 → 候选复评，四个阶段在一个工作流实例里跑，最终报告由后端生成，带 comparison、workflow_changes（RFC 6902 patch）和门禁一次通过率。第五段是采纳：人工确认新流程名字，候选流程改名、来源从 eval 改成 custom，并把新流程 ID 写回任务。

工程上我处理了几类硬问题：幂等（ClientToken + 请求摘要）、并发（Revision 乐观锁、任务行锁、候选工作流行锁）、外部写入的未知结果（上传 / 导入意图 + 对账，不盲目重试）、状态机收敛（读驱动推进导入）、重新发起的原地重置（attempt_no + 唯一键调整），以及多需求合并、模型兜底、门禁一次通过率这些增量能力。

## 1. 全局与定位

### Q1. 一句话讲清楚你负责的评测系统是什么？

评测优化系统是 DeliveryAI 里的「评测 → 诊断 → 优化 → 复评 → 采纳」闭环：问题池收集问题，优化任务把问题冻成评测集，工作流优化在独立候选工作流上做基线 / 候选对比，后端生成可比较的报告，最后由人决定是否把候选采纳为新流程。

### Q2. 评测相关有哪几套系统？边界是什么？

三套，不要混：

| 系统 | 时机 | 做什么 | 关键区别 |
|---|---|---|---|
| 离线评测（评测中心） | 事后 | 评测集 + 评估器提交成实验，跑分并聚合报告 | 使用内部评测平台 API → 评测执行服务；评测集 / 评估器 / 任务 / 报告 |
| 工作流节点评估（门禁） | 工作流执行中 | 节点级 gate 评估，产出 passed / failed | 在评测沙箱里跑 Agent；是工作流的一部分 |
| 评测优化系统 | 人工发起 | 问题池 → 优化任务 → 工作流优化 → 报告 → 采纳 | 最上层闭环，复用前两套的能力 |

代码上分为节点评估服务、离线评测服务和评测优化服务三套边界。

### Q3. 整个评测优化链路怎么走？用户看到几步？

用户看到五步：评测集设置（setup）→ 评测过程（process）→ 评测与优化建议（suggestions）→ 回放与采纳（replay）→ 合入结果（merged）。

后端对应：任务 `PENDING_GENERATION → GENERATING → UPLOADING → IMPORTING → READY`，然后工作流优化 `baseline-evaluation → analyze-report → optimize-candidate → evaluate-candidate → COMPLETED`，最后采纳写 `adopted_workflow_id`。

### Q4. 为什么评测优化要单独做一套，而不是直接用评测中心？

评测中心回答「这次评测得多少分」，评测优化要回答「哪里不好、怎么改、改完有没有变好、要不要采纳」。它多了三件事：问题池（把反馈变成可冻结的题目）、生成与导入（Agent 生成评测集并自动导入）、工作流优化（基线 / 分析 / 优化 / 复评 / 报告 / 采纳的闭环和状态机）。评测中心是被复用的执行底座，不是同一层。

### Q5. 你在这个系统里具体做了什么？

- 问题池：list / upsert / 忽略恢复 / 删除四个接口；两态收敛、按更新时间倒序、节点来源归属校验、幂等与乐观并发、脱敏。
- 优化任务：创建（冻结输入、多需求合并、幂等）、启动生成、提交产物、导入推进、任务历史筛选、原地重置。
- 评测报告：门禁一次通过率（`gate_pass_rate`）指标与 `GetTaskGateFirstPassRate` 接口。
- 工作流优化采纳：`AdoptWorkflowOptimization`（改名、eval → custom、写回 adopted_workflow_id、幂等）。
- 模型兜底：`ResolveWithFallbackAndDefaultReasoning` 统一模型 / 推理档位回退。

## 2. 问题池

### Q6. 问题池的模型和状态怎么设计？

- 字段：QuestionId、ProductId、Category、Title、Prompt、RubricJson、Enabled、Revision、Source、Status、RequirementId、Stage、Workflow、WorkflowInstanceNodeId、SubmitterId、SubmitterName、TriageState。
- 状态两态：`PENDING` 待处理、`PROCESSED` 已处理；进入优化任务即置为已处理，任务后续失败也不回退。
- 已忽略不是第三种 Status，而是 `TriageState=IGNORED` 派生的有效状态：统计和筛选里归入已处理，列表标签仍显示「已忽略」。
- Counts 返回 Pending、Processed（含已忽略）、Ignored；历史状态字段保留并固定返回 0，避免前端解析失败。

### Q7. 为什么问题池只做人工录入，不做自动检测？

一期范围就是人工录入：不做自动巡检、不做自动检测、不提供周期检测配置接口和配置表。原因是要先把「问题 → 评测集 → 报告 → 采纳」的主链路跑通；自动检测会引入新的来源、调度和误报治理，属于后续能力。历史 `AUTO_DETECTION` 来源只保留读取，新增自动来源返回 400。

### Q8. 问题从需求中心节点反馈进来，怎么保证归属正确？

- 节点反馈通过 `RequirementId`（DA TaskID）+ `WorkflowInstanceNodeId` 关联；服务端校验归属并保存首次来源快照。
- 编辑时来源冲突返回 409；普通成员只能编辑本人反馈；归档产品和已删除条目禁止写入。
- 进入优化任务时，题目的需求会解析到来源工作流实例：多实例合并优化时，题目必须能归属到来源实例集合内，否则拒绝（`ErrTaskQuestionWorkflowMismatch`）；单实例兼容历史问题，解析不到就沿用主实例。

### Q9. 问题池的排序为什么按更新时间倒序？

默认排序从「流程名升序 + 问题 ID 升序」改为「更新时间倒序 + 问题 ID 倒序」，同时间戳按 ID 倒序。编辑、忽略 / 恢复、进入优化任务都会推进更新时间，所以最近有动作的问题排在最上面；没有新增排序参数和前端排序控件，前端仍按流程名分组，跨页可能拆开同一流程。为这个排序加了索引。

### Q10. 问题池的幂等和并发怎么保证？

- 幂等：`ClientToken` + 请求摘要（RequestDigest）走共享回执；同一个 token 换请求返回 409。
- 并发：`Revision` 乐观并发，更新带 `ExpectedRevision`，不匹配返回冲突；服务端不接受旧 revision 覆盖新数据。
- 幂等复用共享事务回执：首次成功写问题 + 回执在同一事务里，重试只读回执。

### Q11. 忽略 / 恢复 / 删除怎么影响统计？

- 忽略 / 恢复是批量接口（`Ignored=true/false`），只改 TriageState；统计里已忽略算已处理。
- 筛选 `PROCESSED` 包含已忽略，`PENDING` 排除已忽略，`IGNORED` 仅已忽略。
- 删除是批量软删（TriageState=DELETED）；已删除条目禁止再写入，不再出现在统计。

### Q12. 问题池的权限和脱敏怎么处理？

- 读：产品成员；写：产品管理员或问题提交人（普通成员只能编辑本人反馈）。
- 脱敏：问题正文、关键词、提交人、共享回执在 SQL / HTTP / 网关观测副本里脱敏，业务内容保留原值。

## 3. 优化任务与评测集生成

### Q13. 创建优化任务时冻结了什么？为什么创建和启动要分开？

创建（`CreateOptimizationTask`）冻结：目标模板与版本、题目快照（Revision、标题、Prompt、Rubric、来源上下文）、工作区、生成配置（请求摘要、输入摘要、模板、模型、镜像）。同时把题目置为 PROCESSED。

创建和启动分开，是为了让「选好题、冻结输入」和「真正调用模型生成」解耦：创建幂等且便宜，可以反复重试；启动才绑定生成对话、组装首轮输入并触发 Agent。两者各自保留幂等键，互不影响。

### Q14. 多需求合并优化怎么做的？

`CreateOptimizationTask` 新增可选 `WorkflowInstanceIds`：要求全部来源实例同产品、同流程模板、同模板版本，并冻结到任务目标里。题目快照补所属需求的工作流实例，生成评测集时按需求实例读取轨迹和材料；多来源实例的仓库上下文合并去重，同仓不同分支或提交直接拒绝。`GetOptimizationTask` 返回 `WorkflowInstanceIds`；旧单实例任务和旧请求保持原字段与幂等摘要兼容。

### Q15. 生成阶段是怎么启动的？后端做了什么？

`StartOptimizationTaskGeneration`：前端只传 ProductId、OptimizationTaskId、ClientToken 和可选覆盖（模板 / 模型 / 推理强度）。后端读取目标实例已冻结的仓库上下文，组装首轮输入并调用生成，在同一幂等回执里绑定生成对话，返回 ConversationId + GenerationWorkflowInstanceId。产品管理员才能调用；缺少仓库上下文返回 400；幂等摘要排除 Top 等传输字段；回执提交成功后立即 Reconcile 推进生成实例，不依赖每分钟恢复扫描。

### Q16. 生成契约 `benchmark-profile/v1` 是什么？

生成 Agent 产出的评测集要满足的契约：`benchmark-profile/v1` 支持 Required 裁判和运行时环境变量绑定，保留原评分协议。裁判失败不回退程序评分、不发布数值分数；纯程序评分用字符串 `None`。生成器复用分阶段模型与凭据，完整流程用已发布的 `loop`，不被外层 Agent 模型覆盖。

### Q17. 模型兜底解决了什么问题？

模板配置会漂移：模型可能还可用，但绑定的推理档位失效，或者模板配置的模型不可用。`ResolveWithFallbackAndDefaultReasoning` 在原有「凭据 / 账号默认模型回退」的基础上，支持「模型可用但推理档位失效时回退到模型默认档位」，离线评测和优化候选共用同一能力并统一 fallback 日志字段。另外把 `builtin:offline-evaluation` 模板模型切到新模型并清理模板绑定的模型凭据，避免模板配置漂移导致功能发不出去。

### Q18. 生成产物 bundle 怎么校验？

`SubmitOptimizationTaskArtifact` 只消费绑定到本任务生成实例的受控 bundle（`entry=manifest.json`）：

- manifest 必须 `complete=true`，任务 ID、输入摘要、镜像引用与摘要都要和冻结输入一致；
- 仓库上下文、材料必须与冻结输入一致；
- 文件列表安全、不重复，manifest.json 与 validation.json 必须存在；
- 每个文件的大小和 SHA256 要匹配，不信任存储元数据里的 checksum；
- 数据集要覆盖全部冻结问题，Case 引用的题目 revision 要一致；
- validation 的数据集 / Case 观测要和生成结果对得上。

任何一项不通过就拒绝，不落库；不会只取「看起来对」的子集。

### Q19. 提交产物后的导入状态机是怎样的？

每个评测集独立走 `UPLOADING → IMPORTING → READY`（或 FAILED）；任务状态取聚合：全部 READY 才 READY，任一 FAILED 就 FAILED，否则取 UPLOADING / IMPORTING。每个评测集记录 BenchmarkId、BenchmarkVersionId、ImportTaskId、DatasetName、ErrorCode。

### Q20. 外部写入「结果不明」怎么处理？

外部写入有三种结果：成功、明确失败、结果不明。

- 发送前失败（RequestNotSent）：撤销本次意图（UploadStarted / ImportStarted 置回 false），可重试。
- 平台明确 4xx 拒绝（非 408 / 429）：评测集 FAILED，带错误码和原因，不靠重试修正。
- 超时 / 网络错误等结果不明：保留原阶段和已知资源，写 `WriteDeadlineMillis` 和 ErrorCode 等待对账；有效期内不重试，过期后只有显式重试（retry=true）才清意图重新上传，不自动重建。

**图 1：外部写入三态**

```mermaid
flowchart TD
  W["提交外部写入"] --> R{"调用结果"}
  R -->|"发送前失败"| N["RequestNotSent<br/>撤销意图，可重试"]
  R -->|"明确 4xx（非 408 / 429）"| F["评测集 FAILED<br/>记录 ErrorCode"]
  R -->|"超时 / 网络错误"| U["结果不明<br/>保留阶段与意图，写 deadline"]
  U --> Q{"对账结果"}
  Q -->|"确认成功"| S["推进到下一阶段"]
  Q -->|"确认失败"| F
  Q -->|"仍不明"| U
  U -->|"显式 retry=true"| N2["清过期意图<br/>重新上传"]
```

### Q21. 为什么 `GetOptimizationTask` 里会推进导入？

生成 Agent 在提交产物后应该轮询 `CheckOptimizationTaskImport`，但不能假设它一定会调。`GetOptimizationTask` 在任务非终态且到期时推进一次导入（每任务 30s 节流，缓存上限 1024），这样前端轮询也能让任务收敛，不需要额外的后台扫描。推进时用任务自己的账号和操作人身份，不继承调用方身份。

### Q22. 「重新发起」为什么是原地重置，而不是新建任务？

失败或取消的任务在原任务 ID 上重置：旧轮次归档隐藏，`attempt_no` + 1，状态回到 `PENDING_GENERATION`。好处是任务历史不裂成两条、前端不用跳转、用户看到的是同一个任务的新一轮。配套改动：任务表加 `attempt_no`；评测集回执唯一键从任务 ID 改成 `(optimization_task_id, attempt_no, dataset_key)`；新增轮次历史表保存旧轮次指针和隐藏标记；`GetOptimizationTask` 返回 `AttemptNo`。

### Q23. 任务历史列表怎么设计筛选？

`ListOptimizationTasks` 支持：Keyword（任务 ID 或状态）、Statuses（生成状态）、CreatedAfter / CreatedBefore（RFC3339 闭区间）、OverallStatuses（整体状态：未发起优化按生成状态，已发起按绑定工作流实例状态；与 Statuses 取交集；非法值返回 400）。摘要只暴露定位、阶段、题目数量和展示字段（DatasetName、CreatedBy、QuestionTitle、WorkflowName、WorkflowOptimizationStatus / DisplayStage / Result），详情仍走 `GetOptimizationTask`。

## 4. 工作流优化与报告

### Q24. 工作流优化的四个阶段是什么？状态怎么推进？

`baseline-evaluation`（基线评测）→ `analyze-report`（诊断报告）→ `optimize-candidate`（优化候选）→ `evaluate-candidate`（候选复评）。按顺序取第一个状态不是 succeeded / skipped 的阶段作为 CurrentStage，全部越过就是 `COMPLETED`。基线评测和候选复评是 system 节点，由 orchestrator 调评测服务、轮询并校验报告，不创建 Agent 会话；分析报告和优化候选是普通 Agent 节点。

### Q25. 诊断师和优化师怎么隔离？

诊断师读完整来源，产出完整报告（schema_version 2：evaluation_task_ids、summary、findings、unlocated、external_issues）；findings 每项有 symptom / root_cause / evidence / change / expected_effect / acceptance。平台从每条 finding 构造独立请求 `{id, change, expected_effect, acceptance}`，change 只描述行为缺口与修复目标，不给具体改法。优化师只看候选、独立请求和必要编辑上下文，不拿源定义、完整报告、证据、轨迹、基线；优化师通过 `SubmitWorkflowEditProposal` 提交类型化 `WorkflowEditOperation`，稳定 node_key、字段掩码和最终定义校验由平台落实。

### Q26. 报告为什么由后端生成，而不是 Agent 写？

报告要可比较、可复算：`ReportDocument` 由后端从评测运行结果组装（workflow、evaluation、scores、usage、cases、analysis、comparison、workflow_changes），analysis 只是引用诊断阶段保存的内容，后端拿不到的值写 null，不估算。Agent 写报告容易变成自由文本，没法保证 comparison 的口径和字段稳定，也没法做可比性校验。

### Q27. 怎么保证基线和候选可比？

`ReportsComparable` 要求：两份报告都可用（非 results_pending、有 evaluation_task_id / experiment_id / run_id、cases 数量 = case_count 且 item_key 唯一）；同一 benchmark ID 和版本；case 数相同；case 集合相同（item_key 集合一致）。用例是否成功不参与判断——基线有失败用例正是优化要解决的，候选要和它在同一组 case 上比。

### Q28. comparison 为什么只给 delta，不判断好坏？

报告只列差异（baseline、candidate、delta），不判断「更优 / 变差」：指标方向、阈值、业务容忍度还没定，后端替用户下结论会误导。是否采纳由人看报告后决定。

### Q29. `workflow_changes.patch` 怎么用？

它是源工作流定义到候选定义的 RFC 6902 JSON Patch，来自最终报告。采纳有两条路径：`ApplyWorkflowOptimizationPatch` 让产品管理员把选中的 patch 操作应用到源工作流模板（校验报告来源、操作顺序、冻结定义、拓扑版本，跳过的数组变更会使后续下标失效并拒绝）；`AdoptWorkflowOptimization` 是当前前端在用的采纳路径（候选改名成新流程）。

### Q30. `gate_pass_rate` 怎么算？

按评测全部 Case 关联需求任务的工作流节点合计：一次通过节点数 / 节点总数，口径与 `GetTaskGateFirstPassRate` 一致。任一 Case 找不到需求任务或需求任务没有实例节点时不写这个指标；最终报告的 comparison 带出优化前后差值。

### Q31. 采纳做了什么？为什么幂等？

`AdoptWorkflowOptimization(ProductId, OptimizationTaskId, Name)`：校验产品管理员、产品未归档、任务已发起优化、候选存在、最终报告存在且 evaluation.status=SUCCEEDED 且有 workflow_changes；事务内锁任务行 → 锁候选工作流 → 候选改名、来源从 eval 改成 custom → 写 `adopted_workflow_id`。重复调用直接返回已采纳的工作流，不改名、不 409；并发采纳用任务行锁 + 条件更新收敛。

## 5. 门禁一次通过率

### Q32. 门禁一次通过率的分子分母是什么？

`GateFirstPassRate = FirstPassNodeCount / GateNodeCount`。分母是当前工作流实例的全部节点（包括没有门禁记录的节点）；分子是首个门禁判定为 passed 的节点数。`FirstPass` 当且仅当实例非空且每个节点首次判定都 passed；`Nodes` 只返回有门禁记录的节点明细。

**图 2：门禁一次通过率的分子分母**

```mermaid
flowchart LR
  ALL["全部实例节点：4 个<br/>N1 首次 passed · N2 首次 failed<br/>N3 无门禁记录 · N4 人工 / 跳过"] --> DEN["分母 = 4"]
  PASS["首次 passed：1 个<br/>N1"] --> NUM["分子 = 1"]
  DEN --> RESULT["GateFirstPassRate = 1 / 4 = 25%<br/>FirstPass = false"]
  NUM --> RESULT
```

### Q33. 为什么要算全部实例节点，而不是只算有门禁记录的节点？

只算有记录的节点会虚高：没跑门禁的节点被排除后，比例可能到 100%。把全部实例节点放进分母后，人工、系统、条件分支跳过的节点都算「没通过」，`FirstPass` 也不会被误判为 true。接口文档明确写了：不能用 `Nodes` 的长度当分母。

### Q34. 同一节点多次评估取哪一次？

按数据库 id 升序取第一条作为「首次门禁」，后续重试即使通过，也不改变首次失败结论。判定读取：v2 读 `protocol_json.check.verdict`（passed / failed）；v1 回退读 `decision`（approve / 旧值 success 记为 passed；hold / ask_user / rollback 记为 failed）。

### Q35. 边界情况有哪些？

- 有实例节点但没有任何门禁记录：`GateFirstPassRate=0`、`FirstPass=false`、`Nodes=[]`。
- 实例无节点或不存在：省略比例与布尔值。
- 尚无明确判定（queued / running 或协议解析失败且无明确决策）：计入分母、不算通过、Verdict 省略。
- 任务尚未绑定工作流实例：返回空结构（只有 TaskID，计数 0，Nodes 空），不是请求失败。
- 错误：TaskID 空白 400；任务不存在或不属于当前产品范围 404；未认证 401 / 403；内部错误 500 / 502。

### Q36. 这个接口为什么是只读、可重试的？

它只查工作流节点评估记录和当前工作流实例节点，不触发门禁评估、不修改任务 / 工作流 / 评估记录；工作流执行中结果会随评估推进变化，页面按需刷新即可。调用方每拿到一个 TaskID 调一次，当前不支持批量。

## 6. 取舍与开放题

### Q37. 为什么评测集用 Harbor 规范的 zip？

评测集要能被 AgentKit 评测中心原生消费，zip 包 + manifest + validation 是可移交、可校验的格式；manifest 里带任务 ID、输入摘要、镜像引用、仓库上下文、数据集与 Case、文件哈希，后端可以逐项对账，不信任存储元数据。生成侧先用 Skill 的验收脚本检查，导入时平台再终检。

### Q38. 为什么要冻结评测集版本？

评测集是可比较的基准：不冻结的话，生成器一改，基线和候选就不在同一组 Case 上，comparison 没意义。冻结包括题目 revision、benchmark ID + 版本、case 集合、输入摘要、仓库上下文；`ReportsComparable` 会校验这些。

### Q39. 怎么防止评测作弊 / 刷分？

- 报告由后端生成，Agent 不写分数；未取到的值写 null，不估算。
- 评测集覆盖全部冻结问题，Case 引用题目 revision 一致，哈希校验包内容。
- 可比性校验：同 benchmark、同 case 集合才能对比。
- 评测证据优先读原始产物（代码、diff、测试输出、轨迹），不把自报 PASS 当证据（来自平台评分器池的 evidence policy：状态、链接元数据不能当交付内容）。
- 离线评测只是门槛，不能替代线上业务指标。

### Q40. 小样本评测能说明什么？

单个 Case 的 reward 0→0 只能说明这一轮没有观察到变化，不能证明质量提升（12-13 的报告样例就是这样：scored_cases=1、reward Mean=0、delta=0）。小样本适合验证链路是否跑通；要判断效果，需要足够覆盖的 Case 集、配对比较（同 Case 基线 vs 候选）和阈值约定。四指标的窗口、样本、更优 / 变差阈值是待产品确认的开放项。

### Q41. 如果重做，你会改什么？

- 把「问题 → 评测集 → 报告 → 采纳」的验收按阶段拆开（生成、导入 READY、真实评测、报告、回放、采纳分别验收），不要用 HTTP 200 或生成自检当验收。
- 更早定义四指标（人工接管率、门禁通过率、端到端耗时、Token 消耗）的窗口 / 样本 / 阈值，报告直接按它算。
- 评测集生成产物加更严格的契约校验（评分契约缺逐项评分路径、误用 scenario 豁免这类问题应该在生成侧就拦住）。
- 把采纳的 UI 状态从本地缓存挪到服务端字段（当前前端曾用 localStorage 判断已采纳）。

### Q42. 还缺什么（未闭环）？

- 部分评测导入与真实模型链路仍在验收中；完整业务链未闭环。
- 生成失败样例：评分契约缺逐项评分路径、误用 scenario 豁免、目录结构问题、409「generation input is already frozen」。
- 评测运行失败样例：`task evaluation data plane is not configured`、轨迹聚合不稳定。
- 环境问题：沙箱快照上限（64MiB → 500M）、Benchmark 固定预算不允许 CaseTimeoutSeconds 覆盖、ClientToken 冲突。
- PRD v2.0（自动检测、克隆灰度、四指标）与一期正本（人工录入、不做独立灰度、采纳保存新流程）的覆盖关系待产品确认。

### Q43. 评测体系怎么和业务指标对齐？（开放）

- 评测指标要跟业务指标对齐，避免离线「高分低能」；离线评测、预演环境和真实线上流量各有覆盖边界，最终以业务指标和线上表现为准。
- 评测集要覆盖正例、反例、边界和风险场景，并随知识、策略和模型变化持续更新。
- 行业做法（来自智能客服实践整理）：探索期先做安全评测守住底线；增长期做对话类 Agent 效果评测，抓手是 UserAgent 多轮对话预演、1:1 工程环境复刻、裁判模型元评估（校准位置偏好、自我偏好、长度偏好，温度设为 0 提升稳定性）；爆发期强调评测框架、方法论和工程链路复用。
- 离线评测用于快速迭代和拦截负向实验，不能替代线上验收。

### Q44. 行业里评测 Agent 还有哪些常见做法？（开放）

- LLM-as-a-Judge：pointwise 打分 vs pairwise 比较；用参考答案 / rubric；控制位置偏差、长度偏差、自我偏好偏差；裁判模型本身要做元评估。
- 执行型评测：跑代码、跑测试、看执行结果（pass@k、execution-based），不只看文本。
- 轨迹评测：看工具调用序列、是否走错路、是否引用证据，不只看最终答案。
- 回归评测：固定 Case 集 + 版本冻结 + 基线对比 + 门禁（shadow → blocking 分阶段放开）。
- 人机结合：人工抽检 + 自动评测；按场景分层（安全、功能、体验、成本）。
- 评测数据来源：线上反馈（问题池）、人工标注、合成数据、历史失败 Case。

更完整的项目对照、公开实践和图示见[其他项目评测经验与实现对照](agent-evaluation-practices.md)。

## 7. 面试追问速答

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

## 8. 数字与事实速查

| 项 | 值 |
|---|---|
| 评测优化任务状态 | 7 个：PENDING_GENERATION / GENERATING / UPLOADING / IMPORTING / READY / FAILED / CANCELLED |
| 工作流优化阶段 | 4 个：baseline-evaluation / analyze-report / optimize-candidate / evaluate-candidate |
| 优化结果 | FINAL_REPORT / NO_CHANGES / COMPLETED_WITHOUT_REPORT |
| 问题池状态 | 2 态：PENDING / PROCESSED；TriageState：ACTIVE / IGNORED / DELETED |
| 优化任务题目上限 | 1 ~ 100 个；多实例上限 100 |
| 门禁通过率 | GateFirstPassRate = FirstPassNodeCount / GateNodeCount；GetTaskGateFirstPassRate@2026-12-16 |
| 报告 schema | ReportDocument schema_version = 1；诊断报告 schema_version = 2 |
| 评测集格式 | Harbor 规范 zip（manifest.json + validation.json + dataset zip） |
| 12 月后端变更 | 10+ 个（12-12 打通任务链路 → 12-23 报告补门禁通过率） |
| 问题池后端验收 | 12-03 管理员接口 82 请求 / 144 断言通过（仅后端 DEV 管理员接口） |
| 夜间联调 | 12-22 ~ 12-23：沙箱配额 50→500、单账号 QPS 10→100 |
