# AI 编程规范参考

核对日期：2026-11-25。范围是约束 AI 写代码行为的规范类资料：仓库级 Agent 指令、行为纪律、依赖与安全规则，以及公司内部已成文的规范。只记录公开页面/文档自述的能力与规则，未在本仓库执行第三方工具或复现其效果数据。

## 选择依据

按三条筛：能不能落成仓库里可检查的规则；是否只约束行为而不引入新的运行时依赖；是否和已有的 `AGENTS.md`、lint、CI 门禁分工清楚。Star 数、下载量只在"这东西有没有人真用"的意义上作线索，不当质量证据。

## 一、仓库级 Agent 指令

| 来源 | 核心规则 | 可借鉴 | 边界 |
|---|---|---|---|
| [agents.md](https://agents.md/) | 给 Agent 看的 README；建议段落为项目概览、构建与测试命令、代码风格、测试说明、安全注意事项；README 给人类，AGENTS.md 给 Agent | 单一入口、段落固定、命令必须可执行 | 无强制字段，写多写少全凭作者；写长了照样被忽略 |
| [OpenAI 成立 Agentic AI Foundation](https://openai.com/index/agentic-ai-foundation/) | AGENTS.md 已捐给 Linux 基金会下的 AAIF，Anthropic、Block 共同发起，Google、Microsoft、AWS 等支持 | 跨工具复用同一份文件，别为每个编辑器维护一套 | 托管方变了不等于所有工具都已完整支持 |
| [Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices) | `CLAUDE.md` 每次会话自动读入；文件过长会让重要规则"被忽略一半"，要求狠心删；两次纠正无效就重开会话重写提示；给出验证手段（测试、脚本、截图），验证不了就别发 | "写长了等于没写"；规则要配可执行的检查；reviewer 用只读子 Agent | 是 Claude Code 的用法，不能直接当通用平台契约 |
| [Anthropic 工程博客](https://www.anthropic.com/engineering/claude-code-best-practices) | `CLAUDE.md` 适合放常用命令、核心文件、代码风格、测试说明、分支与合并习惯、环境配置、项目特有的坑 | 段落清单可直接对照自己的仓库 | 早期文章，具体功能以当前文档为准 |

## 二、行为纪律（约束"写多少、改哪里"）

| 来源 | 核心规则 | 可借鉴 | 边界 |
|---|---|---|---|
| [andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills)（社区整理，非 Karpathy 或 Anthropic 官方发布） | 四原则：先想再写（说出假设、歧义摆出来、不清楚就停）；最少代码（不写没要求的功能、不为一次性代码造抽象、200 行能写成 50 行就重写）；外科手术式改动（只碰任务需要的，顺手发现的死代码只提不删）；目标驱动（把任务变成可验证的检查，循环到通过） | 四条正好对应本项目"最小改动 + 产物纪律"，可直接写进仓库 AGENTS | 社区项目，star 数在不同镜像与统计口径下差异很大；不复制整份文件 |
| [OpenAI GPT-5 prompting guide](https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_prompting_guide/) | 增量改动要"融入"既有代码库风格与设计标准；在根因处修，不在表面打补丁；无关的 bug 和坏测试不归本次管 | "按仓库现状写，不按通用最佳实践写"；无关问题只记录不顺手修 | 是提示词指南，不构成工程门禁 |
| [Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices) | 常见失败模式：反复纠正、`CLAUDE.md` 过度指定、信任但没验证、无边界探索 | 把这四类失败写进评审清单，比加规则更有效 | 同上，平台相关 |

## 三、依赖与供应链

| 来源 | 核心规则 | 可借鉴 | 边界 |
|---|---|---|---|
| [CSA：Slopsquatting 研究说明](https://labs.cloudsecurityalliance.org/wp-content/uploads/2026/04/CSA_research_note_slopsquatting-ai-supply-chain_20260419-csa-styled-1.pdf) | 模型会编出不存在的包名，攻击者抢注后由 Agent 或开发者装进流水线。建议：锁文件固定版本 + 校验哈希；禁止 Agent 未经人工审核或白名单直接安装依赖；采用前到目标 registry 核对发布者与注册时间；AI 参与的项目要求 SBOM | 新增依赖必须核对真实存在与维护方，不凭模型记忆装包 | 报告给的是防护建议，具体阈值与工具要按公司安全规范落地 |
| [CSA 研究页](https://labs.cloudsecurityalliance.org/research/csa-research-note-ai-agents-software-supply-chain-risk-20260/) | 2.23M 样本中 19.7% 含编造包名，共 205,474 个；开源模型平均 21.7%，商用模型 5.2%；同一提示跑十次有 43% 的编造名每次复现 | 编造名会稳定复现，所以"这次没报错"不代表安全 | 样本与方法以原报告为准，引用时带口径 |

## 四、内部规范摘要（来源不公开）

| 文档 | 抓到的规则 | 对本项目的用法 |
|---|---|---|
| 团队 AI Coding 规范（受控内部资料，不公开） | 技术方案章节化（方案选型要 2–3 个方案写最强论据与代价）；分支/MR/评审三层；commit 用 Conventional Commits 并写"改了什么、为什么"；500 行以上要说明为什么不拆 | 对照 `dev-plan` 与 `review-checklist` 的选型、提交信息部分 |
| 前端代码合入规范（受控内部资料，不公开） | 提交前自查完整 diff、删调试代码与"生成垃圾"；混入无关格式化/重构/生成代码可退回；AI 生成代码不能作为缺测试的理由 | `change-scope-and-artifacts` 与 `repo-agents-min` 的直接来源 |
| 内部 AI 编码限制（受控内部资料，不公开） | 仓库级归属与命名规则；最小改动原则；AI 提交前自检清单 | 仓库有强目录约定时的模板 |
| AI Native 仓库改造调研（受控内部资料，不公开） | 刚性规范交给 lint，柔性规范才写 AGENTS；`AGENTS.md` 二三十行，只写代码推不出来的东西；spec 用完归档不入库 | `repo-agents-min` 的"只写能改变行为"原则 |
| AI 辅助数据架构迁移（受控内部资料，不公开） | 反"AI 式过度封装"：只在有明确复用场景时抽组件/工具；每个任务保持最小闭环 | `change-scope-and-artifacts` 第 7 节失守表 |

## 五、映射到本仓库

| 要点 | 落在哪 | 状态 |
|---|---|---|
| 最小代码、不写推测性功能 | `change-scope-and-artifacts.md` 第 0、4 节 | 已落地 |
| 外科手术式改动、只碰任务需要的文件 | 同上第 4 节 + `SKILL.md` 阶段 3 | 已落地 |
| 目标驱动、先定可验证的检查 | `dev-tdd/SKILL.md`、`SKILL.md` 阶段 3 | 已落地 |
| 仓库级 AGENTS 片段 | `templates/repo-agents-min.md` | 已落地 |
| 先想再写：假设与歧义摆出来 | `dev-plan/SKILL.md` 的"歧义先摆" | 已落地 |
| 依赖真实性与安装白名单 | `change-scope-and-artifacts.md` 第 2 节、`repo-agents-min.md` | 已落地 |
| `CLAUDE.md` 过长失效 | `repo-agents-min.md` 页首篇幅要求 | 已落地 |
| 上下文是预算，同一问题纠正两次就重开 | `execution-recovery-and-hitl.md` 第 4 节 | 已落地 |
| 对抗式复核：reviewer 拿证据反驳，不只确认 | `ai-review-and-risk.md` 第 2 节 | 已落地 |
| 零例外规则交给 lint / CI / hook | `repo-agents-min.md` 页首 | 已落地 |
| 产物范围不靠口头，交给确定性检查 | `scripts/check_diff_scope.py` | 已落地 |

## 六、暂不采纳

- **整套第三方 `CLAUDE.md` / 规则包直接复制**：规则要匹配本仓库命令和目录，抄来的是别人的假设。
- **500 行通用风格指南**：常量、命名、格式这类能 lint 的交给 lint，写进 AGENTS 只会稀释真正的约束。
- **让 Agent 自主安装依赖**：与 CSA 建议相反，也让授权边界失控。
- **为每个编辑器维护一份规则**：应以一份 `AGENTS.md` 为正本，其余用符号链接或生成。

## 七、下一步优先级

1. 用真实任务观察"歧义先摆"和"纠正两次换上下文"是否真的降低返工；有反例再调措辞，不加新规则。
2. 只读 reviewer 子 Agent 的评审姿态与工具边界已写进 `ai-review-and-risk.md`；是否真的起一个独立子 Agent，等两轮真实任务后再定。
3. 如果多于一个仓库复用 `repo-agents-min.md`，把它做成可同步的单一源，避免各仓 `AGENTS.md` 各自漂移。

## 来源

- [agents.md](https://agents.md/)；[OpenAI 成立 Agentic AI Foundation 并捐出 AGENTS.md](https://openai.com/index/agentic-ai-foundation/)。
- [Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices)；[Anthropic：Claude Code Best Practices](https://www.anthropic.com/engineering/claude-code-best-practices)。
- [andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills)；[社区整理的四原则说明](https://www.claudecodeclub.ai/free-resources/karpathy-claude-md-file)。
- [OpenAI GPT-5 prompting guide](https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_prompting_guide/)。
- [CSA slopsquatting 研究说明（PDF）](https://labs.cloudsecurityalliance.org/wp-content/uploads/2026/04/CSA_research_note_slopsquatting-ai-supply-chain_20260419-csa-styled-1.pdf)；[CSA 研究页](https://labs.cloudsecurityalliance.org/research/csa-research-note-ai-agents-software-supply-chain-risk-20260/)。
