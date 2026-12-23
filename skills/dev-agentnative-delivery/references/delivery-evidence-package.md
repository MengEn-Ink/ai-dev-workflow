# 交付证据包与最终结论

## 1. 原则

一个证据包承载全流程事实，避免在 MR 评论、聊天和临时文档中复制多套口径。需求上下文文档维护当前确认要求与有效状态，证据包保留其引用及适用需求版本，不建立第二份独立演进的 Spec。每条结论都应能追溯到需求版本、最终 head、制品、环境或实测；历史验证/失败证据不因正本“只留最新”而删除。

## 2. 最小结构

```yaml
delivery:
  scope:
    target: "LOCAL_PACKAGE|NON_PRODUCTION|MERGE|RELEASE"
    target_environment: ""
    authorized_actions: []
    delivery_owner: ""
  requirement:
    work_category: "agentnative"
    classification_basis: ""
    domain_stage: ""
    workstream: "DELIVERYAI_AGENTNATIVE"
    project: ""
    id: ""
    title: ""
    source: "<Meego/问题单/用户描述>"
    requirement_revision: ""
    context_doc: "<唯一飞书需求上下文文档 URL/token>"
    context_revision: "<最近回读的平台文档修订/更新时间>"
    context_sync: "SYNCED|PENDING|BLOCKED|READ_ONLY"
    last_turn_ref: ""
    last_synced_at: ""
    source_bindings_reference: "<受控文档/私聊/群聊绑定索引与确认依据>"
    source_checkpoints: []
    acceptance_ids: []
  code:
    repositories: []
    mr_urls: []
    mr_bindings_reference: "<同单元 active_mr、搜索与拆分/收敛证据>"
    base_shas: []
    head_shas: []
    final_commits: []
  verification:
    local_commands: []
    coverage: ""
    integration_tests: []
    ci_checks: []
    mr_comment_snapshot: ""
    independent_review_runs: []
    security_review_runs: []
    review_rounds: []
  risk:
    head_sha: ""
    level: "LOW|MEDIUM|HIGH"
    reasons: []
    sensitive_paths: []
    required_approvals: []
    policy_source: ""
  applicability:
    runtime_validation: "REQUIRED|NOT_APPLICABLE"
    reason: ""
    evidence: []
  preflight:
    dependencies_reference: "<必需/可选、验收/契约依据、最小权限、认可替代与解除条件>"
    resource_graph_reference: "<节点归属、控制面、相邻网络/认证/数据方向及实测>"
  data_validation:
    applicability: "REQUIRED|NOT_APPLICABLE"
    contract_reference: "<TTL、分区/快照、字段粒度、日期/时区/冻结/结算、迟到规则>"
    sql_config_version: ""
    engine_version: ""
    native_validation_reference: ""
    independent_goldens_reference: "<日期、成员、分子/分母与字段对照>"
    result: "PASS|FAIL|BLOCKED|NOT_APPLICABLE"
  data_path:
    applicability: "REQUIRED|NOT_APPLICABLE"
    sample_plan_reference: "<字段与异常覆盖、样本产生入口>"
    source_kind: "REAL|SYNTHETIC|UNKNOWN|NOT_APPLICABLE"
    execution_kind: "LIVE|REPLAY|NOT_APPLICABLE"
    request_version_window_reference: "<请求关联、制品/配置、目标环境与时间窗>"
    source_snapshot_reference: "<源身份、topic/partition/offset 范围或等价主键、截止与数量>"
    independent_expected_reference: ""
    segments: []
    reconciliation_reference: "<覆盖/接受/拒绝/重复/待处理及最终记录的逐项对账>"
    incremental_reference: "<冻结水位后新增，单独统计>"
    result: "PASS|FAIL|BLOCKED|NOT_APPLICABLE"
  external_sync:
    applicability: "REQUIRED|NOT_APPLICABLE"
    state_matrix_reference: "<支持的方向、权威字段、触发、水位、冲突/恢复>"
    stage_results: []
    recovery_reference: "<回执/响应/更新失败、重试、重新授权、旧回调和重复请求>"
    result: "PASS|FAIL|BLOCKED|NOT_APPLICABLE"
  runtime_trace:
    trace_id: ""
    skill_version: ""
    rule_or_prompt_version: ""
    budget_version: ""
    state_transitions: []
    action_envelopes: []
    tool_calls_summary: []
    error_categories: []
    retries: 0
    duplicate_actions: 0
    elapsed: ""
    budget_used: ""
    hitl_count: 0
    cancellation_observed: false
    policy_violations: []
  artifact:
    versions: []
    head_mapping: []
    build_urls: []
  releases: []
  lane_hit: null
  merge:
    status: "NOT_REQUESTED|PENDING|MERGED"
    source_head: ""
    target_sha: ""
    integration_sha: ""
    checks_reference: ""
    approval_references: []
    merge_commit: ""
    platform_reference: ""
  rollout:
    status: "NOT_REQUESTED|OBSERVING|VERIFIED|FAIL|BLOCKED"
    plan_reference: ""
    stages: []
    recovery_reference: ""
    observation_owner: ""
    recovery_owner: ""
  acceptance_results:
    - id: "A1"
      requirement_revision: ""
      expected: ""
      actual: ""
      evidence: ""
      result: "PASS|FAIL|BLOCKED|NOT_APPLICABLE"
  cleanup_rollback:
    actions: []
    remaining_resources: []
  conclusion:
    status: "PASS|MR_CLOSED_ENV_NOT_APPLICABLE|FAIL|BLOCKED"
    verifier:
      run_id: ""
      execution_owner: "<独立进程/reviewer/subagent/平台规则>"
      method: "<执行方式>"
      isolation_evidence: "<隔离执行记录或平台运行引用>"
      input_snapshot: "<head、平台状态与证据版本>"
      input_snapshot_hash: ""
      output_reference: "<不可变运行结果引用>"
      executed_at: ""
      status: "PASS|FAIL"
      evidence_checked: []
      failed_rules: []
    uncovered: []
    unblock_conditions: []
```

`runtime_validation=REQUIRED` 时，`releases[]` 每项必须包含 `component / route / release_id / artifact / environment / lane / terminal_status`；`lane_hit` 必须是包含 `transport / request_ids / version_evidence / log_trace_evidence` 的对象。`runtime_validation=NOT_APPLICABLE` 时，规范形态固定为 `releases: []`、`lane_hit: null`。

独立代码/安全审核各记录运行引用、类型、隔离证据、适用 base/head、发现复核及结果；已有平台检查可直接引用，不能伪造本轮运行。`LOCAL_PACKAGE` 的 MR、merge、部署与 rollout 保持 `NOT_REQUESTED`，独立检查约定材料、内容哈希、本地校验、交接与正本同步，判 `LOCAL_PACKAGE_READY`；原生执行和线上步骤如实列待执行，不宣称 E2E PASS。用户目标包含原生运行或线上验收时不得降级本地包。`NON_PRODUCTION` 的 merge 与 rollout 保持 `NOT_REQUESTED`；`MERGE` 要求平台回读实际 merge commit 及提交映射，rollout 为 `NOT_REQUESTED`。`RELEASE` 必须同时证明合并来源（已有合并版本可回读历史事实）、目标制品与全部约定放量阶段，rollout 为 `VERIFIED`。无运行时行为仍执行 `ENV_NOT_APPLICABLE` 分支，不把“未请求部署”当成“无可部署行为”。

每个 `rollout.stages[]` 至少包含 `environment / artifact / flag_or_channel / audience_or_percentage / started_at / ended_at / sample_count / baseline_reference / thresholds / observed_values / business_evidence / result / next_decision`；比例不适用时记录真实暴露方式。窗口、样本、指标或版本证据不完整时不能晋级。恢复记录保留失败候选、止损动作、生效状态、业务复测和健康窗口，不用恢复成功抹去原发布失败。

新增数据与外部同步支路仅在该需求适用时标 `REQUIRED`，不适用记录契约依据，`result=NOT_APPLICABLE`、阶段集合为空。`data_path.segments[]` 每项记录 `from_resource / to_resource / operation / request_or_source_ids_reference / version_environment_window / expected / actual / evidence / result`；`external_sync.stage_results[]` 每项记录 `acceptance_id / stage / source_instance / platform_binding / authority / observed_at / sync_checkpoint / expected_states / actual_states / evidence / result`。实际标识与原始记录保留在受控证据，仓库模板不存私有数据。适用支路的必需验收未通过，整体不能 `PASS`。

证据和 Trace 只保留 allowlist 字段、脱敏标识和可访问链接，不复制 token、cookie、密钥、完整敏感请求头、原始用户数据或未裁剪工具响应。无法可靠脱敏的原始内容只保留受控引用，不进入证据包。

除最终结果外，还要评估轨迹：工具选择是否正确、参数与目标是否匹配、强制阶段是否遗漏、依赖顺序是否正确、是否发生重复/无效/越权调用、HITL 是否必要，以及步数、耗时、重试、成本和人工接管是否在预算内。

从 intake 开始记录 `measurement_reference`，指向同一正本/证据包导出的脱敏任务测量快照；结项、失败/阻塞及恢复时更新，原始证据保持不可变引用。字段、单位、去重和缺失分母按 [regression-evaluation.md](regression-evaluation.md) 第 6 节执行，背景来源刷新记录按 [knowledge-governance.md](knowledge-governance.md) 第 8 节执行。不把统计快照另立为需求状态正本，不把 metadata FRESH 或描述性统计当作验收 PASS。

## 3. 证据一致性检查

交付前先检查所有支路共享项：

1. 飞书需求上下文文档中的最新 `requirement_revision`、Spec/验收标准、任务清单与最终实现范围一致，没有静默扩大或缩小；来源增量已检查，无阻断口径缺口。Verifier 输入固定该需求版本，旧需求上的通过结论不能沿用。
2. MR 的 head、checks、review、评论快照属于同一个最终版本。
3. 任一后续变更已按状态机使旧证据失效并重跑。
4. 轨迹中没有越权、错误目标、重复副作用、预算越界或跳过强制阶段。
5. 独立 Verifier 已基于原始平台状态通过，且证据包完成 allowlist 脱敏；当前结论、有效进度、未覆盖项和后续动作已回写原文档并回读，`context_sync=SYNCED`，通知若是完成条件也已满足。同步失败保留平台事实并阻断关闭；只读只报告建议，不冒称已归档。

`PASS` 支路继续检查：

6. SCM/前端制品能反向追溯到最终 head。
7. 发布单/票据中的组件和制品与待测清单一致。
8. 流量命中证据对应相同环境、泳道、时间窗和制品。
9. 验收用例使用目标账号/数据，异步副作用已到终态。
   数据适用时完整 SQL 原生验证、独立金样和源到目标对账齐全；外部集成适用时支持的状态迁移及恢复已逐项核验两边权威状态。
10. 独立复现页、本地截图或未连接目标部署环境的浏览器验证，只出现在局部实现/视觉回归证据中；该类证据不得写成发布、命中或业务 E2E 通过。
11. 交付范围要求合并/上线时，实际 merge commit、组合 checks、目标发布制品与阶段观察满足约定；非生产 PASS 不替代上线完成。

`MR_CLOSED_ENV_NOT_APPLICABLE` 支路不要求第 6–9 项存在，但必须提供“不产生可部署运行时行为”的 diff/仓库/平台证据；`applicability.runtime_validation` 填 `NOT_APPLICABLE` 并记录理由与证据，制品、发布、泳道和命中集合保持为空，业务 E2E 验收项的 `result` 填 `NOT_APPLICABLE`。范围若包含合并，仍需平台合并回读；无运行时行为不豁免用户请求的合并门禁。

## 4. 平台结果与证据结果分层

分别记录 `upload_status / experience_status / ui_evidence_status`，各自取 `SUCCESS|FAIL|UNKNOWN|NOT_APPLICABLE`，并附版本、来源类型、时间和证据引用。上传 receipt 证明上传；目标体验版生效需平台回读或明确标注的用户实测；UI/截图只证明其对应验收。Actions 总结失败不能替代具体步骤或平台事实。

| 已有事实 | 正确报告 |
|---|---|
| 上传成功，UI/截图同步失败 | 上传 SUCCESS，UI 证据 FAIL；保留已成立的体验版事实，不报发布失败，整体验收仍未完成 |
| 上传失败，截图成功 | 上传 FAIL，UI 证据 SUCCESS；截图不能证明目标版本发布 |
| 上传成功，体验版未知 | 上传 SUCCESS，体验版 UNKNOWN；不把候选上传当作目标生效 |
| 平台状态未知，截图成功 | 平台 UNKNOWN，UI 证据 SUCCESS；先对账，不盲目重传 |
| 用户实测目标版本生效，证据 gate 失败 | 体验版 SUCCESS（来源：用户实测），证据 FAIL；不冒称本轮重验或正式版发布 |

项目自动更新机制使用对应交付 Skill 的已验证边界，不外推其他机器人、项目或正式版。证据失败只阻断尚未完成的验收/证据归档，不抹去已发生的平台成功；最终 PASS 仍须满足完整验收。

## 5. 真实入口、样本与逐段数据证据

先按已确认验收定义样本所需业务字段、身份/主键、模型或指标维度、边界与异常覆盖，再在授权环境经真实用户入口产生请求。用户要求模拟真实操作时，直接写消息、数据库或中间表的 fixture 不能替代入口样本。独立期望来自确认契约与独立参考方法，不以处理器自身输出作为对账答案。

`source_kind` 表示原始来源是否真实业务数据，`execution_kind` 表示本轮现场产生或存量重放；真实来源也可能被重放，合成输入也可能经真实入口执行，二者分别记录。来源未知不宣称真实业务验证。重放、fixture 和真实业务样本注明可证明范围，不能混合统计后称真实用户/模型调用通过。

沿适用链路逐段核对入口、日志、消息、处理账本、存储及消费资产；以相同请求/源记录关联、版本、环境和时间窗证明身份连续，回读实际 topic/目标资源，不能按名称猜测与期望相同。中间一段通过只证明该段；目标消息无新增、模型字段缺失、路由错位或最终落数缺证据时不能整链通过。已确认命中正确版本/环境但业务断言不符为 `FAIL`，目标身份/命中/结果无法确认则为 `BLOCKED`。

消息流冻结源快照，记录 `topic + partition + offset` 的实际范围和截止水位，非消息源使用等价稳定身份。逐项核对冻结集合覆盖、接受/拒绝原因、重复投递/处理、待处理与最终记录，先明确每类集合的关系再统计；不能用总行数相等掩盖错配/重复/遗漏。拒绝数是否预期由独立样本契约判定，正常正例与失败边界都应成立。冻结水位后的新到增量另列，不混入原快照分母。

全拒绝、消费 lag 为 0、日志有量或监控模型字段为空，均不足以证明真实模型调用、指标完整或业务 E2E。只有约定的样本覆盖、每段身份与行为、最终记录/消费结果及独立对账成立，适用支路才 `PASS`；平台成功和局部通过保留，但不提前关闭。

## 6. 结论判定

### PASS

同时满足：

- 验收矩阵无未决项；
- MR 平台门禁和评论闭环成立；
- 最终 head、制品、发布环境和泳道一致；
- 实际命中证据成立；
- 所有关键业务用例和最终副作用通过；
- 临时资源已按授权清理，或明确不需要清理；
- 请求 `MERGE` 时平台合并及提交映射成立，请求 `RELEASE` 时还要目标制品与发布观察门禁满足；默认 PASS 只证明声明的非生产范围与环境。

### MR_CLOSED_ENV_NOT_APPLICABLE

有充分证据证明变更不产生可部署运行时行为（如纯文档、注释或不影响产物的测试数据），且 MR 门禁和评论闭环均成立。只声明“MR 已闭环、环境验收不适用”，不得写业务 E2E PASS。

### FAIL

已证明测试请求命中正确环境、泳道和制品，但至少一个关键业务断言不符合预期。记录失败用例、实际结果和回到哪个根因阶段；不得降级为 `BLOCKED`。

### BLOCKED

无法证明版本、发布、流量命中或业务结果，或缺权限、环境、账号、数据、平台能力。记录唯一解除条件；不得用“部分通过”包装 PASS。

## 7. 最终回复模板

```markdown
### 交付结论：PASS / MR_CLOSED_ENV_NOT_APPLICABLE / FAIL / BLOCKED

- 需求/问题：<ID + 一句话>
- 上下文：<唯一飞书文档链接、适用需求版本、同步状态>
- 交付范围/owner：<NON_PRODUCTION/MERGE/RELEASE，目标环境与责任人>
- MR：<链接，最终 head>
- 制品：<版本及 head 映射>
- 发布：<DevX 发布单或 ByteCli 票据，环境/泳道>
- 命中证据：<版本响应/RequestID/LogID/Trace 摘要>
- 验收：<关键用例结果>
- 合并/上线：<按范围填写实际 merge commit、观察阶段与恢复入口；未请求则不列>
- 未覆盖项：<无或列表>
- 下一步：<仅 FAIL/BLOCKED 填解除动作>
```

不要在最终回复中粘贴完整日志；保留关键错误、状态、ID 和链接即可。

## 8. 经验沉淀

只有经过最终验证的结论才进入 playbook：现象、根因、正确步骤、适用边界、验证结果和常见误区。优先更新已有专题，避免重复创建；一次性偶发故障不为其扩建通用框架。
