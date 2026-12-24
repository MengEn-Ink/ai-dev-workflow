---
task: DeliveryAI 评测优化系统（问题池 / 评测集 / 优化报告 / 采纳）
category: CLI / Daemon
status: 进行中（截至 2026-12-23：问题池、优化任务、报告与回放已跑通；真实评测与采纳未闭环）
period: 2026-11 ~ 2026-12
owners: [本人]
---

# DeliveryAI 评测优化系统（问题池 / 评测集 / 优化报告 / 采纳）

## 一句话结论

评测优化是一条「问题池 → 优化任务 → 评测集生成与导入 → 基线 / 最终评测报告 → 回放对比 → 人工采纳」的闭环。截至 2026-12-23，问题池、创建 / 启动、生成校验与上传、任务历史筛选、门禁一次通过率、重新发起、多需求合并、模型兜底、工作流采纳接口都已上线；但真实链路仍卡在 AgentKit 自动导入（无可消费版本与 Case）、模型透传和采纳验收上，完整业务链没有闭环。

## 目标与范围

- 目标：把人工录入的问题变成可复跑的评测集，对工作流做基线 / 候选对比，产出优化报告与 patch，最后由人决定是否采纳；采纳克隆新流程、保留原流程、不自动启动。
- 范围：`API 服务` 评测域接口（问题池、优化任务、评测集、报告、统计、采纳）与 `Web 端` 对应页面（问题池、优化任务历史、报告与回放、采纳）。
- 非目标：一期不做自动巡检 / 自动检测，不做独立灰度；问题池不依赖 AgentKit；采纳后的新流程不自动启动。

## 关键决策（按时间）

| 决策 | 内容 | 依据 |
|---|---|---|
| 问题池只做人工录入 | 问题池不依赖 AgentKit，暴露 list / submit / upsert 三个接口 | 12-03 开发对齐 |
| 创建与启动分离 | 创建只冻结输入、不启动生成；启动才触发生成；两者分别保留幂等键 | 需求正本（12-10） |
| 问题池两态 + 按更新时间倒序 | 状态收敛为两态；列表从「流程名升序 + 问题 ID 升序」改为「更新时间倒序 + 问题 ID 倒序」；编辑、忽略 / 恢复、进入优化任务都会推进更新时间 | 12-12 / 12-13 |
| 评测集按 Harbor 规范 | 按 Harbor 规范打 zip 上传，走 AgentKit 原生评测集选择接口 | 12-03 / 需求正本 |
| 一个任务对应一次优化 | StartWorkflowOptimization 带 OptimizationTaskId，返回 OptimizationId；GetOptimizationTask / ListOptimizationTasks 透出 OptimizationId；GetWorkflowOptimization 按 OptimizationId 查阶段和基线 / 最终报告；源工作流只读、候选隔离；同一工作流新一轮用新任务与新 ClientToken | 12-12 接口变更说明 |
| 重新发起 = 原地重置 | 原任务全量重置回初始状态、旧历史隐藏，不新建任务再跳转 | 12-23 变更 |
| 采纳克隆新流程 | 采纳时二级命名（默认原名 +「（副本）」），克隆新流程、保留原流程、不自动启动；候选工作流保留、不自动回收；优化任务新增新工作流 ID 字段并支持结果页跳转 | 12-21 方案 / 代码变更 |
| 模型兜底 | 统一模型兜底解析，模型不可用时切换评测模板 | 12-22 变更 |
| 门禁一次通过率 | 按任务唯一来源需求展示；多来源 / 缺记录 / 读取异常时显示占位符；按节点首次评估判定统计 | 12-16 讨论 / 12-22 接口 |

## 系统链路

```text
问题池（人工录入 / 需求中心节点反馈 / 对话添加）
  → 优化任务：创建（冻结输入）→ 启动（生成）→ 生成校验 → 自动导入
  → 评测集：Harbor zip → AgentKit 评测中心（Benchmark / Run）
  → 评测报告：基线 / 最终报告（scores、usage、cases、analysis、comparison、workflow_changes）
  → 回放对比 → 人工采纳（克隆新流程）
```

### 状态机（代码口径）

- 优化任务：`PENDING_GENERATION → GENERATING → UPLOADING → IMPORTING → READY`；任一阶段明确失败进 `FAILED`，取消进 `CANCELLED`；结果不明保留原阶段等待对账。
- 工作流优化阶段：`baseline-evaluation → analyze-report → optimize-candidate → evaluate-candidate`，全部通过为 `COMPLETED`；结果 `FINAL_REPORT / NO_CHANGES / COMPLETED_WITHOUT_REPORT`。
- 页面五步：setup（评测集设置）→ process（评测过程）→ suggestions（评测与优化建议）→ replay（回放与采纳）→ merged（合入结果）。
- 全流程细节与问答：[evaluation-flow.md](../../docs/interview/evaluation-flow.md)、[evaluation-qa.md](../../docs/interview/evaluation-qa.md)；其他项目经验对照见[agent-evaluation-practices.md](../../docs/interview/agent-evaluation-practices.md)。

## 实现细节

### 1. 问题池

- 接口：list / submit / upsert；问题保存、列表、节点来源、筛选与计数；忽略 / 恢复、删除、开通字段。
- 来源：需求中心节点反馈、对话添加问题；一期只做人工录入，不做自动巡检。
- 状态：收敛为两态（具体命名与触发映射以接口正本为准）；发起优化任务即视为已处理，已处理不代表评测成功、采纳或全量合入。
- 排序：默认按更新时间倒序、问题 ID 倒序，同时间戳按问题 ID 倒序；编辑、忽略 / 恢复或进入优化任务会推进更新时间；不新增排序参数与前端排序控件。前端仍按流程名分组，跨页可能拆开同一流程。
- 验收：12-03 需求中心节点反馈入池后端测试验收完成（仅限后端管理员接口，不覆盖前端、普通成员、评测集导入与采纳）。

### 2. 优化任务

- 实体：优化任务（OptimizationTask）。
- 生命周期：创建（冻结输入，不启动生成）→ 启动生成 → 生成校验 → 自动导入；创建与启动分别保留幂等键。
- 任务历史：支持筛选（含「过滤评测触发需求」）；任务历史不展示问题修复；多条历史任务会出现重复显示名称（显示问题，不是评测集重名）。
- 重新发起：原地重置原任务回初始状态并隐藏旧历史，不新建任务再跳转。

### 3. 评测集

- 按 Harbor 规范 zip 上传；AgentKit 原生评测集选择接口；评测集接入与反馈入池。
- 同流程多需求合并优化：同一流程下的多个需求合并到一套优化任务，前后端联动。
- 生成器（生成器 Agent）：四层筛选全部通过才导出，不放宽 CV 阈值；生成校验失败停在 FAILED / ImportFailed。
- 导入链路：上传评测包 → 导入评测集 → 读回版本与 Case → Worker 准备 Case 镜像（Precaching）→ 执行评测 → 评分。

### 4. 评测报告

- 基线 / 最终报告；优化前后对比与回放对比；门禁一次通过率（gate_pass_rate）。
- 报告 JSON 结构：`workflow`、`evaluation`（Task / Run）、`scores`、`usage`、`cases`、`analysis`、`comparison`、`workflow_changes`（source / candidate / patch）。
- 12-13 候选报告样例：`evaluation.status=SUCCEEDED`、`completeness=Complete`、`scored_cases=1`、`unscorable_cases=0`、reward Mean=0；comparison 基线 0 / 候选 0 / delta 0（不证明质量提升）；workflow_changes.patch 6 条（添加 start→verify 连线、改名称、修改门禁、增加系统提示词、增加 verify 节点配置和节点）。
- patch 是候选修改材料，不证明实际应用；RFC6902 JSON Patch 与删除校验仍在选型讨论。

### 5. 评测统计（门禁一次通过率）

- 接口：GetTaskGateFirstPassRate，返回 GateFirstPassRate / FirstPass / GateNodeCount / FirstPassNodeCount 及逐节点首次门禁明细。
- 口径：按任务唯一来源需求展示；多来源 / 缺记录 / 读取异常时显示占位符；按节点首次评估判定统计。
- 12-16 讨论：洞察独立卡片 + 节点维度；12-22 任务门禁一次通过率接口；12-23 优化报告补充门禁通过率；前端 12-22 接入门禁一次通过率。

### 6. 工作流优化采纳

- 采纳时弹出二级命名 UI（默认原名 +「（副本）」）；新增修改名称与类型接口。
- 候选工作流保留、不自动回收（12-21 代码变更：优化结束、失败、取消、跳过或无改动收尾都只记录终态，不再删候选）；优化任务新增新工作流 ID 字段，结果页跳转新工作流。
- 采纳后克隆新流程、保留原流程、不自动启动。
- 接口演进：StartWorkflowOptimization 带 OptimizationTaskId → 返回 OptimizationId；GetOptimizationTask / ListOptimizationTasks 透出 OptimizationId；GetWorkflowOptimization 按 OptimizationId 查阶段和基线 / 最终报告；删除旧 ListWorkflowOptimizations 调用。
- 12-13 页面证据：回放完成、最终报告入口与 patch、reward 0→0、采纳按钮灰显「暂无采纳结果」「报告未提供可采纳的结果编号」——没有采纳成功或合入成功证据。

### 7. 模型兜底

- 统一模型兜底解析、评测模板切换（模型不可用时）；12-22 统一模型兜底并切换评测模板，对应测试泳道验收项。

## 当前状态（截至 2026-12-23）

**已上线 / 已跑通**

- 问题池：问题保存 / 列表 / 节点来源 / 筛选计数、忽略恢复 / 删除、开通字段已实现；状态两态、按更新时间倒序已合入集成分支。
- 优化任务：创建 / 启动、生成校验与上传已跑通；任务历史筛选；优化任务原地重置；同流程多需求合并优化。
- 报告与统计：优化报告补充门禁通过率；任务门禁一次通过率接口；统一模型兜底；工作流优化采纳接口。
- 12 月合入 10+ 个后端变更（12-12 打通评测优化任务链路 → 12-23 优化报告补充门禁通过率），以及对应前端变更；12-22 ~ 12-23 夜间联调放宽了沙箱配额与单账号限流，修复路径 / 字段问题。

**未闭环 / 阻塞**

- AgentKit 自动导入失败，无可消费版本与 Case；真实评测优化、模型透传、采纳未验收。
- 生成失败样例：评分契约缺逐项评分路径、误用 scenario 豁免；目录从多层改为直接子目录后仍无导入成功证据；最终提交 409「optimization task generation input is already frozen」。
- 评测运行失败样例：`task evaluation data plane is not configured`（trace 有记录但页面 0 个已评分）；轨迹聚合不稳定（找不到评测平台轨迹、指定 turn 缺 runtime session）。
- 环境问题：沙箱快照超过原上限（后上调）；新 Benchmark 固定任务预算不允许 CaseTimeoutSeconds 覆盖；ClientToken 冲突（EvaluationClientTokenConflict）；缺仓库上下文（target workflow instance has no repository context）；工作流归属报错。
- 采纳页面显示「暂无采纳结果」「报告未提供可采纳的结果编号」，采纳按钮灰显。

**待确认**

- PRD v2.0 与一期需求正本的覆盖关系：PRD 含自动检测、克隆灰度、四指标（人工接管率、门禁通过率、端到端耗时、Token 消耗）；一期正本取消自动检测 / 独立灰度，采纳改为保存新流程不自动启动。两份资料并存，未合并成唯一契约。
- 四指标的统计窗口、样本范围、更优 / 变差阈值未定义。
- 「采纳就是更新工作流」（12-13 聊天）与一期正本「克隆新流程、保留原流程」冲突，需确认是更新源流程还是克隆候选流程。
- 报告 task_id 与群分享页面任务 ID 不一致，缺平台映射。
- 门禁一次通过率：12-16 讨论「洞察独立卡片 + 节点维度，暂不启动开发」，12-22 已有接口——需回读最终口径。

## 事实锚点

| 对象 | 值 |
|---|---|
| 仓库 | `API 服务`（评测域接口）、`Web 端`（问题池 / 优化任务 / 报告回放 / 采纳） |
| 集成分支 | API `evaluation-optimization`；前端 feat 分支（12-12 部署 STG 主干） |
| 核心接口 | CreateOptimizationTask、StartWorkflowOptimization、GetOptimizationTask、ListOptimizationTasks、GetWorkflowOptimization、ListOptimizationQuestions、GetTaskGateFirstPassRate |
| 报告结构 | workflow / evaluation（Task、Run）/ scores / usage / cases / analysis / comparison / workflow_changes（source、candidate、patch） |
| 统计返回 | GateFirstPassRate / FirstPass / GateNodeCount / FirstPassNodeCount + 逐节点首次门禁明细 |
| 评测集格式 | Harbor 规范 zip；导入 AgentKit 评测中心（Benchmark / Run / Case） |
| 生成器 | 生成器 Agent；四层筛选全过才导出；CV 阈值不放宽 |
| 幂等 | 创建与启动分别保留幂等键；同一 Workflow 新一轮使用新任务与新 ClientToken |
| 相关变更 | 12-12 打通评测优化任务链路 / 任务历史筛选 / 问题池两态；12-13 问题池列表按更新时间倒序；12-16 任务列表过滤评测触发需求；12-21 评测题目详情 500 / 同流程多需求合并优化；12-22 工作流优化采纳接口 / 任务门禁一次通过率接口 / 统一模型兜底；12-23 优化任务原地重置 / 优化报告补充门禁通过率 |

## 未完成项与下一步

- [ ] 打通 AgentKit 自动导入：补同 OptimizationTask / Benchmark / Run 的原始响应与 Worker 日志，确认可消费版本与 Case。
- [ ] 完成真实评测优化与回放：同一任务下基线 / 候选报告、对比指标、门禁通过率。
- [ ] 模型透传验收；统一模型兜底的测试泳道验收。
- [ ] 采纳端到端验收：可采纳结果编号、采纳接口、新流程 ID、原流程不被覆盖。
- [ ] 明确 PRD v2.0 与一期正本的覆盖关系，固化四指标窗口 / 样本 / 阈值。
- [ ] 优化任务重新发起（原地重置）测试泳道验收（12-22，需求澄清）。
- [ ] 优化报告门禁通过率测试泳道验收（12-23，设计 & 开发 & 测试）。
- [ ] 补同任务自动导入、Case 预热、真实评分、回放与采纳的原始证据（不以 HTTP 200、生成自检或工作项「完成」替代）。

## 证据索引

| 日期 | 文档 | 用途 |
|---|---|---|
| 2026-12-13 | 工作上下文沉淀（问题池排序 / 报告 / 采纳） | 问题池排序变更、报告 JSON 与 patch、回放与采纳页面、生成失败线索 |
| 2026-12-12 | 工作上下文沉淀（评测任务链路 / 接口演进） | 接口目标、ClientToken 冲突、沙箱配额、Benchmark 预算限制 |
| 2026-12-11 | 工作上下文沉淀 | 报告 JSON 结构提案、RFC6902 patch 讨论、结果校验节点 |
| 2026-12-10 | 工作上下文沉淀 | 评测优化系统需求正本更新、评测按生成 / 导入 / 运行分别验收 |
| 2026-12-09 | 工作上下文沉淀 | Harbor 样例包导入、输入与轨迹未联通 |
| 2026-12-03 | 工作上下文沉淀 | 问题池人工录入、list / submit / upsert、Harbor zip |
| 2026-11-25 | 需求上下文：评测优化系统｜评测集接入与反馈入池 | 评测集上层封装与反馈汇聚 |
| — | 评测优化系统需求正本 / 接口正本 | 问题池接口契约、评测集接入与反馈入池（以最新快照为准） |
| — | Delivery AI 评测改进系统 PRD v2.0 | 四指标、自动检测、克隆灰度（与一期正本待对齐） |

## 待确认

- **PRD 与一期正本谁说了算**：PRD v2.0 含自动检测、克隆灰度与四指标；一期正本明确人工录入、不做独立灰度、采纳保存新流程。两份都在，覆盖关系需产品确认。
- **采纳到底更新还是克隆**：12-13 聊天说「采纳就是更新工作流」，一期正本写「克隆新流程、保留原流程、不自动启动」；页面又显示「暂无采纳结果」，实际接口行为未回读。
- **门禁通过率口径前后不一致**：12-16 说「暂不启动开发」，12-22 已有接口、12-23 报告补充——最终统计口径、展示位置（洞察卡片 / 节点维度）需回读。
- **报告 ID 对不上**：12-13 附件报告 task_id 与群分享页面任务 ID 不同，缺平台映射，不能强行视为同一个。
- **生成器版本与契约**：12-13 的 whl 只做完整性校验，未安装执行；评分契约缺逐项评分路径的问题是否修复无证据。
