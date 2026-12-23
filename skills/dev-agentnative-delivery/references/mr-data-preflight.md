# MR 契约发现、数据预检与一次成稿

## 1. 目标

把 MR 描述、验收报告和最终统计当作同一份可编译交付数据，而不是代码完成后的文案补录。目标是让第一次创建 MR 就满足仓库门禁，并让后续 head 或平台状态变化只重算受影响字段。

## 2. 事实源优先级

按以下顺序发现交付契约，后者不能覆盖前者：

1. 当前仓库和适用目录的 `AGENTS.md`、贡献说明、维护者规范。
2. 仓库实际 MR/PR 模板、描述 checker、CI workflow、验收报告 schema 和提交规范。
3. 代码托管平台的 required checks、字段约束、review 与 approval 规则。
4. 本 Skill 的通用模板和经验清单。

开工时记录“要求 → 事实源 → 生成方式 → 校验命令”。仓库 checker 是结构和计数的最终裁决者；不得凭历史 MR、通用模板或聊天口径猜测精确段落、表头和命令。找不到 checker 时可使用通用模板，但需明确这是兜底，不把它宣称为仓库规则，也不要求通用固定段数。

描述首屏默认 **300 个可见字符以内**：计正文和链接可见文字，不计 URL、Markdown 标记和空白。简写问题、最终改动和验证，只有重要限制或回滚才补一句；证据按需链接，不复制日志、方案和文件清单。300 字是编辑建议，不作阻断检查；仓库要求的表格、状态、统计和风险说明照常保留。

## 3. MR 数据台账

只维护一份台账，MR 描述、验收报告和最终回复都从中取数：

台账的需求、背景、范围、方案和验收从唯一飞书需求上下文文档的最新确认版本派生，记录 `context_doc / requirement_revision`，不维护另一套独立口径。创建/更新 MR 前先回读正本及绑定消息增量；需求变化先按状态机失效规则复核实现与证据，再重新编译台账与描述。纯文档进度同步且内容输入未变不要求重新更新 MR 元数据。

```yaml
mr_delivery_data:
  workstream: "DELIVERYAI_AGENTNATIVE"
  project: ""
  context_doc: ""
  requirement_revision: ""
  delivery_unit: "<独立验收/合并/发布边界>"
  mr_bindings:
    - requirement_id: ""
      repository: ""
      target: ""
      delivery_unit: ""
      active_mr: "<平台回读 URL|NONE>"
      search_status: "COMPLETE|NONE|PARTIAL|BLOCKED"
      search_reference: "<范围、分页、时间、候选详情/diff>"
      split_or_convergence_reason: ""
  contract:
    sources: []
    required_sections: []
    exact_headers: []
    required_commands: []
    acceptance_report: "<path|url|NOT_REQUIRED>"
    local_checkers: []
  stable:
    requirement: ""
    background: ""
    scope: []
    non_goals: []
    solution: ""
    acceptance_matrix: []
    impact: []
    rollback: ""
    security_privacy: ""
    deployment_applicability: "REQUIRED|NOT_APPLICABLE"
  verification_log:
    - command: ""
      head: ""
      result: "PASS|FAIL|BLOCKED|NOT_RUN"
      summary: ""
      evidence: ""
  volatile:
    base_sha: ""
    head_sha: ""
    files_changed: 0
    insertions: 0
    deletions: 0
    test_counts: {}
    checks: []
    reviews: []
    open_threads: 0
    terminal_status: ""
```

台账只保留脱敏摘要和可访问引用，不复制 token、cookie、内部凭据、完整敏感请求头或用户原始数据。每条验证记录绑定执行时的 head；head 改变后，未在新 head 重跑的结果不得继续写成 PASS。

## 4. 两阶段数据编译

### 4.1 稳定数据提前准备

在实现前或实现过程中完成：

- 需求、背景、范围、非目标和方案；
- Given/When/Then 验收矩阵、影响面、回滚、安全/隐私；
- 仓库要求的验收报告路径和报告骨架；
- 计划执行的格式化、生成、测试、构建、安全与描述校验命令；
- 运行时验收是否适用，以及发布目标、入口和回读方式。

稳定不代表永不变化；需求或方案变化时同步更新，但不必等待最终 head 才开始准备。

### 4.2 易变数据从最终候选生成

以下字段只能在代码、测试、验收报告和生成物都进入最终 diff 后计算：

- base/head SHA、merge-base、提交形态；
- 新增/修改/删除文件及总文件数、增删行；
- 本次新增用例数、最终通过数、覆盖率或样本数；
- CI checks、review/approval、评论数和终态；
- 制品、发布、环境和验收状态。

禁止从中间 commit、旧 MR 描述或过程日志复制数字。`base..head` 与 `base...head` 按仓库 checker 的口径使用；若 checker 明确指定命令，严格使用该命令并保存输出摘要。

## 5. 查找原 MR 与一次成稿

按 `requirement_id + repository` 完整搜索并复用本需求唯一有效的实现 MR。`target` 和 `delivery_unit` 是核对项，更换分支、拆任务、修评审或重试都不能当作新建理由。`PARTIAL/BLOCKED` 不当无结果；查到多条先核对归属、提交和审批，在已有授权内收敛。跨仓各维护一条并固定验收版本组合。仓库明确要求的发布晋级或回滚轨道，按其契约另行处理，在正本记录用途和授权，不当成第二条实现 MR。变更绑定不授予关闭、合并或改写历史的权限。

1. 发现并冻结本轮仓库契约；列出精确段落、表头、报告路径、必跑命令和 checker。
2. 建立稳定数据和验收矩阵；需要入库的验收报告先创建骨架。
3. 实现与验证时持续写验证日志，记录真实命令、结果、head 和证据引用。
4. 完成代码、测试、报告、生成物和必要文档；运行仓库本地门禁。
5. 冻结候选 head，再生成易变字段和完整 MR 描述；不得在统计后继续补报告文件。
6. 在本地运行描述 checker；同时检查渲染、链接、路径、A/M/D 归类、数字单一口径和脱敏。
7. 推送并用 `bytedcli codebase mr create/update` 创建或更新 MR（长描述用 `-F` 文件）；再用 `bytedcli codebase mr get/status` 无缓存回读标题、描述、target/head、checks 和报告链接，确认平台实际接收。
8. 等待由本次元数据更新触发的 checks/review 稳定；只有最终 head 与当前描述共同通过，才进入 `MR_SETTLED`。MR 读写、评论/回复/resolve、关闭/重开和 CI 查询优先 CLI，禁止用浏览器替代已有 CLI/API。

若仓库要求“先开 MR 才能获得 checker”，可先创建 Draft，但必须标为未完成数据，取得规则后按上述顺序编译；Draft 不能作为已满足提交门禁的证据。

## 6. 失效与增量重算

| 变化 | 必须重算或重跑 |
| :--- | :--- |
| commit / amend / rebase / squash / cherry-pick / push 导致 head 变化 | 全部 SHA、diff 数字、测试与 checker；checks/review/approval 重新取平台状态 |
| 新增或修改验收报告、生成物、截图索引、清单 | 文件/行数、A/M/D 归类、描述与 checker；必要测试按内容重跑 |
| base/target 前进 | merge-base、最终 diff、冲突、数字、测试、checker 和平台门禁 |
| 测试命令、用例或样本变化 | 测试数字、报告和对应结论；禁止保留旧通过数 |
| MR 标题、描述、标签或其他平台元数据变化 | 回读平台实际值；评论/check 稳定窗口归零并等待本轮结果 |
| 仅措辞调整且 head 未变 | diff 数字可复用，但仍需重跑描述 checker、渲染和平台回读 |

增量重算不等于沿用旧结论：每个复用字段都要能证明输入未变化。无法证明时按失效处理。

## 7. 发布控制面预检

MR 验证不替代外部发布所有权。进入长耗时构建、上传或部署前，回答：

1. 最终目标是什么版本类型，哪个入口能创建它，哪个接口或页面能回读它？
2. 当前账号是什么角色，谁持有发布/开发/数据分析等控制权？
3. 是原生发布还是第三方托管；第三方路径是否需要 component 凭据、模板、票据或额外审批？
4. 当前动作产出的是开发版、preview、candidate、上传 receipt，还是目标体验/预发布/正式版本？
5. 成功后用什么独立状态证明目标版本真实存在，而非只有中间任务成功？

若托管方持有关键权限，而当前授权缺少其凭据、模板或审批，状态直接为 `BLOCKED/HITL_REQUIRED`，唯一解除条件写清“由谁提供什么”。不得先完成整套构建上传，再把无法晋级误判为偶发平台问题；也不得把开发版或 candidate 成功表述为体验版/目标版本已存在。

## 8. 提交前最小门禁

- 仓库契约已发现，事实源与 checker 命令可追溯。
- 同需求同仓搜索完整，唯一有效实现 MR 的绑定回读一致；跨仓组合、重复收敛或仓库强制的独立发布轨道有依据。
- 验收报告和生成物已进入最终 diff，不会在统计后补文件。
- MR 描述每个必填段落、精确表头、路径和命令满足仓库要求。
- 所有数字来自同一 base、最终 head 和本轮执行结果。
- 描述 checker、仓库本地门禁与脱敏检查通过。
- 平台回读的 target/head、标题、描述和报告链接与本地台账一致。
- 发布适用时，控制面、角色、托管关系、凭据/模板和目标版本回读方式已确认。

任一项缺失不得以“MR 已创建”或“上传成功”包装为交付完成；保留当前已通过证据并给出唯一解除条件。
