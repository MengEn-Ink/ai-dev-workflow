# 常用命令卡

本卡只做命令入口和参数示例；适用条件、例外与证据要求以详情 reference 为准。

| 场景 | 命令 | 说明与详情 |
|---|---|---|
| 生成本轮计划 | `make workflow CATEGORY=agentnative MODE=feature ADAPTER=github SCOPE=LOCAL_PACKAGE` | 只输出离线计划，不执行平台动作；分类、模式、适配器、范围按实际替换。[工作分类与 CLI](work-categories-and-cli.md) |
| 提交前门禁 | `make catalog && make check` | 含结构校验、单测、目录索引、路由评测和 TRAE 同步检查；已安装 gitleaks 时还会扫描敏感信息。 |
| 候选冻结后完整门禁 | 本仓 `make catalog && make check`；业务仓库用其契约命令 | 冻结候选后只跑一次；返工只重跑受影响项，失败两次停止，不把全量拆成多次。[执行效率自查清单](execution-efficiency-checklist.md) |
| 需求正本同步 | 先 `lark-cli docs +fetch --doc <url>` 读取，再一次 `lark-cli docs +update --doc <url> ...` 批量写回 | 只在阶段检查点写：先本地合并变化章节并审查内容，再一次批量写回和回读，不逐轮写入、不来回 fetch/update。遇 429/频率上限停止重试，存草稿并退避。[需求上下文](requirement-context.md) |
| 本地环境检查 | `make cli-check` | 检查本地 CLI、版本和登录态；不检查具体身份权限、业务授权或目标资源归属。 |
| 仓库快照 | `make snapshot`；业务仓库运行 `python3 <skill>/scripts/repo_snapshot.py --format json` | 一次输出当前时间、分支、上游 ahead/behind、HEAD、工作区状态和最近提交；每个逻辑步骤只跑一次，不重复 `git status`、`git rev-parse` 或 `date`。 |
| TRAE 记忆同步 | 先 `make trae-check`；不一致时核对两侧差异，确认无冲突后再 `make trae-sync` | 冲突或两侧都有改动时停止，不直接覆盖。 |
| 改动范围检查 | `python3 skills/dev-agentnative-delivery/scripts/check_diff_scope.py --base origin/main` | 把 `origin/main` 换成实际目标分支；严格模式加 `--strict`，放行文档或示例加 `--allow <文件>`。[改动范围](change-scope-and-artifacts.md) |
| 评论闭环证据 | `python3 skills/dev-agentnative-delivery/scripts/verify_comment_closure.py <evidence.json>` | 只校验已采集证据，PASS 不替代平台查询。[评论闭环](comment-closure-control.md) |
| GitHub CI 失败 | `gh pr checks <n> -R <owner/repo>`；`gh run view <run-id> --log-failed` | 只认最终 head；分类、重跑与证据见 [GitHub CI 排查](github-ci-triage.md) |
| 提交结构校验 | `bash skills/dev-agentnative-delivery/scripts/verify_commits.sh --base <base-sha> [--pre-head <整理前-head>]` | 逐条校验提交标题格式、问题场景与验证信息；整理历史后传 `--pre-head` 核对内容未丢。[分支与发布](branch-and-release.md) |
| 任务测量 | `python3 scripts/workflow.py measure --input /path/to/delivery-measurements.json --as-of <带时区的检查时点> --format json` | 汇总脱敏真实任务记录，不判定质量提升；不固定时点时默认当前 UTC。[回归评测](regression-evaluation.md) |
| 来源水位检查 | `python3 scripts/workflow.py context-check --input /path/to/context.json` | 只校验导出元数据，不读平台、不推进水位。[知识治理](knowledge-governance.md) |
| MR 状态与门禁 | `bytedcli --json codebase mr status <MR> -R <repo> --compact` | 汇总 CI、review 与未解决评论；动作前无缓存复核一次，不循环轮询。完整命令见 [CLI 优先与平台工具](../../../docs/cli-first.md) |
| DevX 发布单 | 先 `devx-cli -j delivery list -p <product> --page-size 20` 查重，再一条 `devx-cli meego-delivery` 带多个 `-m` 发布 | 同 head 已有或运行中的发布单不重复发；先过 MR 门禁。[DevX 泳道发布](devx-lane-release-retest.md) |
| 会话效率统计 | `make profile`；或 `python3 scripts/session_profile.py --format json` | 按同一口径输出轮次、活跃时长、只读命令占比、重复命令和失败输出；默认读 ctx-cli 历史，`--session` 指定会话，`--from-dir` 离线分析。[执行效率自查清单](execution-efficiency-checklist.md) |

以上命令默认从本仓根目录执行，`make` 目标只在本仓有效。在业务仓库运行时，把脚本路径换成实际加载目录，Git 校验仍在业务仓库执行。命令只做本地检查或生成计划，平台写入、部署、合并和外部消息仍按 [SKILL.md](../SKILL.md) 的授权边界执行。
