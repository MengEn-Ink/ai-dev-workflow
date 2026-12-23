---
name: dev-aihero-theme
description: AI Hero 墨黑与琥珀金主题包：亮暗令牌、字体、组件配方、起始页和复核脚本。仅在明确要求 AI Hero 风格或维护该主题时使用，不自动套用到一般 UI。
metadata:
  author: MengEn-Ink
  category: design
---

# AI Hero 界面主题

把 aihero.dev 的视觉系统当作一套可复用主题：**墨色承载信息，金色只标记下一步**。令牌来自 2026-10-31 生产 CSS，已用亮/暗两种配色截图核对。

## 风格定位

- **气质**：编辑感的开发者工具站。像一本排版考究的技术手册，而不是 SaaS 营销页。
- **记忆点**：大面积墨/暖黑 + 唯一的琥珀金 `#f5c451`。暗色下 `--primary` 直接变成金色，wash/panel/ring 全部染上金色薄雾——这是整套主题最值得保留的细节。
- **层级手段**：1px 线（`--border` = 墨色 10%）、背景明度差、`--ah-fg-*` 的 alpha 阶梯；几乎零阴影、无渐变、无毛玻璃。
- **字体**：无衬线标题紧字距（-0.02em ~ -0.036em）+ 等宽体做眉题、命令、slash 名、数字。等宽体出现的频率是它“工程师感”的来源。

## 核心令牌

| 令牌 | Light | Dark | 用途 |
|---|---|---|---|
| `--page-background` | `#f1f2f5` | `#080808` | 画框外侧 |
| `--background` | `#fbfbfc` | `#0b0b0b` | 主面板 |
| `--card` | `#fff` | `#100f0e` | 卡片/命令块（暗色带暖棕） |
| `--foreground` | `#14161a` | `#f4f3f1` | 墨黑 / 暖白 |
| `--primary` | `#14161a` | `#f5c451` | 激活态、强调文字 |
| `--accent-fill` | `#f5c451` | `#f5c451` | 唯一金色 CTA |
| `--accent-fill-hover` | `#eab534` | `#ffd873` | 亮色变深、暗色变亮 |
| `--muted` | `#f5f6f8` | `#0d0d0c` | 侧栏 |
| `--border` / `--input` | 墨 10% / 14% | 白 8% / 12% | 线 |
| `--ring` | 墨 35% | 金 35% | 焦点 |
| `--radius` | `9px` | `9px` | 按钮/输入/命令块 |
| `--ah-fg-body/muted/subtle/label/faint` | 墨 80/70/64/60/35% | 暖白 72/60/52/48/30% | 文字层级 |

完整变量（含 `--ah-*`、代码高亮 `--ch-*`、Tailwind v4 `@theme` 映射）见 [tokens.css](references/tokens.css)。

**字体映射**：站点 CSS 变量名叫 `--font-geist`，但实际加载的是 **DM Sans** 子集；等宽为 **JetBrains Mono**；衬线为自托管 Source Serif 系（长文/引语）。复刻时用 Google Fonts 的 DM Sans / JetBrains Mono / Source Serif 4，中文在后面补 `"PingFang SC", "Noto Sans SC"`，否则中文会回落到系统宋/黑体且字重不齐。

## 使用流程

1. **落令牌**：把 [tokens.css](references/tokens.css) 放进全局样式；暗色通过 `<html class="dark">` 切换，默认跟随 `prefers-color-scheme`。Tailwind v3 项目改用 [design-language.md](references/design-language.md) 第 5 节的 config。
2. **定骨架**：灰色画框 + `border-x` 主面板 + 62px 顶栏；目录型页面加约 264px 左侧导航；内容区用“左：序号+分区标题+Start with / 右：条目列表”的双栏分区。
3. **套组件**：标题字阶、金色 CTA、命令块、条目行、等宽眉题、色带分区等直接用 [design-language.md](references/design-language.md) 的类名配方，避免自己重新调字距与透明度。
4. **从起始页开工**：需要快速原型时复制 [starter.html](assets/starter.html)（Tailwind v4 浏览器版，含亮暗切换和复制反馈），替换文案即可。
5. **验收**：亮/暗各截一张图检查——金色是否只出现在 1 个主动作上、是否出现了新色相、正文是否用的是 `--ah-fg-body` 而非纯色、等宽体是否只用于标签/命令/数字。

## 金色预算

金色是“下一步”的信号。每个视口最多 1 个实心金按钮；复制按钮、激活项用 `bg-accent-fill/[0.14]` 这种 14% 的金色薄底；暗色下的强调面板用 `--ah-accent-wash`。需要第二个动作时用描边按钮或带下划线的文字链接。

## 令牌复核

站点会迭代。需要确认令牌是否变化，或扩展到 aihero.dev 其他页面时运行：

```bash
python3 skills/dev-aihero-theme/scripts/extract_theme_tokens.py                 # 打印核心语义令牌 light/dark 对照
python3 skills/dev-aihero-theme/scripts/extract_theme_tokens.py --json --out /tmp/aihero-tokens.json  # 全量变量
python3 skills/dev-aihero-theme/scripts/extract_theme_tokens.py --url https://www.aihero.dev/<path>
```

上例从本 Skill 仓库根目录运行；在业务仓库使用时将脚本路径替换为实际加载目录的绝对路径。

脚本只用标准库：抓页面 → 找 Next.js CSS chunk → 解析声明了 `--background` 的 `:root` / `.dark` 块。输出与 [tokens.css](references/tokens.css) 不一致时，以线上为准更新快照，并在文件头更新抓取日期。

## 边界

- 本 Skill 提供视觉系统，不包含 AI Hero 的 Logo、头像、插画图标等品牌素材；需要时使用项目自有素材替换。
- 做完整产品 UI 时，先按项目已有设计流程确定信息架构与交互，再把本主题作为令牌层套上去。
