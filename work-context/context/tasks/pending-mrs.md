---
task: 多仓待推进 MR（CLI / Daemon、API 服务及同期 MR）
category: CLI / Daemon
status: 待合并（截至 2026-08-14：两个已 Approve 待合；一个仍是 Draft）
period: 2026-08-07 ~ 2026-08-14
owners: [本人]
---

# 多仓待推进 MR

## 一句话结论

三个待推进 MR 卡在三种不同的地方：一个只差手动 resolve 自己那条说明评论，一个卡在「SQL 迁移必须先跑且只跑一次」的发布顺序，一个卡在和另一条状态机口径对齐、现在还是 Draft；同期另外 4 个 MR 已合并。

## 目标与范围

- 目标：把 08-07 ~ 08-14 的 Agent 运行链路修复收口，重点是启动挂起、节点终止失效、并发重复写入三类问题。
- 范围：`CLI / Daemon`、`API 服务`、`Web 端`、`代理服务` 四个仓。
- 非目标：超时阈值调优结论（未定）、DBA 工单排期。

## 关键决策（按时间）

| 决策 | 内容 | 依据 |
|---|---|---|
| 授权阻塞交给 CLI 处理 | 新增 `CLI / Daemon exec`，实时扫子进程输出，命中设备码 URL 就回传结构化信息、弹交互卡片；专用退出码 97 | 同步阻塞的 bash 拿不到授权 URL，Agent 只能干等到超时 |
| 检测到 URL 不杀进程 | 允许子进程在 `--auth-wait`（默认 300s）内继续轮询，device flow 要自己落盘凭据 | 杀早了等于白授权 |
| 幂等下沉到 DB | 新增可空列 `active_source_key CHAR(64)` + 唯一索引，键值为加长度前缀的三段拼接 SHA-256 | 组合唯一键约束不住软删除（`deleted_at` 为 NULL）且会误伤 `source_id=''` 的自建配置 |
| 移除 singleflight | 并发正确性只由 DB 唯一约束 + MySQL 1062 幂等承担 | 进程内锁覆盖不了多 Pod，留着反而难推理 |
| 终止不再 500 | `StopWorkflowNodeSession` 失败只告警，继续走节点状态兜底终止 | abort 是 best-effort，不能挡住真正该执行的状态兜底 |
| 巡检范围收窄 | 只扫 `running` 的 AI 节点，显式跳过 `AwaitingKind` 非空节点 | 避免把真实等待人工的节点误杀，和 waiting/running 口径一致 |
| 判活源降级 | 用 turn 行的 `UpdatedAt/StartedAt`，不用 `event_seq` 或 daemon 心跳 | `last_heartbeat_at` 未规律写入，事件落在文档库，不适合放进 scheduler 同步链路 |

## 当前状态

**已合并（截至 2026-08-14）**

| 方向 | 解决的问题 |
|---|---|
| 代理服务 | restore 从对象存储拉会话挂死在 CLOSE-WAIT，六个阶段加进程级超时（TERM 后 KILL）+ 240s 启动总预算，Ready 改读进程真实 lifespan，补 `.bak.*` 还原 |
| API 服务 | 控制面 ready 超时 300s → 600s，clone 改 4 路并发、Provision 超时提到 480s；测试环境 5 仓 clone 从卡死降到 32 秒 |
| Web 端 | 需求详情深链被 fallback 强制选中列表首项，详情模式禁用自动选中 |
| API 服务 | 交互卡片与失败通知卡片链接统一追加 `filter=all`，同步改 5 处单测断言 |

**未完成 / 阻塞**

| MR | 状态 | 卡点 |
|---|---|---|
| CLI / Daemon [MR] | 已 Approve | 8 个 thread 全 resolved，只剩自己发的说明评论需手动 Resolve |
| API 服务 [MR] | 已 Approve | 必须先跑 SQL 迁移脚本（DBA 工单），再发代码；脚本只执行一次 |
| API 服务 [MR] | Draft | 需拉最新 main 与另一条状态口径 MR 对齐，两者在状态机附近重叠 |

## 事实锚点

| 对象 | 说明 |
|---|---|
| 授权检测语义 | 退出码 97 需配合法 marker 才生效；授权 URL 有域名白名单；扫描用整块新 chunk + 尾部跨界拼接；`exec-auth` 用例从 6 项扩到 32 项，全量 3403 个用例通过 |
| 重复配置现场 | 同一秒创建 10 条配置：两类各 5 条，只有 id 最小那条被 reconcile 关闭 |
| 迁移约束 | 新代码 INSERT/UPDATE 显式写 `active_source_key`，旧表上直接报 `Unknown column`，没有降级兼容态 |
| 并发测试 | 6 个独立 service 实例 + 内存 SQLite 同名唯一索引；12 实例并发触发；`go test -race` 通过 |
| 终止现场 | 节点卡「处理中」超 1h20m，3 次终止全 500；daemon 心跳停在 16:30:02，`event_seq` 停在 199；abort 报 `i/o timeout`，网关 504，重试全失败 |
| 配置 | `AgentTurnMaxDurationSeconds` 默认 3600；`NodeStaleTimeoutSeconds` 默认 600；env 前缀 `WORKFLOW_AGENT_RUNTIME_*`；abort 重试改 500ms / 1s / 2s + 总预算 20s |
| 测试 | 新增 16 个用例（终止 fallback 4、sweeper 8、conf 3 类、重试预算 4），`build` / `vet` / `test` 全通过 |

## 未完成项与下一步

- [ ] 手动 Resolve 剩余说明性评论 → 合并。
- [ ] 申请 DBA 工单执行迁移 → 确认完成 → 再发代码 → 合并。
- [ ] 拉最新 main + 对齐状态机口径 → 重跑回归 → 转正 → 走评审。
- [ ] 回读线上重复配置是否按 `ListBySource` / `DisableConfig` 自愈（文档只写设计，无线上证据）。
- [ ] 确认 600s ready 超时与 4 路 clone 上线后是否真把冷启动压到 32 秒级。
- [ ] 定停滞阈值：600s 对长耗时 AI 任务是否够宽松。

## 证据索引

| 日期 | 文档 | 用途 |
|---|---|---|
| 2026-08-14 | 三个待推进 MR 的技术详解 | 三个 MR 的现象、根因、方案、评审修正、阻塞点 |
| 2026-08-14 | 近期问题排查与 MR 汇总 | 7 个 MR 的合并状态、代理服务 502 与深链跳转两条问题线 |

## 待确认

- 某个 MR 的最新 commit 两份同日文档对不上，以代码平台当前 head 为准。
- 某个 MR 是否算闭环：技术详解说「8 个 thread 全部 resolved，只剩自己发的说明性评论需手动 Resolve」，汇总说「32 条评审评论全部闭环」。前者指线程数、后者指评论数，读起来冲突。
- 重复配置的量级：单空间 10 条（5+5），汇总说「全库共 17 组重复」。两个数不矛盾，但 17 组怎么统计的没写。
- 判活依赖 turn 行 `updated_at` 的更新频率；若某些执行路径长期不 touch turn，600s 阈值会把正常长任务判死。风险文档自己列了，没给收敛方案。
- 代理服务在个人仓，其余三个在组织仓；合并后是否同一份产线代码，文档没说。
