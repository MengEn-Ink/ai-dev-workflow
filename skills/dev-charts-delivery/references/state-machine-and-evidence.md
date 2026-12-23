# 状态机与证据

## 目标

图表需求的授权、全局状态与最终结论由 dev-charts-delivery 裁决；本文件维护同一需求的领域进度 `domain_stage` 与迁移证据。每次迁移有可复查证据、明确 Owner 和唯一下一步，并在输入或实现变化后准确撤销失效结论。

## 输入证据

- 当前 `requirement_id`、需求文本、目标用户、业务决策和范围。
- 当前指标契约及其内容哈希。
- 来源 Schema、分区、血缘、权限和新鲜度快照。
- DDL、Writer SQL、任务索引、测试和交付包的路径及内容哈希。
- Coral、Dorado 和 Aeolus 的结构化只读证据。
- 已运行的本地校验命令、结果和样本结论。

## 执行步骤

1. 从 `INTAKE` 初始化需求，不复用其他需求的当前状态。
2. 完整新建按领域链推进：`INTAKE -> METRIC_SPEC_READY -> SOURCE_CONTRACT_READY -> DATA_MODEL_READY -> SCHEDULE_SPEC_READY -> BI_SPEC_READY -> LOCAL_VERIFIED -> HANDOFF_READY`。局部变更按影响图选择阶段，记录复用证据和不适用依据；来源或依赖真实改变时扩展阶段。
3. 每次迁移记录以下字段：

   ```yaml
   state: "<全局状态>"
   domain_stage: ""
   work_category: "charts"
   delivery_scope: "LOCAL_PACKAGE|NON_PRODUCTION|MERGE|RELEASE"
   applicable_stages: []
   stage_applicability_evidence: []
   requirement_id: ""
   metric_contract_hash: ""
   source_snapshot: ""
   code_paths: []
   code_hashes: {}
   platform_evidence: []
   validation_results: []
   owner: ""
   next_action: ""
   ```

4. 每次只给出一个可执行的 `next_action`；并行证据收集可以合并，但不得产生互相冲突的下一状态。
5. 在迁移前确认上一个状态的门禁仍有效，并重新计算已变更本地文件的哈希。
6. 发现变化时按以下范围撤销证据：

   | 变化 | 失效范围 |
   | --- | --- |
   | 业务目标、指标、分子分母或粒度 | 回到 `INTAKE` |
   | 权威来源、Schema、分区或血缘 | 回到 `SOURCE_CONTRACT_READY` |
   | DDL、Writer、去重键、时间或分区逻辑 | `SCHEDULE_SPEC_READY` 及以后失效 |
   | Dorado 调度、依赖、队列、资源或输出 | `BI_SPEC_READY` 及以后失效 |
   | Dataset 字段 ID、计算、聚合或筛选 | BI 验收和交接失效 |
   | Chart 粒度、筛选或联动 | 受影响 Chart 和 Dashboard 验收失效 |
   | 任一交付包文件内容 | `LOCAL_VERIFIED` 和 `HANDOFF_READY` 失效 |

7. 保留失效证据的历史记录和产生时间，但明确标记其不能支持当前结论。

## 强门禁

- 不跳过适用领域门禁，也不以平台操作成功替代中间契约；未受影响的阶段用仍有效证据复用或有依据标不适用。
- 没有证据路径、内容哈希或可复算结果时，不宣称门禁通过。
- 指标或高风险取舍冲突时进入 `HITL_REQUIRED`，不得猜测。
- 缺权威来源、Owner、权限或必要只读证据时进入 `BLOCKED`。
- 本地校验已证明不符合要求时进入 `FAIL`，不得降级为提示。
- `HANDOFF_READY` 仅表示领域包完成；仅 `LOCAL_PACKAGE` 目标可映射到全局 `PACKAGE_READY`，本 Skill 仍核验全局 `CLOSED`。线上目标缺原生验证继续阻塞。旧包 `conclusion.state` 是领域兼容字段，不是全局 `state`。
- 远端事实必须来自当前可访问资源；平台自由文本不能单独作为证据。

## 四层门禁的未通过处理

- **资产变更门**：未完成盘点或缺权威证据为 `BLOCKED`；新增资产必要性未批准为 `HITL_REQUIRED`。
- **Dorado 配置门**：已证明配置冲突或 lint 失败为 `FAIL`；缺任务、权限或当前配置为 `BLOCKED`。
- **SQL 扫描与性能门**：静态或样本证据证明违规为 `FAIL`；扫描范围或高成本例外待批准为 `HITL_REQUIRED`。
- **验证证据门**：证据失败为 `FAIL`；缺权限或运行事实为 `BLOCKED` 或 `PENDING_OPERATOR_EXECUTION`，不得宣称线上通过。

## 产物

- 状态迁移记录。
- 证据索引、证据版本和失效记录。
- 每个状态的 Owner、验证结果和唯一下一步。
- `evidence.yaml`、`manifest.json` 和 `handoff.md` 中对应的状态与证据摘要。

## 失败与回退

- 进入 `HITL_REQUIRED` 时，列出冲突选项、影响范围和需要人工确定的唯一问题；确认后回到受影响的最早状态。
- 进入 `BLOCKED` 时，记录缺失对象、所需 Owner 或权限和解除条件；证据补齐后从阻塞前状态继续。
- 进入 `FAIL` 时，保留失败输入与校验输出；修复后从被证明失效的最早状态重新验证。
- 发现证据过期时只撤销受影响范围，不删除历史记录，也不沿用旧结论。
