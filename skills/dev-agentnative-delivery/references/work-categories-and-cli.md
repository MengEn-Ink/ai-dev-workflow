# 工作分类与 CLI 集成（AgentNative）

`dev-agentnative-delivery` 是 AgentNative / DeliveryAI 工作请求的交付入口，负责全局状态、授权、证据失效和终态。`charts` 分类由 [dev-charts-delivery](../../dev-charts-delivery/SKILL.md) 负责。唯一注册是 `workflows/ai-development.json`；领域进度不能另立全局裁决。

## 分类与能力

分类背景入口：[AgentNative / DeliveryAI 项目背景](../../../docs/project-backgrounds/agentnative.md)。确定分类后先读背景，再回读当前需求正本、仓库规范与适用平台；背景的来源水位和历史纠正不作为当前运行或审批事实，不另立状态台账。

| work_category | 兼容 workstream | 专业规则 |
|---|---|---|
| `agentnative` | `DELIVERYAI_AGENTNATIVE` | 目标仓库、本 Skill 与适用 DevX/ByteCli 契约 |

先按用户意图、仓库和需求归属分类，保存判定依据；冲突只澄清冲突项。旧 `workstream` 和 `project` 不静默改写。图表需求切换到 `dev-charts-delivery`，不混用验收或结论。旧 CLI 无分类时仅输出共享计划，执行前必须完成分类；业务仓库或全局规则未配置引用时不能宣称默认依赖已全局安装。

共用方法注册在 `skills`：需求、方案、测试、诊断、交接与文档按阶段或触发加载。`capabilities` 登记测试执行、审核安全、观测与平台提供方，`extension` 收纳按需专题（如主题），按触发条件使用。不要自动加载整个目录，不复制官方 Skill。

## 范围与领域进度

记录同一需求的 `state`、`domain_stage`、`work_category`、`workstream`、`project` 与 `delivery.scope.target`。AgentNative 的 `domain_stage` 仅表示业务进度：

| 领域事实 | 全局状态用途 |
|---|---|
| `product`（需求与方案） | 支撑 `SPEC_READY` 或相应实现阶段；不自动晋级 |
| `implementation`（实现与本地验证） | 支撑当前版本的全局 `LOCAL_VERIFIED` |
| `artifact`（制品） | 支撑 `ARTIFACT_READY`；不替代环境验收 |
| `environment`（环境验收） | 支撑 `DEPLOYED/LANE_HIT/E2E_PASS`；必须绑定代码、制品、环境和真实路径 |

`LOCAL_PACKAGE` 是生成本地材料与本地验证的范围，允许约定本地写入，不能称作严格只读。严格 `READ_ONLY` 仅查询。用户要求原生执行或线上验收时，不可用本地包降级满足；能力缺失继续阻塞对应门禁。范围参数只表达请求，不授予提交、平台写入、部署、合并或上线授权。

## CLI 动作协议

`capabilities` 区分 Skill/CLI/MCP，登记官方执行来源、实际入口、发现方式、分类阶段和限制；`actions` 绑定提供方、对象、操作、真实副作用、授权、独立回读、证据字段与必需条件。计划中均为候选，`required: false` 不表示用户要求的验收可免除：Agent 必须据 `required_when` 和需求判定必需性并记录依据。跨数据与代码平台可分别生成同分类计划并合并提供方，不能用一个 adapter 假定覆盖全部平台。

1. 加载官方 Skill 和完整模块；解析来源是否存在。无法解析时标 `SOURCE_MISSING`，不要猜命令。
2. 分别核验入口、版本/运行条件、身份、权限、目标和具体动作支持。`doctor` 只做 PATH 查找，身份/权限/目标支持保持 `UNKNOWN`；Skill 来源也需另外解析。
3. 从当前 help/schema 编译参数，记录脱敏目标、操作、参数摘要、预期返回结构、授权依据和必要确认；不得拼接任意平台 Shell 执行器。
4. 当前 Agent 使用官方 CLI 或专用 MCP 调用，保存动作返回与请求标识；编排 CLI 不执行平台动作。
5. 独立查询当前资源与终态，将 head、制品、配置、数据窗口和结果写入同一证据包。退出码、保存成功或自然语言回复不能代替读回。
6. 失败先分类：身份、权限、目标不符、动作不支持、可重试暂态、回执未知。确定性失败停止原样重试；回执未知先查询，防止重复创建；可选诊断失败不阻断已有充分验证的主链。

DevX 规则只适用于 AgentNative 的已确认平台；Meego 固定 Story 模板只在对应项目使用。飞书聊天读取不授权发送，任何消息须另有用户明确授权。

MR checker 和模板以目标仓库为准；无指定结构时讲清问题、最终行为、验证、边界及必要回滚，段数不作为通用门禁。Codebase MR 的查询、创建、更新描述、评论/回复/resolve、CI、关闭/重开、审批、合并优先使用 `bytedcli codebase mr ...`（见 [CLI 优先与平台工具](../../../docs/cli-first.md)）；CLI 缺项先用 `bytedcli codebase api` 兜底，浏览器仅作最后兜底并记录原因。
