# ai-dev-workflow

AI 开发工作流：从需求与方案，到实现、独立审核、MR、环境验收、合并发布、恢复和持续改进。

本仓以 AI 开发工作流程为主线：方法、Skill、CLI、阶段门禁与平台适配；工作内容与上下文库在 [`work-context/`](work-context/README.md)，存放项目资料、指标口径、E2E 与评测实现细节、领域研究资料。

工作请求按分类进入各自入口：`agentnative`（DeliveryAI / AgentNative）用 [dev-agentnative-delivery](skills/dev-agentnative-delivery/SKILL.md)，`charts`（图表、指标、数仓与 BI）用 [dev-charts-delivery](skills/dev-charts-delivery/SKILL.md)。两个入口各自裁决本分类的授权、状态与交付结论，互不依赖；其他能力统一登记并按需加载。所有 Skill 保持扁平目录和唯一维护源。

[Skill 导航](skills/README.md)共有 9 个入口：6 个核心、1 个领域、2 个专题。DevX/Meego 等平台方法由对应入口按需引用，专题只在对应场景加载。

## 开始使用

开发前按分类读取[AgentNative / DeliveryAI 项目背景](docs/project-backgrounds/agentnative.md)或[图表 / Insights 项目背景](docs/project-backgrounds/charts.md)，获取产品与工程背景、用户偏好、已确认纠偏和受控资料导航；再回读目标仓库与当前需求正本。背景资料不代替实时平台事实或扩大授权。

接手以前处理过的工作项或 MR 时，以当前需求正本、目标仓库和平台回读为准，区分留存结论、当前状态和本次可重跑的本地检查。

拆任务、安排并行工作和任务收尾复盘时，按[工作项模板](templates/work-item.md)补齐前置依赖、验收证据和人工介入点，并根据实际问题改进导航、检查或规则。

| 请求 | 模式 | 默认范围 |
|---|---|---|
| 开发功能 | `feature` | 方案、实现、审核、MR、非生产验收 |
| 修复问题 | `bugfix` | 增加诊断、复现与根因反例 |
| 修 review / 闭环评论 | `review` | 修改、验证、MR 闭环与适用的环境验收 |
| 查看代码 / MR / 状态 | `read-only` | 只读取证，不能改代码、评论、构建或部署 |
| 发布已有版本 | `release` | 固定版本、审核证据回读、环境验证与发布观察；不改代码 |

计划是阶段导航，不是动作授权；工作项草稿使用[工作项模板](templates/work-item.md)。单仓单模块、不改公共接口/权限/数据/发布配置的小改按 dev-agentnative-delivery 的「小改短链」执行，跳过方案文档和单独环境验收，仓库门禁与审核不减免。

需要 Python 3.9+，工作流工具仅使用标准库：

```bash
make workflow                                 # 默认开发计划：feature / local
make workflow MODE=bugfix ADAPTER=github       # Bug 修复与 GitHub PR
make workflow MODE=review ADAPTER=devx         # 修评论与 DevX 联调
make workflow MODE=read-only ADAPTER=github    # 只读取证
make workflow MODE=release ADAPTER=github      # 发布已固定版本
make workflow CATEGORY=agentnative MODE=bugfix ADAPTER=devx
make workflow CATEGORY=charts ADAPTER=data SCOPE=LOCAL_PACKAGE ASSET=chart
```

计划包含阶段顺序、必需 Skill、按需能力和契约路径。让 Agent 先读取目标仓库的 `AGENTS.md`、计划入口和对应契约，再按任务授权执行。按需 Skill 只在其触发条件成立时加载；并非每次开发都要进行 MVP 设计或多轮追问。

省略 `CATEGORY` 保留旧共享计划，不默默代入某个项目；执行前按用户意图和目标仓库分类。`ASSET` 只给出影响核对的起点，实际依赖变更时须扩展领域阶段。`LOCAL_PACKAGE` 仅交付约定的本地材料与验证，不能代替用户要求的原生运行、同步或线上验收。AgentNative 分类与 CLI 动作协议见[分类与集成契约](skills/dev-agentnative-delivery/references/work-categories-and-cli.md)，图表见 [dev-charts-delivery](skills/dev-charts-delivery/SKILL.md)。

`local` 提供本地流程发现；进入 MR 和环境阶段前需确认真实平台入口，不支持既有版本发布模式。`review` 表示修改并闭环评论；只想查看审核情况用 `read-only`。开发与修复默认止于已授权的非生产验收；合并、上线和生产动作仍遵守对应入口 Skill 的范围、审批和版本门禁。

CLI 只生成和校验离线计划，不调用模型或 Skill，不执行 Git 写入、平台发布或终态判定。JSON 输出可供其他工具读取：

```bash
python3 scripts/workflow.py plan --mode bugfix --adapter devx --format json
python3 scripts/workflow.py plan --category charts --adapter data --asset chart --scope LOCAL_PACKAGE --format json
python3 scripts/workflow.py doctor --category charts --adapter data --format json
```

计划返回类型化能力、官方执行来源、动作授权与独立回读契约；当前 Agent 加载官方 Skill 后按 help/schema 执行。`doctor` 只检查本地 PATH，身份、权限和具体目标支持保持 `UNKNOWN`，不调用平台接口。数据与代码托管平台可分别生成同分类计划，按动作提供方组合。

资料增量刷新和真实任务成效也通过同一入口使用：

```bash
python3 scripts/workflow.py context-check --input /path/to/context-refresh.json --format json
python3 scripts/workflow.py measure --input /path/to/delivery-measurements.json --format json
```

输入从唯一需求正本与证据包脱敏导出，保存在仓库外；[来源模板](templates/context-refresh.json)和[测量模板](templates/delivery-measurements.json)为明显虚构示例。前者只查来源元数据、覆盖、过期与版本变化，不读取平台或推进水位；后者分别汇总受理到检查点、用户提出到交付完成的耗时，并列出失败和阻塞数，缺少提出时间就留空，本地或合成样本不计成效。不承诺后台监听或自动发送消息。具体规则见[资料治理](skills/dev-agentnative-delivery/references/knowledge-governance.md)第 8 节和[成效评测](skills/dev-agentnative-delivery/references/regression-evaluation.md)第 6 节。

## 项目结构

按需读取三层：本页只负责导航；`SKILL.md` 说明阶段与门槛；遇到具体动作后再打开该阶段的 `references/`，照现有命令卡和模板执行。项目背景与成功路径按问题查阅，不在开工时整批加载。规则在对应层只维护一份。

```text
workflows/                 # 任务模式、阶段组合、技能角色与契约指针
adapters/                  # local / GitHub / DevX / ByteCli / data 平台契约
src/ai_workflow/           # 标准库离线注册、计划与评测实现
skills/                    # 唯一维护源，路径保持扁平
  <skill-name>/
    SKILL.md               # 主流程与元数据
    references/            # 按需细节
    scripts/               # 确定性操作
evals/                     # 离线路由情景与真实交付评测规范
docs/
  architecture.md          # 架构与单一事实源
  cli-first.md             # CLI 优先与平台工具
  project-backgrounds/     # agentnative / charts 背景与检查清单
  research/                # 开源参考与领域实践研究
work-context/              # 工作内容与上下文库：项目介绍、指标口径、评测 / E2E 实现细节、研究资料
trae/                      # TRAE 全局规则；durable memory 仅本机保存
templates/                 # Skill 模板与工作项契约
scripts/                   # CLI 兼容入口、索引与仓库校验
tests/                     # 工具公开行为测试
catalog.yaml               # 全量 Skill 生成索引
.github/workflows/         # CI 结构、测试、路由评测与敏感信息扫描
```

专题与未注册目录不会自动进入核心计划。新增或重命名 Skill 先查[命名规则](CONTRIBUTING.md#命名规则)，再运行项目门禁。

## TRAE 规则与记忆同步

仓库在 `trae/user_rules/` 保留 TRAE 全局规则。个人 durable memory 只保存在本机 `~/.trae-cn` 和本地忽略目录，不进入公开仓库；`make trae-check` / `make trae-sync` 仍可在本机同步规则与记忆：

```bash
make trae-check   # 只检查漂移，不写入
make trae-sync    # 单侧变化自动同步；两侧都改会停止
```

`make check` 已包含 `trae-check`；没有 TRAE 环境的 CI 会自动跳过。公开仓库只提交 `user_rules`，个人画像和项目记忆留在本机；不同步 topics/session 历史、聊天原文或密钥。文件映射与冲突处理见 [trae/README.md](trae/README.md)。

## CLI 优先

日常平台操作先查 [CLI 优先与平台工具](docs/cli-first.md)：优先用 CLI，原始 API 次之，浏览器只做兜底。检查本地 CLI 安装、版本和认证：

```bash
make cli-check
```

## 工程门禁

修改后依次执行：

```bash
make catalog
make check
```

`make check` 执行 Skill 结构、工具测试、全量索引、工作流注册、离线情景、Python 语法、收藏夹校验和 TRAE 同步漂移校验。`make validate` 也检查 `SKILL.md` 和 `references/` 中的本地相对文件链接，断链会显示文件与行号。本机安装 Gitleaks 时同时扫描 Git 历史与当前目录。提交前必须完成敏感信息扫描，CI 在 push/PR 时重复校验并强制运行 Gitleaks。`make workflow-check` 与 `make eval` 可单独执行；离线通过不等于真实平台、独立审核或 E2E 通过。

继续阅读：[架构](docs/architecture.md)、[CLI 优先与平台工具](docs/cli-first.md)、[贡献规范](CONTRIBUTING.md)、[安全要求](SECURITY.md)。

## 开源参考

优先借鉴 [Superpowers](https://github.com/obra/superpowers) 的能力组合、[Spec Kit](https://github.com/github/spec-kit) 的多流程与集成分离、[OpenSpec](https://github.com/Fission-AI/OpenSpec) 的变更产物。执行器参考 [Codex](https://github.com/openai/codex)、[OpenHands SDK](https://github.com/OpenHands/software-agent-sdk) 和 [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)。

研究资料按工作流环节分为 7 类，入口见 [AI 开发工作流研究索引](docs/research/README.md)。已核对的能力、许可证、维护状态与采用边界见 [开源研究](docs/research/ai-development-workflows.md)；本地引用门禁的实现取舍见[开源案例对照](docs/research/local-reference-checks.md)；AI 编程规范类来源与映射见 [AI 编程规范参考](docs/research/ai-coding-standards.md)；Agent Plan 的成本控制、模型评测与上下文工程实践见 [Agent Plan 成本与模型评测研究](docs/research/agent-plan-cost-and-model-eval.md) 与 [第二轮实践补编](docs/research/agent-workflow-practice-2026-12.md)；Agent 开发的分层、生产架构与高频问题见 [Agent 开发知识地图](docs/research/agent-development-knowledge-map.md)；系统学习路线、课程清单与面试准备见 [Agent 体系学习地图](docs/research/agent-learning-roadmap.md) 和 [《Agent 工程体系》全书](work-context/docs/book/README.md)。研究资料按需人工更新，不自动定时提交。
