# 工作流评测

`make eval` 读取 [ai-development/cases.json](ai-development/cases.json)，调用公开计划接口并验证阶段、技能、模式与预期拒绝。它只运行标准库离线路由，不调用模型、浏览器、MR 或部署平台。

当前情景覆盖开发、Bug、评论修复、既有版本发布、四种适配器的只读边界、业务专题隔离和无效入口。`required_stages` 同时检查存在性与相对顺序；`required_skills` 检查必需技能，`optional_skills` 检查按需提示，`forbidden_skills` 同时排除必需与按需列表。`forbidden_effects` 检查计划声明，`expect_error` 验证指定错误，而非任意非零都算通过。

运行单独情景文件：

```bash
python3 scripts/workflow.py eval --cases /path/to/cases.json --format json
```

情景必须包含 `schema_version: 1`、`kind: offline-routing` 与非空 `cases`；每条有唯一 id、mode、adapter 和非空 expect 或 expect_error。空用例、重复 id、拼错断言和失败断言都返回非零。

真实交付评测需另行提供脱敏且可回算的需求、最终版本、审核与环境证据，按 [交付回归评测契约](../skills/dev-agentnative-delivery/references/regression-evaluation.md) 评估漏检、误报、人工耗时、事故与回退。离线路由通过不能转述为平台 E2E、独立审核或产品质量通过。
