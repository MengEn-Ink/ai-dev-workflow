# 数据仓库项目配置

## 目标

固化数据仓库项目的长期稳定事实、目录和硬门禁，为每个看板需求提供一致基线，同时避免把需求特定资产 ID 当作项目默认值。

## 输入证据

先参考[图表项目背景与纠正记录](../../../docs/project-backgrounds/charts.md)，识别月度效能、商业化全量快照与 AgentKit 链路的不同合同；历史材料不能覆盖目标仓库和当前确认口径。以下分区规则只适用于有分区的资产，特定全量非分区模型按目标仓库契约控制 ODS 输入快照，不机械添加业务日期或 `dt` 过滤。

- 仓库根目录的 `Agents.md`。
- `dorado/README.md` 和 `dorado/tasks_metadata.json`。
- `database/`、`dorado/`、`tests/` 的当前结构。
- Coral 中可访问的权威元数据。
- 项目已验证的 Spark Gluten、TQS、Aeolus 和迁移约束。
- 当前需求独立取得的资产清单和平台只读证据。

## 执行步骤

1. 从目标仓库规范、受控配置和当前平台回读确认项目事实：
   - Dorado 项目 ID、项目键、region 和队列来自当前可访问项目及目标仓库配置，不设公共默认值。
   - 核心 Hive 数据库来自目标仓库与权威元数据的一致映射，不猜测库名。
   - 技术链路包含 Hive SQL、Spark Gluten、Dorado、Coral 和 Aeolus。
   - Coral 数据地图是 Schema 和元数据的权威来源。
2. 使用以下规范目录：
   - 核心 Hive DDL：`database/<当前确认的数据库>/`。
   - 其他明确消费 DDL：`database/` 下对应业务目录。
   - Dorado HSQL：`dorado/**/*.sql`。
   - Dorado 任务索引：`dorado/tasks_metadata.json`。
   - 仓库测试：`tests/`。
   - 看板本地交付包：`docs/dashboard-deliveries/<requirement-id>/`。
3. 应用 `Agents.md` 的分层和单一事实源约束：ODS 保留来源语义，DWD 生成可回放明细，DWS 负责主题聚合，BI/ADS 只服务明确消费链路。
4. 先盘点并复用现有表、任务、Dataset、Chart 和 Dashboard；非必要不得新增资源。新增例外必须记录不可复用证据、Owner、影响、成本、迁移、回滚和批准。
5. 保持 DDL、Writer 显式投影、字段映射和测试契约同名同序；SQL 字段定义与 Coral 权威 Schema 对齐。
6. 新增或修改 Dorado SQL 时增加必要的简体中文头注释，说明目标、输出粒度、来源与扫描范围、分区或数据日期、Join 基数和性能注意项。
7. 禁止生产 `SELECT *`、无条件 `CROSS JOIN` 和 `ON 1 = 1`；每个物理来源先裁剪再 Join，禁止未批准全表扫描和无界多对多关联。
8. Dorado SQL 使用 UTC；分区任务通过 `${date}` 和 `INSERT OVERWRITE` 保持幂等。
9. Dorado 任务规格必须同时读取当前代码和配置，保持唯一 `repoPath`，核对完整四段队列、真实上游和 region、Cron/frequency/宏/分区/offset，并记录 code lint 和最终 config lint。
10. Aeolus 抽取配置必须包含分区过滤，例如 `dt = '${date}'`，避免 `TQS-1000011`。
11. 对 `estimate_end_date` 相关逻辑优先使用 `COALESCE(..., updated_at)`；比较最晚日期时使用 `GREATEST`。
12. Spark Executor 总预算约 32GB 时，Gluten 可能拆分为约 9.5GB JVM 内存和约 22GB 原生堆外内存。诊断 OOMKilled 时分别核对 JVM 与原生内存，不把增加 Executor 数量当作单节点 SQL 复杂度问题的充分修复。
13. 优化大规模 JSON 解析、去重、广播和展开时，优先减少扫描与重复计算，再验证 Shuffle、倾斜、行数和口径不变量，最后才评估资源调整。
14. 存量 Dataset 大量变更时，在语义兼容前提下优先保留字段 ID 并重新绑定来源。
15. 运行相关本地单测和边界断言，要求优化前后口径可对账且无新增回归；线上证据需记录扫描分区与行数、Join 基数、Shuffle/倾斜、输出行数与文件数。
16. 每次从当前需求的只读证据取得 Dataset、Chart、Dashboard 和任务 ID，不将历史需求资产写成项目默认值。

## 强门禁

- `Agents.md` 的分层、单一事实源、TQS、分区和幂等规则优先于临时实现习惯。
- 默认复用或修改现有资产；缺不可复用证据和批准时不得新增表、任务、Dataset、Chart 或其他资源。
- SQL 字段定义不得偏离 Coral 权威 Schema。
- 新增或修改 Dorado SQL 不得缺少必要的简体中文说明、物理来源扫描边界和 Join 基数。
- 禁止未批准全表扫描，以及依赖前置不裁剪就直接参与全表关联。
- Dorado SQL 与 `tasks_metadata.json` 必须在同一变更中维护。
- Dorado 当前代码与配置必须双读回；render 不得替代 code lint 或最终 config lint。
- Aeolus 抽取不得缺少分区过滤。
- Gluten OOM 不得仅靠增加 Executor 数量宣称解决。
- 不复用历史需求的 Dataset、Chart、Dashboard、任务、申请单或版本 ID 作为默认值。
- 不把本地断言、平台保存或历史运行结果表述为当前线上验收通过。
- 默认模式不执行生产 DDL、Dorado 写入或 Aeolus 修改。

## 产物

- 每个交付包中明确的项目、数据库、目录和约束引用。
- 需求资产清单中当前取得的任务和 BI 资产 ID。
- DDL、SQL、任务索引和测试的相对路径及内容哈希。
- TQS、分区、幂等、Gluten 资源和迁移约束的验证结果。
- 四层门禁结论，以及扫描、Join、Shuffle/倾斜、输出和 lint 的当前证据或 `PENDING_OPERATOR_EXECUTION` 状态。

## 失败与回退

- 仓库规范与平台真实配置冲突时进入 `BLOCKED`，先核对 Owner 和权威来源。
- Coral Schema 变化时回到 `SOURCE_CONTRACT_READY`，撤销受影响的 DDL、SQL 和 BI 证据。
- Dorado 项目、目录或任务映射无法唯一确认时，不猜测 ID，交由人工核对。
- 资产新增必要性、全量扫描或高成本 Join 未获批准时进入 `HITL_REQUIRED`。
- Gluten OOM 或 TQS 失败时保留运行证据，按 SQL 复杂度、内存域和数据规模定位后重新验证。
- 发现历史资产 ID 被误用为默认值时删除该假设，重新从当前需求证据建清单。
