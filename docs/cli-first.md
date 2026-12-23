# CLI 优先与平台工具清单

本页统一管理日常平台的 CLI、对应 Skill、认证方式和浏览器兜底边界。默认先走 CLI，CLI 不足时用平台原始 API，最后才用浏览器。

## 1. 原则

1. **CLI 优先。** 先查 `command -v <cli>` 和 `<cli> --help`，有对应 Skill 先 `Use Skill`。Codebase / MR 的查询、创建、改描述、评论、回复、resolve、CI 查看/重跑、关闭/重开、审批、合并一律先用 `bytedcli codebase mr ...`（或 `bytedcli codebase api`），不得用浏览器代替已可用的 CLI/API 能力。
2. **原始 API 次之。** CLI 没有的能力，优先用 `bytedcli <platform> api` 或平台 OpenAPI，再考虑浏览器。
3. **浏览器兜底。** 仅当 CLI 和原始 API 都没有对应能力，或遇到 UI 专属可视化、拖拽排版、CAPTCHA/step-up 认证、最终视觉核验时才使用；兜底前必须说明 CLI/API 具体缺哪项能力并记录原因，操作后回读证据。能用 CLI 完成的操作（包括内部代码平台的 MR 读写、评论线程 resolve、关闭/重开、重试 CI）禁止默认走浏览器。
4. **先只读，再写入。** 写操作先 `--dry-run`；高风险写、生产、权限和不可逆动作按授权执行，不擅自 `--yes`。
5. **机器读取用 JSON。** 统一 `--json` / `--jq`，不抓自然语言输出。
6. **不打印凭据。** token、AK/SK、cookie、密码只通过 CLI 自身管理，不进入对话、文档或日志。
7. **慢操作先降级到平台接口。** 浏览器多步点击慢且易漂移；MR 状态、评论线程、CI 日志等优先一次 `--json` 读回，禁止用浏览器轮询替代 CLI。

## 2. 平台与 CLI 对照

| 场景 / 平台 | CLI / Skill | 当前状态 | 主要能力 | 浏览器兜底 |
| :--- | :--- | :--- | :--- | :--- |
| Codebase 仓库、MR、评论、CI | `bytedcli codebase`；独立 CLI `codebase`；`Use Skill: bits-code-guard` | 已安装且可用 | `mr list/get/status/activity/diff/files/checks/create/update/close/reopen/review/merge`、`mr comment list/create/reply/resolve`、`search`、`pipeline`、`permission`、原始 `api` | UI 专属渲染、CLI 与原始 API 都未暴露的字段、step-up 登录 |
| DevX / Meego 需求联调、泳道、发布单 | `devx-cli`；`Use Skill: devx-skill` | 已安装 | product、env、module、release-train、dev-task、requirement-delivery、meego-lane、delivery、sql | 复杂表单、审批人选择、可视化页面 |
| 飞书文档、表格、IM、日历、任务、审批、知识库 | `lark-cli`；`Use Skill: lark-doc / lark-sheets / lark-im / lark-calendar / lark-task / lark-approval / lark-wiki / lark-base` | 已安装 | 文档、表格、消息、群聊、日历、任务、审批、知识库、云盘、幻灯片 | 拖拽排版、画板、复杂权限 UI |
| DataLeap / Dorado 数据开发、Notebook、资源、表、Schema、DTS、质量、治理 | `leapcli`；`Use Skill: leap-dev-pub / leap-ops-pub / leap-notebook / leap-resource / leap-data-quality-pub / leap-govern-pub / leap-baseline-pub / dts-task-creator-v2` | 已安装 | task、node、notebook、resource、table、schema、dts、data-quality、baseline、govern-item、queue | 原生调度页面、公开 Skill 范围外的运行态操作 |
| BI / 行为分析 / AB / 元数据权限 / SQL / Agent 分析 | `Use Skill: data-cli` 路由；`aeolus`、`magibook`、`brain-cli coral` / `bytedcli coral`、`data-app-builder`；`tea`、`libra-cli`、`era-cli` 未装 | 部分安装 | 看板/数据集、事件/漏斗/留存、AB 实验、元数据与权限、adhoc SQL、数据应用、ERA Trace | 可视化拖拽、图表样式、复杂权限申请 |
| 监控、日志、指标、APM、GenAI Trace | `argos`；`Use Skill: argos / argos-tools` | 已安装 | 日志、Metrics、告警、APM、GenAI Trace、RCA | 大盘编辑、复杂可视化 |
| ByteCloud 数据库 ByteRDS / ByteDoc / ByteRedis | `db-cli`；`Use Skill: TRAE-database-toolbox` | 已安装 | 只读 SQL、Schema、诊断、工单 | 高风险 DML/DDL 必须工单；管理页面 |
| ByteCloud 资源与平台（BAM/AGW/TCE/TCC/SCM/Log/TOS/ByteGate/BPM/Cloud Ticket 等） | `bytedcli` 子命令 | 已安装 | 网关、发布、配置、对象存储、工单、审批、日志 | 复杂 UI、高风险写需授权 |
| 后端泳道发布（ByteCli 轨道） | `Use Skill: deployment-recognize → scm-build → backend-env-deploy` | 按需加载 | 服务识别、SCM 不可变版本、后端环境泳道部署与命中 | 无固定二进制；参数以各 Skill 当前 schema 为准 |
| GitHub | `gh`；`Use Skill: gh-cli` | 已安装 | repo、PR、issue、Actions、release | GitHub 设置类 UI |
| ByteTech 文章 | `bytetech-article`（curl + `agentbuddy get-jwt`） | API 可用 | 搜索、详情、热门榜单 | 需登录的专题页、浏览器专属内容 |
| 火山引擎 | `ve`；`Use Skill: volcengine-cli` | 未安装 | ECS、VPC、RDS、Redis、TOS、Ark、日志 | 火山控制台 |
| Bits 研发流程 | `bytedcli bits`（全局 `bits` 未安装） | 已安装 via bytedcli | pipeline、develop、client、release、test、日志 | Bits UI 专属操作 |

补充：

- `data-cli` 是路由 Skill，不是单一二进制；真正执行要加载对应模块 Skill 并使用模块 CLI。
- ByteCli 轨道同样没有固定二进制，按 [bytecli-lane-release.md](../skills/dev-agentnative-delivery/references/bytecli-lane-release.md) 的 `deployment-recognize → scm-build → backend-env-deploy` 顺序加载。
- `bits-code-guard` 内置 `codebase.py`，适合评审；日常 MR/评论查询优先用 `bytedcli codebase`。
- 生成文件、平台 UI 专属字段和登录挑战不要用脚本硬绕。

## 3. 认证与检查

| CLI | 检查 | 登录 / 初始化 |
| :--- | :--- | :--- |
| `bytedcli` | `bytedcli auth status` | `bytedcli auth login` |
| `devx-cli` | `devx-cli --version`；`devx-cli product list --page 1 --size 1 --json` | 先 `bytedcli auth login`，再 `devx-cli init` |
| `lark-cli` | `lark-cli auth status --json` | `lark-cli auth login`；当前环境凭据由插件外部注入，状态可能显示 `EXTERNAL` |
| `leapcli` | `leapcli auth status` | `leapcli auth login` |
| `argos` | `argos auth status` | `argos auth login -e cn`；首次检查可能超过 10 秒 |
| `db-cli` | `db-cli auth status` | 按 CLI 提示完成登录 |
| `gh` | `gh auth status` | `gh auth login` |
| `ve` | `ve sts GetCallerIdentity` | 按 `volcengine-cli` Skill 的认证说明 |
| `agentbuddy` | `agentbuddy get-jwt` / `agentbuddy get-codebase-jwt` | 按 AgentBuddy 登录提示 |

统一检查入口：

```bash
make cli-check
```

该命令只读检查 CLI 是否存在、版本和认证状态，不打印 token，不修改配置。需要机器可读结果时使用 `python3 scripts/cli_doctor.py --json`。

`EXTERNAL` 表示凭据由 TRAE 插件或运行环境注入，CLI 本身不管理登录；不要读取或复制 token 文件，用一次只读平台调用验证实际可用性。

## 4. 定期同步与更新

建议节奏：

| 频率 | 动作 |
| :--- | :--- |
| 每个任务开始前 | 只检查本任务相关 CLI 的 `auth status`；缺认证先登录，不直接转浏览器 |
| 每周 | `make cli-check`，确认安装、版本和认证没有漂移 |
| 每月 | 检查各 CLI 是否有新版本；经确认后更新，并回读版本 |
| 能力变化时 | 新增/删除平台或 CLI 能力后，同步更新本页和 `scripts/cli_doctor.py` 的清单 |

已配置 TRAE 定时任务「日常平台 CLI 定时体检」：每周一 09:00 运行 `make cli-check`，只读检查安装、版本和认证，不自动更新 CLI，不修改仓库文件。

常用更新检查：

```bash
bytedcli --version
bytedcli self update          # 更新前先确认当前版本和变更
lark-cli update --check       # 只检查
leapcli self update --check   # 只检查
argos update                  # 更新前确认版本
db-cli update                 # 按 CLI 提示
devx-cli --version            # devx-cli 默认自动升级
gh --version                  # 通过包管理器升级
```

约束：

- 不在后台静默自动升级；先检查、确认影响后再更新。
- `lark-cli update` 属于高风险写，按 CLI 提示和授权执行。
- 更新后重新执行 `make cli-check`，并记录实际版本。
- 认证失效时先重新登录；不要把 token 写入文档或提交到仓库。
- 本文与 `scripts/cli_doctor.py` 是同一份维护源；新增 CLI 时两处一起改。

## 5. Codebase 常用路径

```bash
bytedcli auth status
bytedcli --json codebase mr status <MR号> -R <org>/<repo>   # 汇总：CI、review、未解决评论

# 已合并 MR 列表，支持分页和标题过滤
bytedcli codebase mr list --state merged -R <org>/<repo> --page-size 100 --json
bytedcli codebase mr list --state merged -R <org>/<repo> --title gitee --json

# MR 详情、动态、文件、检查
bytedcli codebase mr get <MR号> -R <org>/<repo> --json
bytedcli codebase mr activity <MR号> -R <org>/<repo> --json
bytedcli codebase mr files <MR号> -R <org>/<repo> --json
bytedcli codebase mr checks mr <MR号> -R <org>/<repo> --json

# 创建 / 更新 MR（长描述用 -F 读 Markdown 文件）
bytedcli codebase mr create -R <org>/<repo> --head <分支> --base <目标分支> --title "<标题>" -F <描述.md>
bytedcli codebase mr update <MR号> -R <org>/<repo> --title "<标题>" -F <描述.md>

# 评论、回复与解决线程
bytedcli codebase mr comment list <MR号> -R <org>/<repo> --json
bytedcli codebase mr comment create <MR号> -R <org>/<repo> -F <评论.md>
bytedcli codebase mr comment reply <MR号> -R <org>/<repo> --thread-id <thread-id> -F <回复.md>
bytedcli codebase mr comment resolve -R <org>/<repo> --thread-id <thread-id> --resolve-reason fixed

# 关闭/重开/审批
bytedcli codebase mr close <MR号> -R <org>/<repo>
bytedcli codebase mr reopen <MR号> -R <org>/<repo>
bytedcli codebase mr review <MR号> -R <org>/<repo> --approve --body "LGTM"
```

MR 状态、评论列表优先用 `mr status --json` / `mr comment list --json`；字段不足时用 `bytedcli codebase api` 调原始接口；仅当 CLI 与原始 API 都无法满足时才用浏览器，并记录缺口。`glab` 若 token 失效先修复认证，不能用浏览器替代；`devx-cli` 只管 DevX 任务/火车/发布，不做 MR 操作。

**DevX 发布前 MR 门禁**：进入 `devx-cli` 构建、泳道发布或发布单前，按 [DevX 泳道发布](../skills/dev-agentnative-delivery/references/devx-lane-release-retest.md) 第 1A、1B 节无缓存核对全部关联 MR，并只发一张联合发布单。核对用 `bytedcli --json codebase mr status <MR> -R <repo> --compact` 与 `bytedcli --json codebase mr comment list <MR> -R <repo> --status open`；未满足不调用 `devx-cli`，用户说“发泳道测试”也不豁免。

## 6. 数据平台路由

先 `Use Skill: data-cli`，再按目标加载模块：

| 目标 | 模块 / CLI |
| :--- | :--- |
| 风神看板、图表、数据集 | `Use Skill: data-cli` → `aeolus` |
| 数据报告 / 数据应用 | `Use Skill: data-cli` → `data-app-builder` |
| DataLeap / Dorado 任务、Notebook、资源 | `Use Skill: data-cli` → `leapcli` |
| 行为分析、事件、漏斗、留存 | `Use Skill: data-cli` → `tea` |
| 元数据、表/列权限、审批 | `Use Skill: data-cli` → `brain-cli coral` / `bytedcli coral` |
| AB 实验 | `Use Skill: data-cli` → `libra-cli` |
| Magibook adhoc SQL | `Use Skill: data-cli` → `magibook` |
| Agent Trace / Session / 评估 | `Use Skill: data-cli` → `era-cli` |

`tea`、`libra-cli`、`era-cli` 未安装时，先按对应模块 Skill 的安装说明处理，不要直接转浏览器。

## 7. 浏览器兜底清单

默认不打开浏览器；只有以下情况才允许使用，且必须先说明 CLI/API 具体缺哪项能力：

- CLI 没有对应能力，且原始 API 也不可用（例如页面专属操作，不是“没查 CLI 就打开浏览器”）。
- UI 专属可视化、拖拽、画板、复杂表格排版。
- 登录、CAPTCHA、MFA、step-up 认证等必须人工完成的步骤。
- 需要最终视觉核验，CLI 无法证明页面实际呈现。
- 平台功能只在 Web 端暴露，且没有可调用接口。

明确禁止：MR 查询/创建/改描述/评论/回复/resolve/关闭/重开、CI 状态与失败查询、审批等已有 `bytedcli codebase mr ...` 或 `bytedcli codebase api` 能力时改用浏览器；也禁止用浏览器轮询 MR/CI 状态。

兜底时记录：目标 URL、为什么 CLI/API 不可用、执行了什么、回读了什么证据。

## 8. 维护规则

- 新增平台或 CLI：更新本页表格、认证入口、更新命令和 `scripts/cli_doctor.py`。
- CLI 命令变化：先运行 `--help` 核对，再更新示例，不凭记忆写参数。
- 认证方式变化：更新认证表和 `cli_doctor.py` 的检查命令。
- 浏览器兜底场景变化：更新第 7 节。
- 本文不保存 token、AK/SK、cookie、密码、真实账号或个人聊天原文。
