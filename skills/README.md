# Skill 目录

工作请求按分类进入各自入口：`agentnative` 用 [dev-agentnative-delivery](dev-agentnative-delivery/SKILL.md)，`charts` 用 [dev-charts-delivery](dev-charts-delivery/SKILL.md)；能力角色和官方 CLI 来源以 [工作流注册](../workflows/ai-development.json) 为准。所有 Skill 保持 `skills/<name>/` 扁平目录；下面的分组用于导航。

## 两类工作

| 分类 | 入口与范围 |
|---|---|
| `agentnative` | [dev-agentnative-delivery](dev-agentnative-delivery/SKILL.md)：DeliveryAI / AgentNative 需求到交付的统一入口，覆盖授权、状态、验收与适用 DevX/ByteCli 平台规则 |
| `charts` | [dev-charts-delivery](dev-charts-delivery/SKILL.md)：指标、来源、数仓、调度、BI 与数据对账的统一入口，含授权、状态、终态与校验器 |

两个入口各自裁决本分类的交付，`LOCAL_PACKAGE` 不代替线上验收。测试执行、审核安全、观测诊断、文档与平台来源统一在 `capabilities` 登记；其他专题归入按需组，不设第三条默认工作线。

单次任务最多按需加载 1–2 份 reference，按当前 SKILL.md 的阶段或场景指针选择；默认只读 SKILL.md，不整批加载 `references/`。

## 核心开发能力

| Skill | 用途与加载时机 |
|---|---|
| [dev-agentnative-delivery](dev-agentnative-delivery/SKILL.md) | AgentNative 需求到交付的统一入口：需求上下文、授权、验证、独立审核、MR、环境验收、合并发布与恢复 |
| [dev-plan](dev-plan/SKILL.md) | 需求与技术方案收敛：决策树追问、术语与 ADR、MVP 范围、UI 方向和开源选型 |
| [dev-tdd](dev-tdd/SKILL.md) | 测试先行：公开接口断言、红绿纵向切片、复用已有测试接缝、只在系统边界 mock |
| [dev-debug](dev-debug/SKILL.md) | 疑难 Bug 与性能回退：复现、假设、插桩、根因、最小修复与回归 |
| [dev-handoff](dev-handoff/SKILL.md) | 跨会话或跨 Agent 交接：在系统临时目录生成脱敏交接稿，只记录未沉淀上下文 |
| [dev-agent-docs](dev-agent-docs/SKILL.md) | Agent 指令与成稿：项目介绍、源码课件、书稿、文档、PPT、配图与画布，内置中文润色与保真检查 |

核心地位不等于每次必调；`make workflow` 会区分必需与按需能力。

## 平台契约

| 平台 reference | 范围 |
|---|---|
| [DevX 需求泳道](dev-agentnative-delivery/references/devx-lane-release-retest.md) | 工作项、开发任务、制品与真实非生产验收；官方 devx-skill 执行 |
| [Meego 工作项](dev-agentnative-delivery/references/meego-work-item.md) | 查重、动态核对空间和字段、结构化建单与回读 |

平台选择与外部工具边界见 [adapters](../adapters/README.md)。

## 可选专题

| Skill | 用途 |
|---|---|
| [dev-aihero-theme](dev-aihero-theme/SKILL.md) | AI Hero 主题：墨黑与琥珀金亮暗令牌、字体、组件配方、起始页与复核脚本 |
| [dev-comic-guide](dev-comic-guide/SKILL.md) | 漫画风格图解：内容分析、分镜脚本、角色设定、图像提示词与 AI 出图，支持 10 种画风 |

总计 9 个入口：6 核心、1 领域、2 专题。专题不自动进入核心计划，平台方法由对应入口按需引用，不再维护重复 Skill。

未注册的开发中目录仍由结构校验和全量 catalog 发现；准入规则见 [CONTRIBUTING.md](../CONTRIBUTING.md)。不宜入库的本地专用 Skill（例如带内网入口地址的授权管理）放在已忽略的 `local-skills/`，不注册、不进索引，本地加载链接指向该目录。

## 维护结构

```text
skills/
└── skill-name/
    ├── SKILL.md
    ├── .skillignore
    ├── scripts/       # 可选
    ├── references/    # 可选
    ├── templates/     # 可选
    ├── examples/      # 可选
    ├── assets/        # 可选
    ├── NOTICE.md      # 可选，改编自外部来源时保留许可证声明
    └── agents/        # 可选，agents/openai.yaml 提供部分客户端的显示名与默认提示
```

目录名与 `SKILL.md` 的 name 一致；本地加载链接到这里的源目录。新增或改名遵循[命名规则](../CONTRIBUTING.md#命名规则)。修改后运行 `make catalog`、`make check`。
