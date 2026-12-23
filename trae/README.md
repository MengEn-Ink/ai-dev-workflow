# TRAE 规则与本地记忆

本目录保存可公开的 TRAE 全局规则；个人 durable memory 只保存在本机并已加入 `.gitignore`，不进入公开仓库。

| 仓库路径 | TRAE 位置 | 是否公开 |
|---|---|---|
| `user_rules/ai-development-defaults.md` | `~/.trae-cn/user_rules/ai-development-defaults.md` | 是 |
| `memory/user_profile.md`（本机忽略） | `context://memory/user_profile.md`（本机镜像 `~/.trae-cn/memory/user_profile.md`） | 否 |
| `memory/project_memory.md`（本机忽略） | `context://memory/projects/<project-key>/project_memory.md` | 否 |

```bash
make trae-check   # 只检查漂移，不写入
make trae-sync    # 单侧变化自动同步；两侧都改会停止
```

`make check` 已包含 `trae-check`。没有 TRAE 环境的 CI 会自动跳过；公开仓库只包含 `user_rules`，本机存在 `trae/memory/` 时仍会继续同步个人记忆。

只同步规则、用户画像和项目记忆。不同步 `topics.md`、`session_memory_*.jsonl` 等会话历史，也不放密钥、token、聊天原文或未经脱敏的业务数据。

两侧都改过且内容不同时，同步不会覆盖，需手动合并后重跑，或明确使用 `--prefer repo|trae`。同步基线保存在 `.git/trae-sync-state.json`，不提交。
