# MR 评论问题闭环控制

## 目录

1. [目标与不可妥协条件](#1-目标与不可妥协条件)
2. [一致性快照](#2-一致性快照)
3. [分页完整性](#3-分页完整性)
4. [候选稳定窗口](#4-候选稳定窗口)
5. [执行协议与模式选择](#5-执行协议与模式选择)
6. [单轮撕裂检测](#6-单轮撕裂检测)
7. [评论、Review 与 Checks 判定](#7-评论review-与-checks-判定)
8. [多 MR 组合闭环](#8-多-mr-组合闭环)
9. [闭环凭证与结论](#9-闭环凭证与结论)
10. [重置条件与阻塞处理](#10-重置条件与阻塞处理)
11. [场景测试矩阵](#11-场景测试矩阵)
12. [评审评论复盘与防复发](#12-评审评论复盘与防复发)

## 1. 目标与不可妥协条件

评论闭环要证明的是“最终 head 上不存在任何未解决评论问题”，不是“曾经查到一次 open=0”。只有以下事实在同一稳定版本上同时成立，结论才可为 `CLOSED`：

- 所有评论分页完整读取；
- MR 汇总 open 数、全量评论根 thread open 数、open 查询总数均为 0；
- 不存在任何作者、reviewer、机器人或系统创建的 open thread；
- review 绑定最终 head 且阻断已解除；
- source 已基于最新 target 完成 rebase，merge-base 等于 target head 且 MR 无冲突；
- required checks 绑定最终 head 且完成、无 pending/failed；
- 完整扫描与动作前复核的身份、评论、review 和 checks 水位一致；仓库或用户要求严格模式时完成三循环与观察窗口；
- 多 MR 任务中全部 MR 同时满足上述条件。
- 每条暴露代码、设计、测试或交付缺陷的实质性评审评论已形成防复发记录，并据此反查最终 diff 与邻接代码。

作者通知性 discussion 也必须关闭或删除后才能 `CLOSED`。保留 open 例外会让“评论为 0”失去可验证语义。

## 2. 一致性快照

每次完整扫描生成一份快照，至少包含：

```json
{
  "captured_at": "RFC3339 时间",
  "target_sha": "最新目标分支 SHA",
  "head_sha": "最新源分支 SHA",
  "merge_base_sha": "必须等于 target_sha",
  "has_conflicts": false,
  "mr_version": "MR 版本号或等价字段",
  "mr_updated_at": "MR 更新时间",
  "thread_summary_open": 0,
  "all_query_root_open": 0,
  "open_query_total": 0,
  "open_thread_ids": [],
  "comments_complete": true,
  "comment_count": 0,
  "comment_watermark": "最大评论 ID/更新时间的稳定组合",
  "review_status": "approved",
  "review_commit": "与 head_sha 相同",
  "review_blocking": false,
  "review_watermark": "review ID/更新时间",
  "checks_complete": true,
  "checks_pending": 0,
  "checks_failed": 0,
  "checks_watermark": "check 集合及状态摘要",
  "activity_watermark": "head + MR/comment/review/check 最新活动摘要"
}
```

字段不存在、接口相互矛盾或无法构造稳定水位时，结论为 `BLOCKED`，不得猜测。

## 3. 分页完整性

评论查询必须逐页读取到平台明确返回 `has_more=false`、空页或等价终止标志：

1. 全量评论与 `Status=open` 分别从第一页读取。
2. 每页记录 page/token、返回条数、累计条数和最大 ID/更新时间。
3. 以 thread 根 ID 去重；回复不能当成独立 thread 重复计数。
4. 若分页期间 head、MR version、MR updated_at 或评论水位发生变化，整轮作废并从第一页重查。
5. 平台汇总 `TotalCount` 与分页累计不一致时，整轮作废；连续两轮仍不一致判 `BLOCKED`。
6. 输出过大落盘时读取完整落盘文件，不得只用 stdout 预览。

## 4. 候选稳定窗口

默认 `event` 模式不设固定静默或 sleep。完成修复、描述与 required checks 后进行完整扫描，在制品/部署/关闭等动作前无缓存复核；用前后身份和两次水位一致证明当前候选收敛。复核不是后台持续监听，也不保证之后永远没有新评论。

只有仓库契约、用户明确要求，或已观察到平台迟到事件/缓存不一致需要观察时，才采用 `strict` 模式；记录 `policy_source / reason`，不能仅因仓库大、路径敏感或“更稳妥”自行增加三轮和等待。严格模式沿用以下稳定窗口：

以以下事件的最晚时间作为候选稳定起点：

- 最新 head 产生；
- 最后一个 required check 完成；
- 最后一条评论创建、更新、回复、resolve 或 delete；
- 最后一次 review 状态变化；
- MR 标题或描述最后更新；
- DevX 复测后产生的任何代码、描述或评论活动。

静默判定分两段，缺一不可：

1. **前置静默**：扫描开始时 `now - 起点 >= 60 秒`。平台能提供上述事件的时间戳时直接按时间戳判定，不盲等；时间戳缺失、不可信或与本地时钟偏差超过 60 秒时，才连续盲等 60 秒。
2. **事后观察**：循环 3 完成后，等到 `max(候选稳定起点, 循环 3 开始时间) + 60 秒`，执行一次只读 settle 复核，重读 MR 身份、评论水位、review 与 checks 水位。任一水位前进、出现新 open thread 或 check 漂移，重置起点并回到循环 1。

前置静默证明"进入扫描时已静默"，事后观察证明"扫描完成后 60 秒内没有新事件"；两者都不能由另一个替代，也不能用一次快照代替。

## 5. 执行协议与模式选择

评论读取、回复、resolve、MR 描述更新与 CI 查询优先使用 `bytedcli codebase mr comment list/reply/resolve`、`bytedcli codebase mr status`、`bytedcli codebase mr update`、`bytedcli codebase mr checks mr` 等 CLI 能力；CLI 缺项时用 `bytedcli codebase api` 兜底，浏览器只作为最后兜底并记录原因，禁止用浏览器替代已有 CLI/API 或轮询状态。

### 默认事件复核

1. 批量修复、回复/resolve 和描述更新后冻结候选。fetch 最新 target/source，确认 merge-base 等于 target、无冲突。
2. 完成一次无缓存五路扫描，评论和 checks 分页完整，扫描前后 MR 身份相同；独立接口可并行，分页顺序和前后护栏仍保留。
3. 等待必需任务期间继续独立工作，不为了等满时间再写描述/评论。进入目标动作前重新 fetch 并完成一次无缓存五路复核，不能复制第一次数据；两次身份和水位一致、open 为零、review 无有效阻断、最终 head required checks 通过。
4. JSON 记录 `policy: "event"`、两份 `snapshots` 和选择依据，运行校验器；无固定 60 秒等待或额外 settle。动作前又发生写入或动态漂移时结论失效，仅处理真实变化后重采。

缺少可信字段/分页或接口互相矛盾时不得以快照次数弥补证据；先修正查询，确需观察才明确切换严格模式。脚本不调用平台，也不能证明调用方所选模式符合仓库契约；执行者必须保留契约依据。

### 严格三循环

证据记录 `policy: "strict"`、三份 `snapshots` 及 `settle`。旧证据没有 `policy` 时仍按严格模式验证，不能在重验历史材料时悄悄放宽。

每个循环都是独立、无缓存的完整闭环，不能把一次查询拆成三份充数。循环开始时先 fetch target/source 并核对 MR target、source head、target head、merge-base 与冲突状态；source 落后、target 前进或存在冲突时，立即按安全 Rebase 流程更新、解决冲突、重跑测试并推送，随后把连续通过计数归零。

### 循环 1：最新基线候选

确认 merge-base 等于最新 target head 且 MR 无冲突；从第一页执行完整五路扫描。扫描开始和结束各读取一次 MR 身份护栏；`target_sha / head_sha / mr_version / mr_updated_at` 任一不一致则本轮作废。通过后按第 4 节做静默判定；前置静默已满足时可直接进入循环 2，不重复盲等。

### 循环 2：稳定确认

静默窗口结束后重新 fetch target/source。只有 target/head/merge-base 未漂移且仍无冲突，才重新从第一页完成全量评论、open 评论、review 与 checks 扫描；禁止复用循环 1 的任何结果。循环 1 与 2 的身份、水位和完成态必须一致。通过后再次按第 4 节判定静默，再进入循环 3。

### 循环 3：最终闭环门禁

再次 fetch 并核对最新 target/source、merge-base 和冲突状态，再执行完整五路扫描。循环 3 必须与循环 2 的身份、水位和完成态一致，且所有评论问题已经解决、open thread 为零、review/checks 绑定最终 head 并收敛。扫描完成后执行第 4 节的事后观察 settle 复核，并写入证据文件的 `settle` 块。之后只允许运行本地只读校验和生成最终回复；进入制品、部署或环境验收前不得再发生远端写入。

任一循环出现 target 前进、head 变化、新评论、回复、resolve/delete、review/check 变化或冲突，都先完成 rebase/冲突处理/评论修复与验证，再从循环 1 重新累计。三个循环都要通过 `scripts/verify_comment_closure.py`；脚本 PASS 只是对已采集证据的确定性校验，不能替代平台查询。

## 6. 单轮撕裂检测

五路查询不是平台原子快照，因此每轮必须加前后护栏：

1. 扫描前读取 MR 详情，记录 head/version/updated_at。
2. 拉取全量评论、open 评论、review、checks。
3. 扫描后再次读取 MR 详情。
4. 比较前后身份；有漂移则丢弃全部中间结果。
5. 比较评论汇总、分页根 thread 统计和 open 查询总数；任一矛盾按未闭环处理。
6. review/checks 的 commit 或执行对象不能证明绑定当前 head 时按未闭环处理。

不得把不同时间点的数据拼成一个从未真实存在过的“全绿状态”。

## 7. 评论、Review 与 Checks 判定

### 评论

以下三项必须同时为 0，且 `open_thread_ids=[]`：

- `ThreadCount.Open`；
- 全量评论去重后的根 thread open 数；
- `Status=open TotalCount`。

Outdated、resolved 历史评论仍进入不变量清单，但不计 open。作者通知、机器人提示和系统 discussion 不设 open 例外。

### Review

此处判定的是仓库审核任务/评审阻断是否在最终 head 收敛，不是最终人工合并批准。非生产验收前可使用可追溯的独立代码/安全审核任务结果；快照中的 `review_status=passed` 必须来自真实执行，不能为“尚未邀请人工 reviewer”自行填值。独立代码与安全审核的运行引用均进入证据包，风险分类或作者自检不替代审核。最终非作者 Approve 仍在全面环境验收后请求，按下面的合并审批单独核验。

- `approved/passed` 且 review commit 等于最终 head；或
- `dismissed` 且同一 reviewer 明确写明阻断已撤销、正文绑定最终 head。

`pending`、`disapproved`、review 指向旧 head、dismissed 但无明确撤销证据均未闭环。

### 合并审批

MR 评论闭环与“允许合并 `main`”是两道不同门禁。`CLOSED` 只证明评论、review 阻断和 checks 已稳定收敛，不自动授权 merge。合并审批是整条链路最后一项，完整顺序、失效条件和禁止事项见 [branch-and-release.md](branch-and-release.md) 第 2、4 节与主 Skill 第 1 节合并强门禁；快照必须记录 approver 身份、绑定 commit 和更新时间，无法证明非作者或绑定最终 head 时状态为 `MERGE_READY_AWAITING_APPROVAL`。

### Checks

- 只接受最终 head 的 required checks 集合；
- 集合完整且全部终态；
- pending/running/failed/cancelled（若平台视为失败）均为 0；
- 快照间 checks 集合或运行 ID 变化时重置窗口。

## 8. 多 MR 组合闭环

前后端或多仓库需求不能“逐个曾经通过”后直接汇总：

1. 每个 MR 按选定模式完成完整扫描，独立仓库可并行；严格模式的独立循环仍从其规定。
2. 在组合动作前并行完成所有 MR 的无缓存复核，不串行重复全套扫描。
3. 任一 MR 的 target、head、冲突、评论、review、checks 或描述漂移时，组合结论失效；只修复变化 MR，其他 MR 保留仍有效的本地/审核证据。
4. 修复后重做变化 MR 的模式要求，并对全部 MR 做动作前无缓存复核；跨仓契约输入同时变化时按真实影响面失效，不默认让未变仓库重跑所有测试。
5. 组合结论只允许 `CLOSED / OPEN / BLOCKED`；只有全部 MR 为 `CLOSED` 才能输出组合 `CLOSED`。

代码与评论闭环完成后再做 DevX 验收；评论未清零或 CI 未全绿时不得提前发版。若验收导致任一 MR 新提交或新评论，回到评论闭环，环境结论和旧发布单同时失效，待新 head 门禁通过后只发一次新联合发布单，不重复发版。

## 9. 闭环凭证与结论

最终回复保留可复算凭证：

| 字段 | 内容 |
| :--- | :--- |
| MR | URL / 页面编号 |
| 最终 head | 完整或足够唯一的 SHA |
| MR version | 平台版本 |
| 模式与快照时间 | `policy=event` 两次 captured_at；`policy=strict` 三次及选择依据 |
| 稳定证据 | 两次完整水位一致；strict 另含稳定起点、settle 时间、间隔和未变水位 |
| 评论 | 三路 open 均为 0、分页完整、open IDs 为空 |
| 评论水位 | count + 最大 ID/更新时间摘要 |
| Review | 状态、reviewer、commit、更新时间 |
| Checks | 集合摘要、完成/失败/运行中数量 |
| 脚本 | `verify_comment_closure.py` exit 0；strict 必须通过 `settle` 校验 |
| 评审复盘 | 防复发记录数量、归纳后的不变量与验证动作 |
| 结论 | CLOSED / OPEN / BLOCKED |

- `CLOSED`：所有硬条件同时满足。
- `OPEN`：存在 open thread、阻断 review、失败/运行中 check、旧 head review 或结论漂移。
- `BLOCKED`：权限、分页、缓存、字段缺失或接口矛盾导致无法可靠判断。

“代码已修”“评论看起来没有了”“open 查询为 0”“checks 绿了”都不是 `CLOSED`。

## 10. 重置条件与阻塞处理

以下任一事件使已有快照失效并重置稳定窗口：

- 新 push、rebase、squash、force push 或平台自动更新 head；
- 新评论、回复、resolve、delete、review 变化；
- check 新增、重跑、集合变化或状态回退；
- MR 标题/描述更新；
- reviewer 对作者 thread 追加问题；
- DevX 复测发现问题并产生代码/描述/评论变化；
- 任一快照字段或水位不一致。

同一接口连续两轮返回矛盾数据、分页无法完成、权限不足或平台持续不可用时停止并输出 `BLOCKED`，写明缺口和解除条件，不进入无限轮询。

## 11. 场景测试矩阵

| 场景 | 预期 |
| :--- | :--- |
| 两轮 open=0，最终扫描前新增评论 | 重置，结论 OPEN |
| 作者通知 thread 保持 open | OPEN，不允许例外 |
| open 查询为 0，但 MR 汇总为 1 | BLOCKED/OPEN，不得 CLOSED |
| 分页第 2 页存在 open thread | OPEN |
| 扫描中 head 从 A 变 B | 本轮作废，重新扫描 |
| review approved 但指向旧 head | OPEN |
| checks 全绿后新增 required check running | OPEN |
| dismissed 无 reviewer 明确撤销阻断 | OPEN |
| comments/checks 全部通过但未完成制品/泳道验收或终态证据包 | 不得请求合并审批；先完成环境验收与终态证据确认 |
| 环境验收与终态证据成立但最终 head 无非作者评审人 Approve | MERGE_READY_AWAITING_APPROVAL，禁止合并 |
| 用户要求“处理并合并”但评审尚未 Approve | 只完成评论闭环与验收，等待最后阶段的评审批准 |
| approval 指向旧 head，之后发生 force push | approval 失效，等待新 head 重新 Approve |
| Agent/作者自己批准或尝试 bypass merge | 禁止执行，不计有效审批 |
| 前端已 CLOSED，后端最终扫描出现新评论 | 组合 OPEN，重做组合门禁 |
| event 两次真实无缓存扫描的身份、水位和终态一致且全零 | CLOSED，无固定等待 |
| strict 三循环加 60 秒 settle 全部符合契约 | CLOSED |
| 默认 event 复制快照、缺前后护栏或只查询 open 列表 | 不计有效扫描，不得 CLOSED |
| settle 或动作前复核出现新评论/check 漂移 | 处理变化，重采所选模式的证据 |
| 平台不提供可信水位、分页或身份字段 | BLOCKED；盲等不能补足字段缺失 |
| 平台字段缺失、分页矛盾持续两轮 | BLOCKED |

## 12. 评审评论复盘与防复发

每条实质性评审评论修复后立即形成一张防复发记录，不要等到最终回复时凭记忆补写：

| 字段 | 要求 |
| :--- | :--- |
| 评论证据 | thread ID/链接、reviewer 关注点及其绑定的 head；不复制大段原文 |
| 问题模式 | 脱离具体变量名归纳可复用的错误类型，如“显式空值被 fallback 覆盖” |
| 首次漏检原因 | 指明缺失门禁：需求、方案、实现、测试、描述或发布验证中的哪一层没有发现 |
| 防复发不变量 | 写成下次可直接判定的“必须/禁止”规则，不写“以后注意” |
| 预防与验证 | 优先落为回归测试、静态检查或既有 checklist；记录本次在最终 head 上如何验证 |
| 适用范围 | 标明模块、场景与例外，避免把单点意见过度泛化 |

执行规则：

1. 区分真实缺陷、纯风格偏好和已澄清误解；后两类可记录当前回复口径，但不得伪装成通用工程规则。
2. 多条评论指向同一根因时合并为一条问题模式，同时保留全部 thread 证据，避免重复经验。
3. 优先把防复发动作落在能自动失败的载体中：回归测试或静态检查优先于文字提醒；只能使用清单时，写清触发条件和判定方法。
4. 最终提交和每次后续 push 前，用全部防复发不变量扫描本次修复、最终 diff 和同路径邻接代码；发现同类残留就继续修复，不能只关闭原 thread。
5. 最终回复新增“评审防复发要点”，每条使用 `问题模式 → 首次漏检原因 → 新门禁/验证`，并列出新增或更新的测试、脚本、规范等载体。
6. 仅将跨项目可复用且已验证的经验按 `SKILL.md` 的持续改进规则沉淀到 Skill；项目私有口径、敏感信息和未经验证推断只留在当前任务证据中。

自动审核发现的复核、噪声控制、风险与收敛预算按主流程的 `ai-review-and-risk.md` 执行；评审方（只读评审他人 MR）的完整规则见 [mr-review-automation.md](mr-review-automation.md)。次数和等待来自已选模式，不额外叠加；任何模式都不得跳过已存在的 open thread、有效 Disapprove 或 required checks。
