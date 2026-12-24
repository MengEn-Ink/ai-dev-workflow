---
task: DeliveryAI Demo 空间与 GitHub / Gitee 集成
category: CLI / Daemon
status: 部分通过（截至 2026-10-15，Gitee 主链路通、模板内容未导入、PagesUrl 为空）
period: 2026-09 ~ 2026-10
owners: [本人]
---

# DeliveryAI Demo 空间与 GitHub / Gitee 集成

## 一句话结论

Demo 空间这条路的目标是「一次授权、在当前 GitHub 个人账号下建 Public 仓库、自动开 Pages、回填仓库和站点入口」。GitHub 分支 09-11 在 test 泳道真跑通过（仓库、Actions、Pages 都可用），Gitee 分支 10-15 也把授权、建空间、仓库同步跑通，但 Gitee 仓库里没有模板内容、`PagesUrl` 为空，所以端到端只能算「主链路部分通过，发布交付阻塞」。中间 10-10 的 GitHub 403 是组织 OAuth App 限制，倾向只批准 DeliveryAI 这一个 App。

## 目标与范围

- 目标：用户从 Demo 空间入口只做一次 GitHub / Gitee 授权 + 一次公开确认，系统在授权用户名下创建 Public 仓库、启用 Pages、把仓库绑到 Product 并展示入口。
- 范围：`InitializeProductDemo` 接口契约、前端接入流程、Pages 状态展示与错误矩阵、幂等约束、两个平台（GitHub / Gitee）的差异、组织授权策略。
- 非目标：不支持建到 GitHub Organization；不把 Private Pages 当默认体验；不自动覆盖、删除或强推用户已有仓库；撤销授权不删已建资源。

## 关键决策（按时间）

| 决策 | 内容 | 依据 |
|---|---|---|
| 用 Template Generate，不用 Fork | 源仓库已禁用 Fork，且 fork network 不符合「独立 Demo 仓库」语义 | Demo 方案 §6（2026-09-11） |
| owner 只认 OAuth 身份 | 后端从当前用户绑定的 GitHub OAuth 取 login 当 target owner，调用方不能传 TargetOwner | 同上 §2；API Spec §二（2026-09-11） |
| 默认 Public，UI 不开放 Private | 前端显式传 `private: false`，后端字段缺省也是 false；`Private` 必须省略或 false | 同上 §4（2026-09-11） |
| 幂等绑 ProductId + RepoName | 同 ProductId + RepoName 重试复用同一流程和 RepoId；RepoName 首定后不可换，换名返回 `repository_conflict`，不许自动改名 | API Spec §8（2026-09-11） |
| 仓库成功与 Pages 成功分开判 | Pages 失败也保留仓库链接；「打开仓库」和「打开页面」是两个独立操作 | 方案 §4/§9（2026-09-11） |
| GitHub 403 选方案二 | 保留组织对第三方应用的审批，只批准 DeliveryAI 这一个 OAuth App，不改组织全局开关 | 403 决策说明 §五（2026-10-10） |
| Gitee 用账号级 Connector 注册 provider | 需要一条 `connector_type=code_repo`、`platform=gitee` 的连接器记录，后端才能把 Gitee 注册成动态 OAuth Provider；仅创建产品关联不行 | Gitee 说明 §二/§三（2026-10-15） |
| OAuth 密码不落 Connector | Client ID / Secret 用全局配置，`field_values` 留空数组 | 同上 §三（2026-10-15） |

## 当前状态

**GitHub（截至 2026-09-11，test 泳道实测）**

- 环境：test 泳道 [ID]，Product `[Product ID]`；GitHub OAuth provider 已授权。
- 创建成功：个人 Public 仓库 `[示例仓库]`，来源模板 `[组织]/demo-template`。
- 幂等与校验：同参数重复调用 RepoId 一致；`RepoName=invalid/name` 返回 `400 InvalidParameter`。
- 发布结果：GitHub Actions 执行成功，Pages 站点可访问（`[Pages URL]`）。
- 前端 MR [MR]：空间名与仓库名可编辑、个人账号固定、Public 与 Pages 提示、OAuth 前草稿恢复与创建后 checkpoint 恢复都已实现；智能创建仍隐藏、Demo 入口已开放；本地 125 tests、tsc、Biome、build、diff check 通过，卡在人工 review + CI。

**GitHub 组织策略（截至 2026-10-10）**

- 现象：`POST` 返回 `GitHubHTTP403`，原因是组织启用了 OAuth App access restrictions，DeliveryAI 的 OAuth App 未获该组织资源许可。影响是「关联 GitHub 能成，但所有走模板建 Demo 的人都会在建仓阶段失败」。
- 当前只到「建议方案二」，组织 Owner 是否已配置、重试是否恢复，文档里没有完成记录。

**Gitee（截至 2026-10-15）**

- 环境：需求泳道 [ID]，DEV 华北2（北京），测试站，请求头 `x-lane-env: [ID]`，Account `[ID]`。
- 已发布：后端开发任务与发布单 [ID]、分支 `feat/gitee-demo-repo-deploy`；前端 [ID]、分支 `feat/gitee-demo-oauth`、commit `[SHA]`（10-15 21:50 发布成功）。
- 通过项：`ListOAuthProviderAuthorizations` 返回 gitee 且 `OAuthAvailable=true`；授权后 `authorized=true`；快捷创建页显示「导入模板仓库」和 Gitee 文案（不再出现 GitHub Fork 流程）；空间创建成功；空间首页显示代码仓库 `1/1 已授权`；`InitializeProductDemo` HTTP 200，返回 `PagesBuildType=managed_static`、`PagesStatus=pending`。
- 阻塞项：目标 Gitee 仓库已建但为空（页面仍显示空仓库初始化指引，无模板文件或分支）；`PagesUrl` 为空，客户侧访问链路无法验证。

## 事实锚点

| 对象 | 说明 |
|---|---|
| 接口 | `POST /api?Action=InitializeProductDemo`，前端封装 `Web 端/src/api/productDemo.ts` → `ProductDemoApi.initialize` |
| 后端 MR | API 服务 [MR]，目标分支 `volc/main`，单提交；Gitee 分支为 [MR] |
| 前端 MR | [MR]（Demo 流程）；[MR]（Gitee 流程） |
| 请求字段 | `ProductId`（必填）、`RepoName`（必填，仅短名）、`Description`（可空）、`Private`（必须省略或 false） |
| 仓库名规则 | `^(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}$`，不得为 `.` 或 `..`，不含 owner 和斜杠 |
| 响应字段 | `RepoId`、`RepoName`（owner/repo）、`RepoUrl`、`PagesUrl`、`PagesStatus`、`PagesBuildType` |
| Pages 状态映射 | `ready`/`built` → 已就绪；`building`/`configuring` → 构建中；`disabled` → 未启用；`errored`/`failed` → 发布失败；空值 → 未知。`PagesUrl` 为空一律不展示「打开页面」 |
| 错误语义 | `InvalidParameter`（`invalid/name` 已验证 400）、`UnauthorizedUser`、`template_unavailable`、`repository_conflict`（不自动改名，转人工）、Pages 失败可重试、5xx / 网络可重试但每次保持同 ProductId + RepoName |
| 后端代码 | `product/demo.go`、`github/provision.go` |
| 前端代码 | `SpaceCreatePage/index.tsx`、`DemoSpaceCreatePanel.tsx`、`demoSpaceCreation.ts`、`demoSpaceCheckpoint.ts`、`demoSpaceResume.ts` |
| 模板坐标 | 配置旧值 `deliveryai / DeliveryAI-Demo`；实测用的是 `[组织]/demo-template` |
| Gitee Connector | 连接器表：`connector_type=code_repo`、`platform=gitee`、`field_values=[]`、`required_oauth=1`、`enabled=1` |
| 测试产物 | 空间 `示例空间`（`[Product ID]`）；仓库 `gitee.com/[示例仓库]`；发布单 [ID] |

## 未完成项与下一步

- [ ] Gitee：后端确认模板导入的异步状态或失败原因（仓库建成功但内容为空）；导入成功后回读 README、源码目录、默认分支和提交历史。
- [ ] Gitee：托管静态发布完成后回填非空 `PagesUrl`，并从未登录环境验证客户侧可访问，再改判「完整 E2E 通过」。
- [ ] GitHub：确认组织是否含私有 / 敏感仓库 → 定方案一或方案二 → Owner 完成配置 → 重试建 Demo 空间确认 403 消失。
- [ ] 合并 MR [MR] 并确认 test 网关 `InitializeProductDemo` 已注册；同步把配置里的模板坐标切到正式模板。
- [ ] 推进前端 MR [MR] / [MR] 人工 review，CI 全绿后再合。
- [ ] 同名冲突体验：自动生成候选名，或允许在冲突态编辑 repoName 并保留 productId。
- [ ] Pages 半成功态支持单独重试 + GitHub Actions 兜底入口；阶段成功率、错误码、GitHub Request ID、Pages 构建耗时接入观测。
- [ ] 本地页面演示要向 dev proxy 注入本地 cookie，这条约定还没写进仓库文档，且禁止写入日志。

## 证据索引

| 日期 | 文档 | 用途 |
|---|---|---|
| 2026-09-11 | GitHub 个人 Public 仓库与 Pages 全流程方案 | 目标流程、卡点分级、四种方案选型、分阶段落地、09-11 真实链路验证 |
| 2026-09-11 | Demo 仓库初始化 API Spec（前端接入） | 请求 / 响应契约、幂等规则、Pages 展示规范、错误矩阵（接口正本） |
| 2026-10-10 | 创建 Demo 空间 GitHub 403 问题与授权方案决策 | 403 根因、两个方案的操作步骤与风险对比、建议方案二 |
| 2026-10-15 | 测试环境新增 Gitee Connector 处理说明 | Gitee provider 注册路径、连接器数据、端到端验证结果与剩余阻塞 |

## 待确认

- **模板仓库到底是哪个**：09-11 实测和 10-10 报错 URL 都用 `[组织]/demo-template`；但方案文档建议配置的是另一个名字，还挂着「是否允许整体公开、是否改造成 Template」的待确认。两个名字并存，切配置前必须先定。
- **GitHub 403 与 09-11 成功对不上**：同一条 Template Generate 在 09-11 建仓成功，10-10 同一组织却因 OAuth App 限制返回 403。是组织策略后加的，还是模板仓库换了归属，两篇都没写。
- **Gitee Connector 最终怎么生效的**：正文说必须新增连接器记录并走 DML 工单，§9 又说「已由配置开关启用，无需提交 DML」，而 §10 的验证结果确实拿到 provider。到底靠配置开关还是靠 DB 记录，没有证据。
- **`managed_static` 在前端怎么展示**：GitHub 成功路径 `PagesBuildType` 固定 `workflow`，Gitee 返回 `managed_static` + `PagesStatus=pending`。API Spec 的五类状态映射是按 GitHub 写的，是否覆盖 Gitee 这套值和 pending 态未说明。
- **§2 状态表未回改**：09-11 方案 §2 仍写旧阻断状态，§9.1 明确说「替代此前关于阻断的描述」。引用时以 §9.1 和 API Spec 的实测为准，但表格本身没更新，容易被下一个人当成现状。
