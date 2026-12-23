# 平台适配契约

适配器选择流程中需要读取的能力与规则。注册通过仅说明声明、路径与路由一致；不证明外部工具已安装、账号有效或目标平台已授权。

| 适配器 | 用途 | 必须从真实环境确认 |
|---|---|---|
| local | 本地开发、修复、检查；从目标仓库读取命令 | 目标仓库、基线、本地验证命令；进入 MR/环境阶段前选择真实平台 |
| github | GitHub PR、Actions、review 和发布入口 | 登录、仓库规则、目标分支、最终 head、实际发布控制面 |
| devx | Meego 工作项、DevX 开发任务与需求泳道 | 工作项/组件映射、非生产授权、不可变制品、泳道命中；发布晋级按入口 Skill 单独核对 |
| bytecli | 后端 SCM 制品与环境发布 | 服务身份、版本、授权环境、平台状态和业务命中 |
| data | charts 的 Coral、Leap dev/ops、Aeolus | 官方模块支持边界、真实项目/资产、权限、任务类型、代码配置、数据窗口与消费结果 |

`local` 不提供既有版本发布模式；没有声明的发布入口不能生成发布计划。其他适配器仍须在执行前发现真实发布能力；`supported_modes` 不授予合并、生产发布、权限或数据变更授权。

ByteCli 轨道没有固定二进制，入口是 `deployment-recognize → scm-build → backend-env-deploy` 三个 Skill；PATH 查询结果不构成可用证据。

`bindings` 把仓库内平台 Skill 绑定到指定阶段；`optional_bindings` 只提示按触发条件加载。业务专题不能通过任何绑定进入默认核心流程。`capabilities` 引用工作流的类型化外部提供方，实际 CLI 入口与 Skill 路由明确区分；`external_tools` 仅保留旧注册兼容字段，不用于新增集成。只读计划可返回读取动作契约，不返回写入候选。`supported_categories` 限定适用分类，DevX/ByteCli 仅 agentnative，data 仅 charts；GitHub/local 支持两类。

`LOCAL_PACKAGE` 计划剔除 MR、制品、部署与发布阶段，远端写入候选不进入包计划，但入口 Skill 仍依据用户目标核验范围。同类需求跨数据与代码托管平台时分别输出计划，按动作提供方合并证据与条件，不假定 data 包含 GitHub 或 DevX。动作运行和结果回读遵循[统一 CLI 契约](../skills/dev-agentnative-delivery/references/work-categories-and-cli.md)。

Meego Story 创建能力仅适用于其 Skill 明确指定的空间/业务线，不向其他项目自动套用固定配置。DevX 需求泳道 Skill 只覆盖非生产联调；它不能作为生产渐进发布执行器。

新增适配器时创建 `<id>.json`，声明 `schema_version`、`id`、`description`、`supported_modes`、`bindings`、`optional_bindings`、`external_tools` 和 `contract`。文件名必须与 id 一致，契约只能引用仓库内现存文件，随后增加离线情景并运行 `make check`。
