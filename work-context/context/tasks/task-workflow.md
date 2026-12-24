---
task: 任务系统节点与工作流集成三类问题（孤儿待办、节点回滚、流程名同步）
category: CLI / Daemon
status: 待验收（截至 2026-08-05，三处修复本地 / 测试通过，MR 合入与测试环境冒烟未闭环）
period: 2026-07 ~ 2026-08
owners: [本人]
---

# 任务系统节点与工作流集成三类问题

## 一句话结论

三件事都指向同一个薄弱点：工作流节点跟任务系统侧的「人」和「拓扑」没对齐。① 拓扑重建硬删节点时漏清 `input_required` 交互，留下孤儿待办，管理员一直看到已失效卡片；② 节点被 LLM 误判成 `succeeded` 后没有撤销手段，只能改代码放宽回滚准入；③ 任务系统侧改了流程名，平台侧只比节点 diff，认不出「只改名」，同步按钮永远提示无变更。修法分别是兜底扫全量节点、放宽回滚准入到 `awaiting_user`、把流程名纳入 diff。

## 目标与范围

- 目标：三处都能给出可复现的验证证据，并留下不依赖人工记忆的长期防御（巡检 SQL、准入矩阵、幂等判定）。
- 范围：API 服务工作流领域、应用服务、工作项同步与查询层；Web 端节点回滚状态与流程管理页同步弹窗。
- 非目标：不改任务系统模板编辑能力；不修 LLM 对节点成败的判定逻辑（另立需求）；不做并发压测与鉴权网关层。

## 关键决策（按时间）

| 决策 | 内容 | 依据 |
|---|---|---|
| 2026-07-30 孤儿待办按三层防御修 | 不止修拓扑同步的竞态：owner 同步去掉早返回并兜底扫全量非终态节点、resume 增加全量兜底、查询层加节点有效性 LEFT JOIN | 单修 L1 挡不住已存在的脏数据，查询层是最后一道 |
| 2026-07-30 查询层直接判节点存在性 | `waitingMe` 子查询 LEFT JOIN 节点表，该表是硬删除表，找不到行即视为已删 | 非节点绑定的 interaction 保持原行为 |
| 2026-08-04 回滚准入放宽 | 源节点从「必须 `running`」放宽到「`running` 或 `awaiting_user`」，属于救急方案 | 被误判成功的节点需要撤销手段；判定根因另立项 |
| 2026-08-04 拒绝语义一条不改 | `succeeded/failed/cancelled/rolled_back/pending/ready` 六种源状态仍全部拒绝，非负责人 / 空反馈 / 非祖先 / 未成功过的目标全部拦截 | 放宽只给活跃态，不放开任何原本该拒的路径 |
| 2026-08-05 流程名纳入 diff | 后端 `PreviewWorkflowDiff` 新增 `WorkflowNameChanged` / `CurrentWorkflowName` / `IncomingWorkflowName`，前端 `nameChange` 参与 `hasSyncChange()` 判定 | 只比节点 / 连线时，「仅改名」被判无变更 |
| 2026-08-05 名称按原始值处理 | 首尾空格差异算变更并保留原值，不静默 trim；空名视为校验失败 | 需与产品确认语义，暂按原值实现 |

## 当前状态

**孤儿 Interaction（截至 2026-07-30）**

- 根因链已用测试环境真实数据证实：拓扑同步事务提交后同步调 `Reconcile`，`parkForMissingOwner` 在 `deleteByIDs` 之后创建 interaction，漏清理；之后 owner 映射找不到已删节点，owner 同步与 resume 兜底都跳过它。
- 脏数据：interaction 绑定的节点已硬删，仍有 pending assignee 残留。
- 代码修复三处已提 MR；测试环境脏数据走数据库 DML 工单清理（平台安全规则拦了直连 DML）。**MR 是否合入、DML 工单是否执行，本次未回读。**

**节点回滚（截至 2026-08-04，本地验证通过）**

- 后端 24 用例 + 23 子用例全绿，前端 27 条断言全绿，`tsc --noEmit` 与 biome 通过。
- 覆盖：区间节点回 `Pending`、execution 置 `rolled_back`、pending interaction 取消并投递 `UserInteractionCancelled`、执行锁释放；事务中途注入仓储错误后全部状态回滚。

**流程名同步（截至 2026-08-05，本地全绿）**

- 7 条用例通过，其中一条是脚本机械判 FAIL 后人工核对 console error 判为通过。
- 后端必须重新生成 RPC 代码，否则新字段编译不过。

## 事实锚点

| 对象 | 说明 |
|---|---|
| 测试环境库 | 独立测试库（vregion=boe） |
| 核心表 | 用户交互 / 交互负责人 / 工作流实例节点（硬删除表）/ 任务 / 任务工作项 |
| 案发实例 | 需求 story/[ID]，workflow_instance `workflow-instance-…`，残留 interaction `user-interaction-…`，孤儿节点 `workflow-instance-node-…`，当前活跃节点 `AI-后端技术&测试设计` |
| 回滚验证实例 | 同一条测试环境实例，链路：需求池 → 需求澄清 → Spec设计 → AI-后端技术&测试设计 → AI-后端开发&测试 → AI-联调 → AI-测试 |
| 回滚接口语义 | `SourceNotActive` / `StateConflict` / `InvalidRequest` / `Forbidden` / `TargetNotAncestor` / `TargetNotSucceeded` |
| 流程名同步接口 | `PreviewWorkflowDiff`（新增 `WorkflowNameChanged` / `CurrentWorkflowName` / `IncomingWorkflowName`）、`ApplyWorkflowSync` |
| 流程名测试环境 | 后端 `localhost:6789`（sqlite，`AUTH_ENABLED=false`）、前端 `8080`、入口 `/flow?spaceId=[ID]`；本地流程 `workflow-[ID]` |
| 复跑脚本 | `node run.mjs`（结果 `results.json`，截图 `screenshots/`） |

## 未完成项与下一步

- [ ] 回读这批 MR 的当前状态（孤儿待办 / 回滚前后端 / 流程名同步前后端），确认是否合入；文档只写到「可进入 review 与合并」。
- [ ] 孤儿待办：DML 工单执行后验证管理员的「待我处理」卡片消失，再按测试环境场景回归一次「无负责人 → park → 补负责人 → 拓扑变化」。
- [ ] 孤儿待办：生产执行巡检 SQL（绑定节点已删或已终态但 interaction 仍 pending），评估规模后一并清理。
- [ ] 回滚：测试环境部署后人工冒烟一次，看目标节点自动调度、消息区刷新、回滚反馈注入到 prompt、被回滚节点是否残留 session。
- [ ] 回滚：误判 `succeeded` 的根因（LLM 成败判定）另立需求收敛口径，例如恢复后的元问题不计入任务成败。
- [ ] 流程名同步：与产品对齐 trim 语义，再决定 TC-006 的预期；同步前确认请求打到 `boe_wfname` 泳道后端。
- [ ] 补一个孤儿 interaction 定期巡检任务，长期兜底而不是靠人查。

## 证据索引

| 日期 | 文档 | 用途 |
|---|---|---|
| 2026-07-30 | 任务系统节点负责人补充后管理员待办未清理（孤儿 Interaction） | 根因链、四层防御缺口、三处修复、脏数据 SQL、巡检 SQL |
| 2026-08-04 | 工作流节点回滚（撤销完成）本地验证报告 | 准入矩阵、副作用完整性、前后端用例与未覆盖风险 |
| 2026-08-05 | 任务系统流程名同步修复 — 测试数据与测试用例 | 根因、接口改动、D1–D6 数据、TC 执行结果与截图 |

## 待确认

- **MR 落地状态三处都停在「待合入」**：三份文档都没写 MR 编号，也没写合入结果，本次未回读代码平台，不能当已上线。
- **流程名同步的测试数据与执行记录不一致**：用例表里的设计值与实际执行记录不同，改名场景的覆盖面要打折看。
- **trim 语义未定**：实现按「空格差异算变更、保留原值」，产品是否期望自动 trim 没结论；这直接决定 TC-006 判 PASS 还是 FAIL。
- **孤儿待办的根因表述有两版**：3.1 节说是「interaction 在拓扑同步提交后、owner 同步前创建」的竞态，2.2 节假设表里又说「节点 ID 不一致」。两者指向同一现象但机制不同（时序 vs ID 错位），回读代码前不宜只引一种。
- **流程名同步只看本地**：后端 sqlite、`AUTH_ENABLED=false`、本机预置测试令牌，没有测试环境 / 真实 SSO 环境证据；线上任务系统接口行为是否一致未验。
