# 开源参考：本地引用检查

本仓的 Skill 已经把长说明下沉到 `references/`。旧门禁只读每个 `SKILL.md`，移动一个二级文档或脚本时，即使引用它的参考文档已失效，校验仍能通过。本轮对照三个开源项目，确定适合当前仓库的检查范围。

| 项目 | 从已固定版本核对到的做法 | 本仓取舍 |
|---|---|---|
| Lychee [cite:1] | 支持相对目标解析，也可用 `--offline` 禁止网络请求 | 本地门禁只检查磁盘上的相对目标，结果不受网络、权限或限流影响 |
| markdownlint [cite:2] | MD051 单独校验片段，考虑 GitHub 标题规则、重复标题和显式锚点等差异 | 把“文件存在”和“锚点可用”分开；本轮只做前者 |
| Markdown Link Check [cite:3] | 支持递归扫描 Markdown，并允许按配置过滤或转换目标 | 递归覆盖参考目录；先排除代码示例和明确的模板占位符，不增加宽泛的忽略配置 |

## 本仓采用

沿用 `make validate` 与 `make check`。检查每个 `SKILL.md` 和 `references/` 下的 Markdown 内联相对链接，以链接所在文件定位目标。文档、图片和脚本都可以作为目标；缺失时报告来源文件、行号与目标。外部 URL、绝对链接、代码示例和仅含锚点的链接不检查。

继续使用 Python 标准库，未安装或运行上述项目。这里的结论是对固定版本官方文档的核对，不比较速度或误报率。本地实现覆盖本仓使用的常见单行 Markdown 链接形式；不解析引用式链接、HTML、锚点或命令块中的路径。工具名称和命令参数的有效性仍以实际执行为准。

后续先用实际断链案例判断是否需要锚点或引用式链接校验。若语法复杂度增长，再评估用成熟解析器替代当前规则。

## 来源

<a id="cite-1"></a>**[cite:1]** [Lychee README：CLI 参数与相对 URL](https://github.com/lycheeverse/lychee/blob/f10ac2774dac100dfdbf014647487520a8ffe08d/README.md#command-line-interface)。

<a id="cite-2"></a>**[cite:2]** [markdownlint MD051：片段校验](https://github.com/DavidAnson/markdownlint/blob/92992da11c2da77f8c4261378563098f3dc77f80/doc/md051.md)。

<a id="cite-3"></a>**[cite:3]** [Markdown Link Check README：递归扫描和配置](https://github.com/tcort/markdown-link-check/blob/55ce624f4f3087a2b5014a4cae2c5241e6b21059/README.md)。
