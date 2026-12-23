# GitHub CI 失败排查与闭环

## 1. 适用边界

适用于 GitHub PR 的 required checks、Actions workflow/job/step 失败、长期 pending 和 merge queue 阻断。目标是定位当前 head 的真实失败原因，完成最小修复，并在新 head 上重新取证。

不适用于：本地测试失败（用 `dev-tdd` / `dev-debug`）、评论线程收敛（用 [comment-closure-control.md](comment-closure-control.md)）、发布与环境验收（用 [branch-and-release.md](branch-and-release.md) 和 [delivery-evidence-package.md](delivery-evidence-package.md)）。

非 GitHub 仓库（Codebase/Gitee 等）使用 `bytedcli codebase mr status`、`bytedcli codebase mr checks mr`、`bytedcli codebase mr checks log` 等对应入口，参考 [CLI 优先与平台工具](../../../docs/cli-first.md)；不要把 `gh` 命令套到其他平台。Codebase 的 checks 状态、失败详情、日志和重跑一律优先 CLI（`bytedcli codebase mr ...` / `bytedcli codebase api`），不得用浏览器打开 checks 页面或轮询状态；只有 CLI 与原始 API 都缺字段时才兜底并记录原因。

## 2. 固定取证顺序

1. **固定对象和 head**：确认仓库、PR、base 和最终 `headRefOid`。旧 head 的绿色或失败都不算当前结论。
2. **读取 checks**：先看 required checks 的名称、状态、结论和链接；区分 `queued`、`in_progress`、`pending` 与真正失败。
3. **定位失败 run**：按当前 head 分支找最近的 workflow run，再进入失败 job/step。
4. **只读第一处错误**：从失败 step 的第一处错误读起，结合上下文和前后步骤判断；不要从日志尾部噪音倒推。
5. **分类**：代码/测试、依赖/环境、权限/Token、工作流配置、基础设施、flaky。
6. **本地复现**：用仓库声明的命令跑受影响的最小集合；不能复现时记录 CI 与本地环境差异，不直接猜修复。
7. **最小修复**：只改失败相关文件和配置；新增依赖、权限或 workflow 变更要单独说明影响。
8. **新 head 重跑**：push 修复后等待新 run 完成；只有代码未变且证据明确指向 flaky 时，才允许对同 run 做一次 `--failed` 重跑。
9. **闭环**：在新 head 上重新读取 required checks、merge 状态、review 和 merge queue 状态；更新 MR 描述里的 checks 字段。

常用只读命令：

```bash
gh pr view <number> -R <owner/repo> --json number,url,state,headRefOid,headRefName,baseRefName,mergeStateStatus
gh pr checks <number> -R <owner/repo>
gh pr checks <number> -R <owner/repo> --json name,state,bucket,link
gh run list -R <owner/repo> --branch <headRefName> --limit 10
gh run view <run-id> -R <owner/repo> --log-failed
```

Codebase 仓库对应只读命令（优先执行）：

```bash
bytedcli --json codebase mr status <number> -R <group/repo>
bytedcli --json codebase mr checks mr <number> -R <group/repo>
bytedcli codebase mr checks log <check-run-id> -R <group/repo>
```

`gh` 的字段和子命令随版本变化，执行前先看 `gh --help` 和当前仓库实际 checks 名称；命令只读，不代表已授权重跑、修改 workflow 或合并。

## 3. 失败分类与处理

| 现象 | 优先核查 | 处理 |
|---|---|---|
| 编译、类型、lint、格式失败 | 本地同一命令、工具版本、锁文件、生成物是否同步 | 最小代码修复；生成物与代码同一 head 提交 |
| 单测或集成测试失败 | 失败用例、前置数据、环境变量、并发与顺序依赖 | 用 `dev-tdd` / `dev-debug` 复现和修复；不在 CI 里跳过用例 |
| 依赖安装、网络、缓存失败 | lockfile、registry、缓存 key、runner 网络和镜像 | 先判断是否环境瞬时问题；有证据才重试，连续失败转根因 |
| 权限、Token、secret 失败 | workflow `permissions`、fork PR secret 限制、token scope | 不打印 secret；按最小权限申请或调整授权，不能把 secret 写进日志 |
| workflow 配置失败 | YAML 语法、`needs`、matrix、条件表达式、required check 名称 | 修改 workflow 也要走 MR 和审核；不绕过保护规则 |
| flaky 或 runner 异常 | 同一 head 是否失败点漂移、runner 状态、超时和资源 | 记录证据后最多重跑一次；仍失败按根因处理，不循环重跑 |
| merge queue 阻断 | 队列 head、目标分支最新提交、required checks 名称 | 在队列 head 上重新验证；旧 head 通过不能替代 |

## 4. 证据记录

CI 证据绑定最终 head，至少保留：

| 字段 | 内容 |
|---|---|
| `repository` / `pr` | 仓库与 PR 编号、URL |
| `head_sha` | 本次取证的最终 head |
| `check_name` / `run_id` | required check 名称、workflow run ID |
| `job_step` | 失败 job 和 step |
| `conclusion` | 实际结论；等待中不能写成通过或失败 |
| `first_error` | 第一处可定位错误，敏感日志只放受控链接 |
| `local_repro` | 本地复现命令与结果；不能复现时写差异 |
| `fix_commit` / `rerun_id` | 修复提交与重跑 run ID |
| `final_status` | 新 head 上的最终 checks 与 merge 状态 |

## 5. 禁止事项

- 关闭、跳过或改名 required check，修改保护规则，force push 或删除失败 run。
- 在旧 head、旧 run 或 pending 状态上宣称通过；把“等待中”写成失败或成功。
- 把 Token、Cookie、secret、完整内部日志贴进 MR、聊天或提交。
- 无证据连续重跑；用重跑掩盖依赖、权限或代码问题。
- 未获授权修改 workflow 权限、仓库设置或合并队列规则。

## 6. 关联文档

- MR 数据与描述：[mr-data-preflight.md](mr-data-preflight.md)
- 评论闭环：[comment-closure-control.md](comment-closure-control.md)
- 审核与风险：[ai-review-and-risk.md](ai-review-and-risk.md)
- 分支、合并与发布：[branch-and-release.md](branch-and-release.md)
- 非 GitHub 平台入口：[CLI 优先与平台工具](../../../docs/cli-first.md)
