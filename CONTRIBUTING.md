# 贡献规范

## 项目准入

所有新增能力先说明如何支持“自己的 AI 开发完整工作流”。优先补齐已有流程或 Skill，避免增加同义入口。

| 角色 | 准入条件 | 注册位置 |
|---|---|---|
| core | 跨项目可复用的需求、实现、验证、审核、交付或交接能力 | 工作流 skills；按触发条件绑定 stages |
| domain | 图表等领域阶段与专业校验，复用全局门禁 | 工作流 skills 与 categories |
| platform | 官方平台事实查询或执行能力，沿用对应入口门禁 | capabilities 与 adapters；项目方法优先收在对应入口 references |
| extension | 只在明确业务/内容/设计专题中使用 | 工作流 skills；不绑定默认阶段 |

角色与 `metadata.category` 不同：角色决定是否进入主线，category 只用于全量检索。`catalog.yaml` 包含所有本地 Skill，包括开发中的目录；未注册目录不自动获得核心地位。

## 新增 Skill

1. 复制 `templates/skill-template/` 到 `skills/<skill-name>/`。
2. 按下方命名规则填写目录名、frontmatter `name` 与中文标题。
3. 用「做什么。用于什么场景。」填写 `description`；有容易误触发的情况再加边界。
4. 复杂说明放入 `references/`，重复且脆弱的操作放入 `scripts/`。
5. 在 `workflows/ai-development.json` 注册角色；涉及平台时补充适配器契约；在 `evals/ai-development/cases.json` 添加触发、反例或隔离情景。
6. 执行 `make catalog` 更新全量索引，再执行 `make check`。

新增阶段或改变能力组合时，先通过公开 CLI/模块接口约定行为并验证失败，再做最小实现。不要用逐字文案匹配替代工具行为测试；纯文案或低影响可逆修改无需额外单测。

流程阶段的 `effects` 表达声明的动作类型，供离线检查只读和发布边界；它不能替代真实执行前的授权核对。交付状态机、版本失效、审批与终态规则分别保持在 dev-agentnative-delivery 与 dev-charts-delivery 两个入口，其他目录只引用，不复制第二套规则。

## 目录要求

- 每个 Skill 必须包含且只包含一个 `SKILL.md`。
- 每个 Skill 必须包含 `.skillignore`。
- `SKILL.md` 不超过 500 行。
- Skill 文件夹保持扁平：`skills/<skill-name>/`。
- frontmatter 按下例顺序书写，使用两空格缩进，不加引号、不重复字段。简介用 20–160 字符的单行文本，避免英文冒号加空格、行内 YAML 注释及尖括号。项目校验使用此格式；索引读取继续兼容外部旧格式。

### 命名规则

- **统一 `dev-` 前缀**，后面直接写职责或领域，见名知意，例如 `dev-plan`、`dev-tdd`、`dev-charts-delivery`。
- **领域与专题**沿用前缀，例如 `dev-aihero-theme`。挑能区分任务的词，省掉 `skill`、`helper`、作者名、版本号和重复前后缀。
- ID 以小写英文字母开头，使用小写英文字母、数字和单连字符，2–32 字符，最多 4 段。目录名和 `name` 必须逐字一致；中文标题直接写能力，例如「会话交接」。
- 已发布 ID 是稳定引用。需要改名时，一次更新目录、注册、索引、文档与本仓拥有的加载链接，不留同名副本。

```yaml
---
name: dev-plan
description: 收敛软件需求与技术方案。用于新产品、较大功能或未决设计。
metadata:
  author: MengEn-Ink
  category: development
---
```

### 正文写法

开头写清这项能力适用和容易误触发的场景。正文优先用「工作流 → 输出与后续衔接 → 资源导航」：步骤用动词开头，验收写可观察的结果；有多个模式时先给选择依据。短篇可以合并小节，平台授权和全局交付状态引用主规则。

## 本地加载与兼容

`skills/<skill-name>/` 是唯一维护源。Codex 或其他 Agent 的本地安装目录链接到此路径，修改直接发生在仓库，不复制第二套安装版本。合并或重命名时只迁移指向本仓源目录的链接；非本仓来源或普通文件不覆盖，旧入口不保留重复副本。

## 校验与同步

`make check` 包括目录/元数据/引用、工具测试、生成索引、流程注册与离线情景。提交前先整理候选 diff：合并重复说明，删除过时、冲突和过程性内容，保留唯一权威来源；再执行敏感信息扫描和 `git diff --check`，检查 staged diff 只含本任务内容。GitHub Actions 保持平台与专题脚本已有验证，不把离线情景视为业务发布测试。

自动同步按 `AGENTS.md` 的本地持续授权与 upstream 核对执行；未知用户修改保留在工作区，不能顺手提交。索引包含未授权的开发中 Skill 时，应只暂存本轮对应的生成差异，并独立确认提交内容的索引仍一致。

## 安全要求

不得提交账号、密码、密钥、Token、Cookie、个人信息、内网地址或运行时生成数据。提交前必须检查 staged diff，并运行敏感信息扫描。
