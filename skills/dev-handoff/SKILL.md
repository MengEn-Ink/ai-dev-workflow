---
name: dev-handoff
description: 跨会话、跨天或跨 Agent 的交接方法：在系统临时目录生成脱敏交接稿，只记录未沉淀上下文并引用既有需求、MR 和提交。用于交接、暂停后继续或上下文切换。
metadata:
  author: MengEn-Ink
  category: productivity
---

# 会话交接

改编自 [mattpocock/skills](https://github.com/mattpocock/skills) 的 `/handoff`（MIT，见 [NOTICE.md](NOTICE.md)）。

写一份交接文档，总结当前会话，让一个全新的 Agent 能继续工作。

## 规则

- **保存位置**：操作系统临时目录（`$TMPDIR`，否则 `/tmp`；Windows 为 `%TEMP%`），文件名带日期和主题，如 `/tmp/handoff-20261031-theme-skill.md`。不写进当前工作区，避免交接稿被误提交。
- **聚焦下一段工作**：用户给了参数时，把它当作下个会话的重点并据此裁剪内容。
- **不重复已有产物**：规格、计划、ADR、工单、提交、diff、MR、部署记录只用路径或 URL 引用。交接稿只承载这些产物里没有的东西。
- **脱敏**：去掉 API Key、密码、Token、Cookie、个人信息和内网地址。

## 建议结构

```markdown
# 交接：<主题>（<日期>）
## 目标与完成标准        —— 一句话目标 + 可观察的“做完”定义
## 当前状态              —— 已完成 / 进行中 / 未开始；当前分支、版本、环境
## 关键决策与原因        —— 只写没有落进 ADR/规格的决策
## 坑与假设              —— 踩过的坑、未验证的假设、不可重复执行的副作用
## 已加载资料            —— 当前 Skill 与版本/commit、已读 reference；接手者按需复用，不重读全文
## 下一步                —— 有序、可直接执行的第一步
## 产物索引              —— 路径 / URL 列表
## 建议使用的 Skill       —— 例如 dev-agentnative-delivery、dev-debug、dev-tdd
```

**完成标准**：一个只读这份文档和其中链接的新 Agent，能说出目标、当前状态和第一步要执行的命令，而无需回看原会话，也不重复全文读取已记录的 Skill 和 reference。

## 与自有 Skill 的衔接

- `dev-agentnative-delivery` 等长链路交付中途需要换会话时，把状态机当前状态、授权范围和唯一下一步写进“当前状态 / 下一步”，直接抄工作项或任务 MD 顶部的状态卡片；接手者先只读卡片和变化章节，不整读原文档。
- 交接稿属于临时文件，不提交到 `ai-dev-workflow` 或业务仓库。
