# 发布到 GitHub Pages

站点是纯静态 HTML，由 `.github/workflows/pages.yml` 构建并发布 `work-context/site/`。无需 Cloudflare 账号、API Token 或额外 Secrets。

## 访问地址

项目站点默认地址：

```text
https://mengen-ink.github.io/ai-dev-workflow/
```

站点使用相对链接，因此可以直接部署在 `/ai-dev-workflow/` 子路径下。

## 发布流程

1. 推送到 `main`，且改动涉及 `work-context/docs/`、`work-context/site/`、`work-context/scripts/build_site.py` 或 Pages 工作流；
2. GitHub Actions 执行 `python3 work-context/scripts/build_site.py`；
3. 上传 `work-context/site/` 为 Pages artifact；
4. 通过 `actions/deploy-pages` 发布到 GitHub Pages。

也可以在 GitHub **Actions → Deploy GitHub Pages → Run workflow** 手动触发。

## 首次启用

仓库发布时已通过 GitHub API 启用 Pages；如果后续重建仓库，需要在 **Settings → Pages → Build and deployment** 选择 **GitHub Actions**，再运行一次工作流。公开仓库的项目 Pages 不需要自定义域名。

## 本地校验

```bash
python3 work-context/scripts/build_site.py
make catalog
make check
```

提交前确认站点中没有内部链接、系统 ID、人名、邮箱、账号、本地路径或未公开的安全细节。
