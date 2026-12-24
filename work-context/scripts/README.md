# work-context 脚本

## 公开脚本

| 脚本 | 作用 |
|---|---|
| [build_site.py](build_site.py) | 把 `docs/` 里的 Markdown 生成为离线静态知识网站 `site/` |
| [build_task_index.py](build_task_index.py) | 读取 `context/tasks/*.md` 的 front-matter，打印任务索引；加 `--write` 才覆盖 `context/tasks/README.md` |

```bash
python3 work-context/scripts/build_site.py
python3 work-context/scripts/build_task_index.py
```

## 本地脚本（不公开）

抓取与汇总类脚本依赖内部平台 CLI 和本地 `.staging/` 缓存，不随仓库公开：文档抓取、MR 拉取与索引、来源清单扫描、主题分组等。公开仓库只保留脱敏后的结果文档。
