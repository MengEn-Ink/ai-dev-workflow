# 上下文收集方案评估：OpenViking 与文件系统路线

> 学习来源：AI Coding 上下文碎片化？一套基于 OpenViking 的治理方案
> 参考：OpenViking：面向 Agent 的上下文数据库、GitHub volcengine/OpenViking（AGPLv3）
> 记录时间：2026-12-16

## 一句话结论

**继续用本地 Markdown + 关键词检索，不上 OpenViking 服务。** 原文作者自己在 2026-05-13 的更新里已经这么做了：「已没有使用 OpenViking 进行需求归档，额外引入一层处理，难以文档治理；直接文件系统存储 + 关键词检索效果差不多，团队用就起个服务暴露 grep/cat 只读接口。」

## OpenViking 是什么

| 维度 | 内容 |
|---|---|
| 定位 | 面向 Agent 的上下文数据库，把知识、记忆、技能统一到 `viking://` 虚拟文件系统 |
| 三个卖点 | 类文件系统组织；L0 摘要 / L1 概述 / L2 原文分层加载；目录递归检索（先语义定位高分目录，再目录内检索） |
| 接口 | Python/Go/TS SDK、CLI（`ov`）、HTTP API（`/api/v1/search/find`、`/search/grep`、`/content/read` 等） |
| 部署成本 | 需要一台机器 + Embedding 模型 + VLM 模型 API Key + 本地向量库；`ov.conf` 配置服务端口和模型 |
| 许可证 | AGPLv3 |
| 相关项目 | 文中提到的同检索思路方案（语义定位代码 / 关系型数据库文章）；README 基准对比里的 Mem0、Hindsight、Honcho、Supermemory；思路来源 Manus「文件系统是上下文终极形态」、Claude Code 文件系统 + Bash |

## 原文实践要点

- 原文组织目录：`skills/`、`infra_docs/`、`historical_stories/`，再封装一个 Skill 让 Coco 等工具通过 HTTP API 检索。
- 另一块做法值得抄：按 MR 生成结构化「变更总结」（元信息、PRD 总结、涉及代码模块、设计与实现思路），便于后续按需求语义找到代码模块。
- 原文把基建能力自动生成 **Doc 而非 Skill**：Skill 数量一多会膨胀上下文、降低调用准确率；按需语义检索参考文档更稳。

## 对我们这个库的判断

| 项 | 现状（work-context） | 与 OpenViking 对比 |
|---|---|---|
| 存储 | 本地 Markdown 目录，git 管理 | 原文作者最终也退回文件系统 |
| 组织 | `context/tasks/`、`context/facts/`、`context/sources/`，带索引 README | 同构；我们按「任务 / 口径 / 来源」分，语义清晰 |
| 分层 | 任务索引一句话（L0）→ 任务卡各节（L1）→ 证据索引外链（L2） | 已有 L0/L1/L2 的雏形，不依赖向量库 |
| 检索 | `Grep` / `rg` + 索引文件；后续可加只读 grep/cat 服务 | 关键词检索足够，命中率靠目录结构兜底 |
| 新鲜度 | 靠脚本重扫 + 人工回读平台；过期登记在 `context/obsolete.md` | OpenViking 的自动摘要反而多一层可能过期的加工 |

## 可以借的思路（不升级服务）

1. **保持目录先行、摘要先行**：`context/tasks/README.md` 已是一句话索引，新增任务卡时先写「一句话结论」，检索先看索引再下钻。
2. **目录化范围检索**：搜索时先限定 `context/tasks/` 或 `context/facts/` 再查关键词，减少噪音（等价于 OpenViking 的 `target_uri`）。
3. **文档而非 Skill**：可复用的口径、数据集信息都放 `context/facts/`，不要拆成零散 Skill；Skill 数量膨胀会污染上下文。
4. **统一 URI/链接约定**：每张卡底部的证据索引固定「日期 + 协作文档平台链接 + 用途」，像文件系统一样的稳定寻址。
5. **将来要给团队用**：再加一个只读 HTTP 包装（`grep`/`cat` 两个接口），不需要先上向量库；真要语义检索、且文档规模过千再考虑 OpenViking。

## 不建议现在上的理由

- 原文作者实测后放弃：多一层处理让文档治理更难，且效果（关键词检索）差不多。
- 运维与权限成本：要维护服务、模型 Key、向量库、端口访问；工作上下文本身更新频率不高。
- 许可证和数据边界：AGPLv3，且内部文档、MR 数据放第三方向量库需额外权限评估。

## 什么条件下再评估

- 文档规模超过几千篇，`rg` 找不准；
- 需要跨人共享，或想自动捕获会话记忆（session commit 那类能力）；
- 有稳定的 Embedding/VLM Key 与可长期维护的机器。
