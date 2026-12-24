# 2026 年文档来源索引（脱敏版）

> 来源：本地工作记录、协作文档、会议纪要、聊天摘要与公开资料。公开版只保留来源类型、主题和用途，不保留原始标题、链接、token、消息 ID 和人名。

## 来源类型

| 类型 | 规模 | 主要用途 |
|---|---|---|
| 项目文档 / 方案 | 百余份 | 需求正本、技术方案、接口契约、复盘和操作手册 |
| 会议纪要 | 数十份 | 对齐口径、拆解任务、记录决策和待确认项 |
| 聊天 / 会话摘要 | 少量 | 补充上下文、确认边界和记录纠偏 |
| 公开研究资料 | 若干 | 评测、RAG、智能客服、AI 工作流平台与行业实践 |
| 本地仓库与报告 | 持续更新 | 代码、测试、门禁、站点和交付证据 |

## 主题索引

| 主题 | 资料内容 | 沉淀位置 |
|---|---|---|
| 看板与度量 | 指标定义、集合边界、数仓建模、数据质量、月结与巡检 | `work-context/docs/projects/dashboard.md`、`work-context/context/facts/` |
| Agent 评测 | 问题池、优化任务、评测集、报告、采纳、Judge 校准、轨迹与安全门禁 | `work-context/docs/interview/` |
| 端到端测试 | API / UI、两段式协议、固定 DAG、归因、报告、探针与 SLO | `work-context/docs/projects/e2e.md`、`work-context/docs/interview/e2e-*` |
| 技术架构 | 控制面 / 执行面、Workflow、Session / Turn、Daemon、多租户、Artifact | `work-context/docs/architecture/` |
| 智能客服 | 演进、RAG、Harness、业务差异、评测、记忆、沙箱、产品格局 | `work-context/docs/research/` |
| 工作方法与协作 | 需求澄清、任务拆解、验证、审核、交付、恢复和复盘 | `skills/`、`docs/`、`work-context/docs/knowledge/` |
| 个人项目 | `ai-dev-workflow`、知识站、离线评测与站点体系 | 仓库根目录与 `work-context/` |

## 使用约定

- 公开资料只保留结论、方法、边界和可公开的证据；原始链接和内部标题不进入公开仓库。
- 状态和数字带日期；动态数据以当前平台和仓库回读为准。
- 同一主题优先合并到唯一文档，避免重复版本和过期摘要。
