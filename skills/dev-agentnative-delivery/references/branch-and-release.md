# 分支、版本晋级与多仓协同

## 1. 原则

分支模型必须服从仓库既有规范；本文件提供语义，不强制仓库创建不存在的长期分支。GitHub CI 失败先按 [github-ci-triage.md](github-ci-triage.md) 排查，再判断是否需要改分支或重跑。

- **feature/source branch**：Agent/开发者实现、测试和提交 MR 的工作分支。
- **pre-release/release candidate**：可选的人审与环境验收候选版本；仓库已有该机制时使用，不为流程好看临时新建。
- **main/target branch**：通过业务验收和合并治理后进入的目标分支。

禁止使用 `aime/` 前缀；优先遵循 `feat/`、`fix/`、`chore/` 等仓库规范。

### DeliveryAI 前后端目标分支门禁

`infcp/agentnative-api` 与 `infcp/agentnative-web` 的仓库默认分支均为 `main`，但默认分支不等于每个需求的唯一 MR target。发布线、区域分支、回滚或晋级 MR 可能使用 `release-*`、`volc/main` 等仓库已有分支；不得仅凭仓库默认值、工作区当前分支或历史经验改写 target。

1. 从四类证据确定目标：需求/发布计划的产品与区域、同发布线近期已合入 MR、平台当前 MR 的 target、仓库分支与发布配置。至少两类独立证据一致才固定 `<target>`；若用户明确指定且与平台事实冲突，进入 `HITL_REQUIRED`。
2. 开工前执行等价校验：`git fetch origin <target> <source-branch>`，记录 `origin/<target>`、source head、merge-base 和选择理由。已存在 MR 以平台 target 为事实起点，怀疑 target 错误时先停下核对，不直接 rebase 或改 target。
3. 禁止把 `master`、旧 MR base、旧发布单 commit、本地默认分支或分支名相似性当作证据。也禁止因 `main` 是默认分支就把区域/发布线需求移到 `main`。
4. 旧分支含多条历史或合并提交时，不得把旧基线一并带回；识别需求净变更，优先把需求提交移植到最新 `origin/<target>`，解决冲突后满足仓库提交规范。
5. 涉及 SQL/迁移、schema 字段、版本目录，或代码依赖独立配置仓库中的角色/自动化等内置数据映射时，除确认 target 外，还要同时核对冻结发布 commit、候选制品（含配置制品）和目标环境实际加载版本：回读环境生效配置包含候选配置提交；此类漂移在页面和读路径不可见，必须以真实创建/写路径验证。`main` 已有迁移或配置提交、pre 分支曾成功发布、或人工手动补库，都不代表当前 release commit 与环境已经收敛。若只能依赖“发布时别选某个版本”或临时手工执行 SQL 才成立，状态保持 `BLOCKED`，直到发布线、制品和环境具备可回读的一致证据。
6. 任一前后端 head 因目标分支重建而变化，旧 checks/review、制品、DevX 发布和 E2E 证据全部失效；重新检查、发布完整版本组合并复测。

### MR 落后或冲突时的安全 Rebase

MR 落后目标分支或 `mergeability=conflict` 时，先完成 rebase 与新 head 门禁，再继续评论闭环、制品或环境验收：

1. 无缓存读取 MR 的 target、source、旧 head、旧 base 和 merge-base；fetch target 与 source 后再次核对。target 不符合仓库主分支规则时停止，source 已漂移时废弃旧计划并重扫。
2. 保护现有工作区。工作区脏、处于 detached HEAD、分支被其他 worktree 占用或含未知未跟踪文件时，禁止 stash、reset 或 clean 用户状态；从 `origin/<source>` 创建系统临时 worktree 和任务本地分支，只在其中 rebase。
3. 执行 `git rebase origin/<target>`，按权威源解决冲突。生成物冲突必须先定位仓库声明的生成命令和一致性门禁，再从 rebase 后的完整契约重新生成；禁止直接选 ours/theirs 或手工拼接生成物。语义冲突需分别读取 base、source 和 target，保留兼容变更并补对应验证。
4. rebase 后证明补丁没有静默漂移：确认无冲突、merge-base 等于最新 target、相对 target 只保留需求提交，运行 `git diff --check`；使用 `git range-diff <old-base>..<old-head> origin/<target>..<new-head>` 解释每一处补丁差异。存在无法归因的差异时禁止推送。
5. 在仓库要求的正确工具链上重跑生成一致性、受影响测试和必需门禁。错误工具链或缺少目标镜像命令时先对齐环境再重跑，不把环境不兼容写成业务失败，也不得把未执行包装成通过。
6. 推送前再次 fetch target 与 source：target 又前进则重新 rebase；source 不再等于旧 head 则按 `CONFLICT` 重算，禁止覆盖。仅使用绑定旧 head 的显式 lease，例如 `git push --force-with-lease=refs/heads/<source>:<old-head> origin HEAD:refs/heads/<source>`，禁止裸 `--force` 或无期望 SHA 的覆盖式推送。
7. 推送后读取远端 source SHA 和 MR 状态，确认 target/head、提交结构（原子拆分、标题与正文完整）和冲突状态真实生效；同步 MR 描述中的 head、base、数字和门禁状态。新 head 使旧 checks、review/approval、评论稳定快照、制品、发布和 E2E 证据全部失效，必须等待新 head 重新产生证据。
8. 只清理本次创建的临时 worktree、生成缓存和任务本地分支；不得删除或覆盖原工作区的未知文件与用户改动。

## 2. 版本晋级门禁

```text
feature 实现完成
  → 本地门禁通过
  → MR checks/review/comments settled（独立代码/安全审核）
  → 固定不可变制品
  → 非生产泳道部署
  → 真实业务验收 PASS 与终态证据包确认整个需求无问题
  → 最后请求并取得最终 head 非作者 Approve 与用户合并授权
  → 合并回读
```

MR、制品、环境或验收证据任一变化，合并资格失效并回到对应门禁。进入制品/DevX 发布轨道前，先按 [DevX 泳道发布](devx-lane-release-retest.md) 第 1A、1B 节核对所有关联 MR 和已有发布单；未达到合并前置要求不得发布，门禁通过后冻结 head 且同一需求只发一张联合发布单。

## 3. 多仓需求

1. 先画出组件依赖和验收顺序，明确前端、后端、配置、IDL/生成物分别在哪个仓库。
2. 每个仓库独立通过本地和 MR 门禁；整体验收必须固定完整版本组合。
3. 若平台支持同一需求泳道的多组件联调，必须用一张 DevX 发布单形成组合证据，不按组件拆成多张；发前查已有同 head 发布单，不重复发版。
4. ByteCli 分别部署多个后端服务时，串行记录每个票据和制品，任何组件缺失都判整体 `BLOCKED`。
5. 禁止用“各仓单独测试通过”替代跨仓联调；也禁止在版本组合未固定时并发反复部署。

## 4. 合并与上线边界

请求范围包含合并时，顺序按第 2 节版本晋级门禁执行，**合并审批是最后一项**；评论闭环后不得直接请求合并审批，也不得用“评论清零/CI 通过”提前申请 `Approve`。

- 本 Skill 的自动闭环默认止于非生产环境真实验收；**不得自行把 MR 合并到 `main`**。
- 合并已确认目标分支采用双重授权：① 用户明确授权执行合并；② 至少一名非 MR 作者的评审人在最终 head 上明确 `Approve`。用户说“处理并合并”、checks 全绿、评论清零、平台汇总 `passed`、机器人/Agent 结论、口头同意、旧 head approval、`dismissed` 或无 blocking reviewer 都不能替代评审人批准。
- 任一 head 变化都会使旧 approval 和合并资格失效；重新完成 checks、评论闭环和验收后，必须等待评审人在新 head 上再次 Approve。
- 缺用户授权或最终 head approval 时，状态为 `MERGE_READY_AWAITING_APPROVAL`：只报告最终 head、已满足门禁和缺失项，禁止调用平台 merge、直接 push `main`、自批/代批、dismiss 阻断或使用管理员/bypass 能力。
- 多仓需求逐 MR 独立取得 approval；前端获批不代表后端获批。双重授权满足后，合并前仍要即时复查 target 等于已确认发布线、head、open comments、required checks 和 mergeability 无漂移。
- 生产发布、不可逆迁移和真实用户数据写入需要单独 HITL；不得从“评审已 Approve”或“跑通泳道”自动外推为“允许上线”。

## 5. 最新 target 上的合并检查

1. 仓库有原生合并队列时使用平台入队流程，不自行实现或 bypass；记录 source head、target SHA、merge group/组合 SHA 与 required checks 的执行对象。source 的绿灯不能代替组合版本上的检查。
2. target 或队列组合变化后，等待新组合重跑 required checks；source head 不变且平台能证明只追加 target 的组合，不冒称作者新提交，source 审批仍按仓库策略判断。平台改写 source 或人工解决冲突产生新 head 时，按主流程使旧审批与验证全量失效。
3. 没有队列时 fetch 最新 target，按安全 Rebase/集成流程更新与重验，合并前即时回读 target/head/checks/审批。发现 target 又前进就停止本次合并并重算；该替代检查不能证明平台具备原子串行保障。
4. 组合检查暴露跨组件或业务契约变化时，对该组合补受影响的集成/环境验证，不能只证明各 MR 单独通过。
5. 合并后回读平台 merge 状态、实际 merge commit、target 和对应制品；squash/merge commit 可能不同于 source head，需以平台提交关系与构建元数据证明映射，不能强求 SHA 相同或复用 source 制品名冒充主干构建。

## 6. 分阶段上线与恢复

本节仅在用户要求 `RELEASE` 且相应环境/动作已授权时执行；默认非生产验收结束不触发上线。生产审批与不可逆动作仍服从原有 HITL，已经明确授权且满足审批的动作不重复请示。

上线前形成可执行计划：

| 项 | 最低要求 |
|---|---|
| 身份与责任 | 目标环境、实际 merge commit、制品/配置组合、发布 owner、观察 owner、恢复 owner |
| 暴露控制 | 已有开关/渠道/流量机制、默认值、目标人群和每阶段范围；不为流程强制新建平台能力 |
| 晋级条件 | 业务验收、错误/延迟/资源指标、基线来源、绝对/相对阈值、观察窗口和最小有效样本 |
| 停止条件 | 越阈、关键失败、安全/数据异常、指标未知、样本不足或版本无法证明 |
| 恢复路径 | 已知安全制品或开关状态、操作入口、权限、数据/配置兼容性、恢复验证及观察窗口 |

先在可用的内部/测试人群运行，再按仓库真实渠道逐步扩大；比例、时长和样本由产品负载与仓库发布规则确定，不能照抄固定百分比或 `latest/stable` 名称。缺少观察能力时不能直接扩大范围，维持已授权安全状态并报告缺口；不适用某种机制时说明等价的影响控制与恢复方式。

每阶段证明目标版本实际命中并执行关键业务路径，记录观测值、样本量、窗口、断言和晋级决策；先满足条件再进入下一阶段。窗口未结束或样本不足不算通过，指标未知为 `BLOCKED`，已证明版本命中但业务/健康断言失败为 `FAIL` 并按事故规则止损。

关闭开关只恢复该开关覆盖的行为，不能逆转迁移、存量数据或外部副作用；回退完成仍需回读生效版本/开关、重测事故路径、确认副作用与健康指标。原候选版本的失败结论保留，恢复成功另记；fix-forward 是新候选，重新走验证、审核与发布门禁。

只有所有约定阶段达到晋级与稳定条件，才能进入 `RELEASE_VERIFIED`。发布结束交接监控和恢复 owner；事故、回退或异常率上升触发发布复核与暂停扩大范围，不声称系统已有自动审批熔断，只有仓库真实配置且验证有效时才使用该能力。
