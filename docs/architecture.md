# 个人 AI 开发工作流架构

## 目标与范围

唯一核心目标是构建自己的 AI 开发完整工作流：需求与设计、任务拆解、实现测试、独立审核、MR、环境验证、合并发布、监控恢复和经验反馈。`agentnative` 分类的交付控制正本是 `dev-agentnative-delivery`（DeliveryAI / AgentNative），`charts` 分类的交付控制正本是 `dev-charts-delivery`（图表 / 数据仓库）；其他通用 Skill 是阶段能力，平台与业务专题按需使用。

按 `agentnative` 或 `charts` 选择对应入口，分类与平台独立，两个入口互不依赖。`dev-charts-delivery` 保留影响范围内的领域阶段和校验器；每个需求只有一份全局状态。其他共用与专题能力统一注册，CLI/Skill/MCP 通过官方来源与动作契约发现和调用，不复制平台 SDK。

本仓提供可运行的流程注册、计划输出、适配契约校验和离线路由评测。它不实现新的模型服务，也不声称自动调用计划中的 Skill、合并 MR 或发布系统；实际动作仍由当前 Agent 和已授权平台工具执行。

本仓以工作流程为主线（方法、Skill、CLI、阶段门禁与平台适配）；工作内容与上下文库放在 `work-context/`（项目资料、指标口径、实现细节与领域研究），不另建独立仓库。

## 分层

```mermaid
flowchart TD
  A[用户目标与授权] --> B[工作流入口]
  B --> C[workflows 任务模式与阶段]
  C --> D[skills 通用开发能力]
  C --> E[adapters 平台契约]
  D --> F[当前 Coding Agent]
  E --> F
  F --> G[真实验证与证据]
  G --> H[evals 回归与改进]
  H --> C
```

| 目录 | 责任 | 排除内容 |
|---|---|---|
| `workflows/` | 默认主线、任务模式、阶段顺序、证据指针、技能角色 | 平台凭据、会话状态、重复的完整交付规则 |
| `src/ai_workflow/` | 离线注册校验、计划生成、评测入口 | LLM、网络、Git 写入或部署副作用 |
| `adapters/` | local/GitHub/DevX/ByteCli/data 的能力入口和权限边界 | 平台内部实现、密钥、公司平台流程绕过 |
| `skills/` | 唯一维护源；扁平技能目录 | 复制的安装版本或多层业务目录 |
| `evals/` | 脱敏控制契约与路由反例 | 假平台运行、未经验证的质量评分 |
| `docs/` | 架构、CLI 清单、项目背景与研究实践 | 临时过程日志或敏感证据 |
| `work-context/` | 工作内容与上下文库：项目介绍、指标口径、评测 / E2E 实现细节、研究资料 | 流程规则、平台凭据或可执行 Skill |
| `trae/` | TRAE 全局规则；durable memory 仅本机保存 | topics/session 历史、聊天原文、密钥、个人画像和项目记忆 |
| `templates/` | 标准 Skill 与工作项契约 | 已执行验证的断言 |
| `scripts/` | 兼容入口与仓库维护命令 | 第二套同义流程实现 |
| `tests/` | 公开接口上的真实工具行为测试 | 逐字匹配文案或重复实现的测试 |

## 能力收敛

核心能力为 dev-agentnative-delivery、dev-plan、dev-tdd、dev-debug、dev-handoff、dev-agent-docs。`agentnative` 默认流程由 `dev-agentnative-delivery` 编排，图表由 `dev-charts-delivery` 编排；dev-plan 按需处理未决需求、重要技术取舍或 MVP 设计，不因列入核心就每次强制调用。

DevX 与 Meego 契约收在主流程 references，官方 CLI/Skill 提供执行，不重复建立平台入口。图表工作使用一个领域 Skill；AI Hero 主题与漫画图解使用按需专题入口。所有 9 个 Skill 保持扁平结构，本地加载链接指向唯一源目录。未注册的新 Skill 默认不进入核心计划，必须说明与核心目标的关系后才能准入。

## 单一事实源

- 状态、审批、版本失效与发布终态：`agentnative` 在 `dev-agentnative-delivery`，`charts` 在 `dev-charts-delivery` 的主文及按需 references。
- 阶段组合、Skill 角色与模式：`workflows/ai-development.json`。
- 两类配置、共用能力、官方来源和动作回读：同一注册的 categories/capabilities/actions。
- 平台入口与授权边界：`adapters/*.json`。
- 全量 Skill 元数据：各 `SKILL.md`；`catalog.yaml` 是生成索引。
- TRAE 全局规则：`trae/user_rules/` 是仓库副本；个人 durable memory 只在本机和云端保存，本地目录已忽略，不进入公开仓库。
- 仓库操作约束：`AGENTS.md`；开始工作先读取。

流程计划只返回需要加载的 Skill 与规范指针，不复制交付规则，不授予动作权限。只读模式不能包含实现、构建、部署或发布阶段；发布既有版本不能隐含代码修改。业务专题不得渗入默认核心计划。

## 验收

`make workflow` 输出默认开发计划，`make workflow-check` 校验所有注册/引用/适配关系，`make eval` 运行离线情景。`make catalog` 与 `make check` 继续兼容原入口，新增工作流检查进入本地与 CI 门禁。

测试覆盖有效流程、默认隔离业务专题、诊断路由、只读/发布约束、非法或重复阶段、失效路径与适配缺失。离线通过不代表业务 E2E、真实平台审核或发布通过，最终报告必须保留该边界。

## 后续演进

1. **按真实交付周期取舍。** 从用户首次提出需求计时，直到完成约定的本地交付、非生产验收、合并或发布。受理前的排队也算；失败和阻塞不算交付完成。按分类、范围和风险对比同类任务，同时看未交付比例、回退与事故。口径见[真实任务成效记录](../skills/dev-agentnative-delivery/references/regression-evaluation.md#6-真实任务的持续成效记录)。

   先从真实记录找出决定完成时间的最长依赖链，再处理其中的排队、重复构建或返工。离线路由每轮评测只校验一次注册，下一轮重读；不为改善 CLI 跑分增加跨运行缓存或平台执行器。
2. **按实际断链扩展引用校验。** `make validate` 已覆盖 `SKILL.md` 和 `references/` 中常用的内联相对链接，包括指向脚本的链接。锚点与其他语法可按真实漏检案例补齐，参见[开源对照与取舍](research/local-reference-checks.md)。
3. **补常用平台的只读预检。** `doctor` 目前只查 PATH。根据真实阻塞选择常用入口，按官方能力核对权限、目标环境和配置，保存回读证据；权限无法判定时保留 `UNKNOWN`。

先用上述证据决定是否增加 Agent 执行器、结构化事件或平台证据适配器。
