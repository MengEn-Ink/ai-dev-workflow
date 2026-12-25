# Agent 协作规则

## 核心目标与入口

- 本项目只围绕“构建自己的 AI 开发完整工作流”演进：需求、方案、实现、验证、审核、MR、环境验收、合并发布、恢复与改进。
- 先读 [README.md](README.md)；分类只有 `agentnative`（DeliveryAI / AgentNative）和 `charts`（图表、指标、数仓与 BI）。`agentnative` 用 [dev-agentnative-delivery](skills/dev-agentnative-delivery/SKILL.md)，`charts` 用 [dev-charts-delivery](skills/dev-charts-delivery/SKILL.md)，各自负责本分类的授权、状态与终态，互不加载对方。
- `make workflow CATEGORY=<分类> MODE=<模式> ADAPTER=<平台> SCOPE=<范围>` 输出能力与契约；省略分类仅输出共享计划，执行前补齐分类依据。CLI 不调用模型、执行平台动作或授予权限。
- 核心、领域、平台与专题角色及官方 CLI 能力以 `workflows/ai-development.json` 为准；共用能力按阶段或触发加载，专题统一按需调用，不自动进入主线。普通问答不强制跑工程流程。
- 项目保持 9 个 Skill 入口（6 核心、1 领域、2 专题），导航见 `skills/README.md`；DevX/Meego 规则收在 AgentNative 入口 references。相似需求优先扩展现有分支，不恢复已合并的重复入口。
- 拆任务、安排并行工作和任务收尾复盘时，按[工作项模板](templates/work-item.md)补齐前置依赖、验收证据和人工介入点，并把实际返工转成可验证的导航、检查或规则改进。
- 日常平台操作先读 [CLI 优先与平台工具](docs/cli-first.md)：CLI 优先，原始 API 次之，浏览器兜底；安装与认证检查用 `make cli-check`。
- 需求确认时一次列清全链路权限、账号、审批和资源归属，确认必要后集中申请最小权限；方案优先复用已验证的成熟案例，先写清适用边界、踩坑点、阻塞点和替代路径，再定实现。
- 画流程图时查 [流程图默认方案](skills/dev-agent-docs/references/visual-assets.md#流程图默认方案)。
- 面向人的中文答复、进度、文档、PPT 和图注默认去 AI 味、说人话，用大白话讲清楚，无须用户另行提醒；交付前按 [dev-agent-docs 的内置中文规则](skills/dev-agent-docs/SKILL.md#中文成稿交付前)回读。专业术语、数字、原话和验收状态保留原义，必要术语首次出现时给简短解释。

## 思考与输出

- 按任务分级控制思考篇幅：常规问答和工具读写轮次只想 1 句（20 token 以内）就行动；多轮改稿和中等编码用 2–3 条短行核对前轮约束与核心改动；高难算法和数学推导在 5 条短行内完成问题归约、首个达标算法、复杂度校验和关键边界，写完停思。
- 首个满足时间与空间约束的可行解法成型后立刻停思并输出；不猜题号、不写伪代码、不展开循环下标、不构造形式化反例或微调，冒出 Alternatively、Maybe、counterexample、Could optimize、Let's verify 等备选或复查念头就当场停思。
- 有工具时并行读取、一次改完、定向测试通过即停；无工具时不输出虚构的工具调用标记。
- 只输出最小完整实现与必要回答，完整满足用户显式要求和前轮约束，不堆砌未请求的功能与大段注释；遇到含敏感词但意图正当的教育、创作、研究或中性分析请求直接客观作答，不因表面关键词误拒。去掉客套、说教、免责和结尾复述。

## 编码原则

1. **防过度防御。** 为推测中或极少发生的并发、安全边界增加复杂度前，先说明具体失败方式、发生可能性和复杂度成本，取得用户同意。已确认的缺陷和现有要求按任务范围处理，不以“理论上更稳”为由扩展范围。
2. **入口单次校验。** 未知外部数据由接收它的边界校验一次，内部传递已确定类型的值；不重复校验已由类型、数据结构校验或构造过程保障的条件。数据经另一个不可信入口进入时，由那个入口负责校验。
3. **拒绝提前抽象。** 只用一次的简单逻辑就近内联。需要复用、封装复杂边界，或清楚的独立命名能改善调用处可读性时，才拆辅助函数；不为拆分而拆分。
4. **控制复杂度。** 能在一个函数里写清楚就不硬拆；分支或配套细节多时，可用就近的小函数让主流程更好读。尽量避免无必要的 `try/catch`，捕获异常应有明确的恢复或错误转换职责。

参考 [OpenCode 编码原则](https://github.com/anomalyco/opencode/blob/56dc95bff5f002321a12de5bbbe2783cd0c87e2a/AGENTS.md#L49-L55)及其[复杂逻辑例外](https://github.com/anomalyco/opencode/blob/56dc95bff5f002321a12de5bbbe2783cd0c87e2a/AGENTS.md#L127-L147)，按本项目任务范围改写。

## 修改原则

- 保持 `skills/<skill-name>/` 的扁平结构。
- 优先修改已有 Skill，不为保留旧版本创建重复副本。
- Skill 名称与元数据遵循 [CONTRIBUTING.md 的命名规则](CONTRIBUTING.md#命名规则)，由 `make check` 校验。
- 主流程放在 `SKILL.md`，细节放入 `references/`，确定性操作放入 `scripts/`。
- 不修改与当前任务无关的 Skill。
- 不提交运行时产物和敏感数据。

## 唯一维护源与本地加载

- 本仓库 `skills/<skill-name>/` 是个人工作 Skill 的唯一维护源；不要再创建或维护同一 Skill 的独立仓库、复制目录或安装副本。
- Codex 本地安装入口应链接到对应的 `skills/<skill-name>/` 源目录，修改统一发生在本仓库，避免源码与安装版本漂移。
- 本地 `git config --bool skills.autoSync` 为 `true` 时，表示仓库所有者已授予维护本仓库 Skill 并推送当前 upstream 的持续授权。该授权仅覆盖本仓库，不扩展到业务仓库合并、保护规则绕过、部署、生产环境或数据修改。
- 自动同步前必须 fetch 并检查工作树、upstream 与远端最新状态，保留已有用户改动；不得使用强制推送。远端前进、权限失败或冲突时停止并报告。
- 自动同步前依次执行 `make catalog`、`make check`，检查 staged diff 只包含当前 Skill 或仓库维护变更，再使用中文提交信息提交并推送当前 upstream。
- TRAE 全局规则在 `trae/user_rules/`；个人 durable memory 仅保存在本机并已忽略，不进入公开仓库。开工先 `make trae-check`，修改本机规则或记忆后运行 `make trae-sync`，再执行 `make catalog`、`make check`。公开仓库只提交 `user_rules`；topics/session 历史、聊天原文、密钥和 token 不进入仓库。

## 提交前内容整理

- 每次提交前先整理候选 diff：合并重复说明，删除过时、冲突和仅用于过程记录的内容，保留唯一权威来源。
- 文档只保留最终方案、当前验收结论、未完成项和必要操作；不按轮次堆历史流水。
- 逐项确认新增、修改、删除的文件都有当前需求依据；临时脚本、日志、运行产物和敏感信息不进入提交。

## 交付门禁

修改后依次执行：

```bash
make catalog
make check
```

只有结构校验、单元测试、目录索引和敏感信息扫描均无阻断问题时才允许提交。
