# 工作流注册

[ai-development.json](ai-development.json) 是默认任务组合的唯一注册源。交付状态机与判定规则在对应入口 Skill：[dev-agentnative-delivery](../skills/dev-agentnative-delivery/SKILL.md)（AgentNative）与 [dev-charts-delivery](../skills/dev-charts-delivery/SKILL.md)（图表），此处只存入口、角色、阶段和契约路径。

| 字段 | 含义 |
|---|---|
| schema_version / id | 当前版本 1 / ai-development |
| entrypoint | 已注册的 core Skill |
| skills | 名称到 role、源路径的映射；role 为 core/domain/platform/extension |
| categories | agentnative/charts 的 workstream 映射、领域 Skill、阶段、资产影响起点与契约 |
| capabilities | 类型化官方 Skill/CLI/MCP 来源、能力组、分类阶段、实际入口与限制 |
| actions | 提供方、对象、操作、副作用、授权、独立回读、证据字段与必需条件 |
| stages | 有序阶段，每项有 id、title、skills、optional_skills、effects、contract |
| modes | feature/bugfix/review/release/read-only 到 delivery_mode 与阶段子序列的映射 |

阶段只引用 core；domain Skill 由分类加载，平台 Skill 由适配器绑定，专题独立按需使用。路径必须指向仓库内现存文件；Skill 路径固定为 `skills/<name>/SKILL.md`。所有模式从 intake 到 close，遵循注册顺序；Bug 必须包含 diagnose。官方外部能力 source 是运行时按当前技能目录解析的来源引用，不复制官方源码；来源可用性、具体动作支持、身份和权限必须在执行前另行核验。

`effects` 可用 read、code、remote-write、build、deploy、release；它表示阶段可能需要的动作类型，用于声明检查。阶段契约及按需 Skill 的实际行为仍受任务授权约束，不从 effects 或计划成功推断执行许可。只读模式只能声明 read，既有版本发布模式不能包含 code。模式名与 delivery_mode 的对应关系由工具固定校验。

可通过 [CLI](../scripts/workflow.py) 使用，也可把 `src/` 加入 Python 路径后导入 `ai_workflow.WorkflowRepository(root)`：

- `check()`：有效注册返回空错误列表，失效注册返回错误列表。
- `plan(mode, adapter, category=None, scope=None, asset=None)`：兼容旧两参数接口，返回 `kind: offline-plan`、分类、请求范围、领域阶段、必需/按需技能、能力及动作契约；无效输入抛出 ValueError。旧调用分类保持待判定，`data` 必须显式 charts。
- `doctor(...)`：相同参数，只通过 PATH 查找二进制，返回 `kind: local-discovery`，不执行任何平台或版本命令，身份、权限与目标支持为 UNKNOWN。
- `evaluate(cases)`：返回 `kind: offline-routing` 与每条断言结果；空或非法评测定义抛出 ValueError。

CLI 命令错误与评测失败均返回非零；没有网络或平台执行副作用。
