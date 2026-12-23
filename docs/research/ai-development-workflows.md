# AI 开发工作流开源参考

核对日期：2026-11-20。范围是构建个人 AI 开发完整工作流，关注需求、规格、实现、验证、审核、发布、恢复与持续改进。来源为 GitHub 官方仓库 README、维护者文档及仓库 API；下列能力是项目自述，未在本仓库执行第三方模型或比较真实交付效果。

## 选择依据

优先参考可组合的流程、明确的执行与授权边界、可检查的产物，以及对存量项目的适应方式。Star 数与最近 push 仅作为发现和维护线索，不作为可靠性或交付质量证据。采用代码或安装组件时需再次检查具体版本与文件许可证，本轮不复制第三方实现或安装整套框架。

## 重点参考项目

| 项目 | 核对的能力 | 本项目适合借鉴的部分 | 边界 | 仓库许可证 |
|---|---|---|---|---|
| obra/superpowers | 可组合 Skills；需求推演、worktree、计划、TDD、评审与完成前验证 | 小技能与主工作流分离；完成标准；独立审核 | 不机械照搬所有任务都多轮确认或多 Agent 的策略 | MIT |
| github/spec-kit | SDD、缺陷修复、想法评估是独立入口；integration、extension、preset、workflow、overlay | 多任务模式；流程与平台集成分离；规格到收敛的产物链 | 当前版本已不只是固定 SDD 模板，不能沿用旧版印象判断 | MIT |
| Fission-AI/OpenSpec | proposal/spec/design/tasks；探索、应用、归档；共享 store 处于 beta | 变更单元与长期规范分离；存量项目上的渐进采用 | “更轻”是维护者的比较立场；store 的 beta 状态需要保留 | MIT |
| openai/codex | 本地编码 Agent；官方提供非交互执行和安全/审批文档 | 把执行器、环境和权限视作工作流外部能力 | CLI 开源不等于托管产品、模型或所有外围能力都开源 | Apache-2.0 |
| OpenHands/software-agent-sdk | Agent、工具、会话、工作区、事件、Agent Server 与 API | 未来执行器接缝、事件与隔离工作区 | 需要常驻服务或并行调度时再引入；不把控制台当执行内核 | MIT |
| SWE-agent/mini-swe-agent | 简洁 Agent 循环、独立命令执行、线性轨迹、可替换模型与环境 | 保持控制流小；执行轨迹可检查；基线易复现 | Shell 能力不自动提供本项目要求的审批、发布或业务验收 | MIT |
| oil-oil/oil-dev-skills | 六个开发 Skill、任务分级、共用开发约定、CLI 委托、diff 范围采集与治理 | 阶段交接、项目配置与可核验任务范围 | 范围采集 OK、委托进程完成均不代表验收通过；默认委托写权限不能自动继承 | MIT |

这些项目分别从流程组合、规格产物和执行器分层提供相互独立的参考；没有一个项目的 README 足以证明其覆盖本项目全部质量门禁。oil-dev-skills 的交接方式值得借鉴，但范围采集 OK、委托进程完成均不代表验收通过，默认写权限也不能自动继承；当前项目已有分级 Spec，不再新增同义规则。

## 需要修正的旧认识

SWE-agent 的当前 README 明确表示开发重点已经转向 mini-swe-agent，并建议后续默认采用后者。因此 SWE-agent 保留为工具界面与研究历史的参考，不列为新的执行器首选。

OpenHands 当前主仓库介绍 Agent Canvas，负责用户控制面、后端选择和本地编排；执行行为由 software-agent-sdk/Agent Server 承载，调度由 automation 仓库承载。SDK 和 Canvas 的文档对 TypeScript client 的仓库归属表述并不完全一致，本轮不据此确定接入地址；真正接入时应固定版本并核对实际 API/包导出。

OpenSpec 对 Spec Kit 的“重且僵硬”描述属于竞争项目自述。Spec Kit 的当前 README 已提供独立流程、扩展和 overlay，因此架构决策依据双方当前能力，不把该比较作为已验证事实。

## 对本项目结构的启示

流程定义与技能实现应分开：`workflows/` 定义任务模式、阶段、证据指针和组合，`skills/` 维护可执行的 Agent 指令；平台细节放入 `adapters/`。需求到上线的统一状态机以分类入口为正本：AgentNative 在 dev-agentnative-delivery，图表在 dev-charts-delivery，避免另造语义冲突的状态机。

确定性代码先处理注册、路径、阶段顺序和离线路由，模型负责需求理解、实现和技术判断。只有获得真实平台状态与运行证据，才能判定工程交付通过；离线 fixture 通过仅证明控制契约行为。

通用开发能力进入默认主线，业务专题不默认加载。长期过程规范进入版本控制，当前任务的日志、账号、环境证据和会话交接保存在仓库外；不把资料刷新当作工程交付进展。

## 来源

- [Superpowers README](https://github.com/obra/superpowers/blob/main/README.md)；[仓库元数据](https://api.github.com/repos/obra/superpowers)。
- [Spec Kit README](https://github.com/github/spec-kit/blob/main/README.md)；[仓库元数据](https://api.github.com/repos/github/spec-kit)。
- [OpenSpec README](https://github.com/Fission-AI/OpenSpec/blob/main/README.md)；[仓库元数据](https://api.github.com/repos/Fission-AI/OpenSpec)。
- [Codex README](https://github.com/openai/codex/blob/main/README.md)；[安全文档指针](https://github.com/openai/codex/blob/main/docs/sandbox.md)；[非交互文档指针](https://github.com/openai/codex/blob/main/docs/exec.md)；[仓库元数据](https://api.github.com/repos/openai/codex)。
- [OpenHands SDK README](https://github.com/OpenHands/software-agent-sdk/blob/main/README.md)；[Agent Canvas README](https://github.com/OpenHands/OpenHands/blob/main/README.md)；[SDK 仓库元数据](https://api.github.com/repos/OpenHands/software-agent-sdk)。
- [mini-swe-agent README](https://github.com/SWE-agent/mini-swe-agent/blob/main/README.md)；[仓库元数据](https://api.github.com/repos/SWE-agent/mini-swe-agent)；[SWE-agent 的迁移建议](https://github.com/SWE-agent/SWE-agent/blob/main/README.md)。
- [oil-dev-skills 固定版本](https://github.com/oil-oil/oil-dev-skills/tree/9bcd9000cfd08ef40546420f403e04a4df1c31f2)；[仓库元数据](https://api.github.com/repos/oil-oil/oil-dev-skills)。
