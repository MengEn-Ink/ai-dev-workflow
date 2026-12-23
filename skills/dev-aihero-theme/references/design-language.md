# AI Hero 设计语言与组件配方

目录：1 字阶 · 2 布局 · 3 组件配方 · 4 动效 · 5 Tailwind v3 映射 · 6 反模式

所有类名取自生产页面 DOM（Tailwind v4 + shadcn/ui）。`text-[color:var(--ah-*)]` 是站点自己的写法，保留它能让亮/暗色自动跟随。

## 1. 字阶

标题统一 `font-bold`，靠**负字距随字号放大而加深**制造紧凑感；正文偏大（16.5–18.5px）、行高松（1.55–1.68）。

| 角色 | 类名 |
|---|---|
| H1 Hero | `text-[2.125rem] sm:text-[2.75rem] lg:text-[3.25rem] font-bold leading-[1.04] lg:leading-[1.02] tracking-[-0.032em] lg:tracking-[-0.036em] max-w-[22ch] text-balance` |
| H2 分区 | `text-2xl sm:text-[1.75rem] lg:text-[2.125rem] font-bold leading-[1.08] tracking-[-0.028em] lg:tracking-[-0.03em]` |
| H3 卡片 | `text-lg sm:text-xl font-bold leading-[1.2] tracking-[-0.02em]` |
| Lead 导语 | `text-[17px] sm:text-[18.5px] leading-[1.55] text-[color:var(--ah-fg-muted)]` |
| 正文 | `text-[16.5px] sm:text-[17.5px] leading-[1.68] text-[color:var(--ah-fg-body)]` |
| 列表说明 | `text-[15.5px] tracking-[-0.01em] text-[color:var(--ah-fg-subtle)]` |
| 侧栏项 | `text-[13.5px] leading-[1.4] font-medium text-muted-foreground` |
| 等宽眉题 | `font-mono text-[11px] uppercase tracking-[0.12em] text-[color:var(--ah-fg-label)]` |
| 大数字 | `font-mono text-[26px] tabular-nums` + 下方 `font-mono text-[10px] uppercase tracking-[0.16em]` |
| Slash 名 | `font-mono text-[12.5px] text-[color:var(--ah-fg-muted)]`（如 `/grill-me`） |

## 2. 布局

- **画框结构**：`body.bg-page-background` 两侧露灰（暗色为 #080808），内部 `bg-background border-x` 主面板；顶部 62px 导航 + 37px 公告条。
- **左侧导航**：约 264px，`bg-muted border-r`；分组标题用等宽眉题；激活项亮色 `bg-foreground text-background`，暗色 `dark:bg-accent-fill/10 dark:text-primary`。
- **双栏分区**：左栏放 `01` 序号 + 分区标题 + 描述 + `Start with /xxx`，右栏为条目列表；分区之间 `border-t`，大留白（`py-12`~`py-16`）。
- **条目行**：图标 40px 圆角方块 · 等宽 slash 名 · 粗体标题 · 灰色一句话 · 右侧箭头；行间 `border-b last:border-b-0`，hover `bg-[color:var(--ah-hover)]`。
- 断点：`sm` 640 / `desk` 900 / `lg` 1024；局部用容器查询 `@[560px]:` `@[1080px]:`。

## 3. 组件配方

**主 CTA（全站唯一金色）**
`inline-flex h-[46px] items-center gap-2 rounded-[9px] px-6 text-sm font-bold bg-accent-fill text-accent-fill-foreground hover:bg-accent-fill-hover transition focus-visible:outline-2 focus-visible:outline-offset-2`
导航中的小号版本：`h-[30px] px-6 rounded-[7px] text-[13px] font-bold`。

**次按钮**：`h-9 rounded-md border border-input bg-transparent px-4 text-sm font-medium hover:bg-foreground/[0.06] hover:border-foreground/25`

**命令块（安装命令）**
外框 `flex items-center gap-3 rounded-[9px] border border-border bg-card px-4 py-3 font-mono text-[13px]`，前缀 `$` 用 `text-[color:var(--ah-fg-faint)]`；复制按钮 `size-[30px] rounded-sm bg-accent-fill/[0.14] text-primary hover:bg-accent-fill/25 ease-out-quart duration-300`；下方一行 `font-mono text-[12px] text-[color:var(--ah-fg-label)]` 辅助说明 + 右侧外链 `↗`。

**带图标标题**：`size-7 rounded-[6px] border border-border grid place-items-center` + `text-[17px] font-bold`。

**输入框**：`h-11 rounded-[9px] border border-input bg-transparent px-4 text-[15px] placeholder:text-[color:var(--ah-fg-faint)] focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive`

**徽标 Badge**：`inline-flex items-center gap-1 rounded-[4px] border border-[color:var(--ah-accent-line)] px-1.5 font-mono text-[10px] uppercase tracking-[0.10em]`（公告条里的 `COHORT`，暗色描金）。

**色带分区**：`bg-[color:var(--ah-band)] border-y`，用于订阅/Changelog 等需要和主面板拉开的区块。

**强调面板**：`rounded-[11px] bg-[color:var(--ah-accent-wash)] hover:bg-[color:var(--ah-accent-panel)] border border-[color:var(--ah-accent-line)]`（暗色自动变成金色薄雾）。

**状态标记**：`--ah-mark-yes / -gold / -no` 只用于对错/推荐对比表的 ✓ ★ ✗，不要拿来做装饰色。

## 4. 动效

- 缓动：`ease-out-quart`（cubic-bezier(.22,1,.36,1)），时长 200–300ms，只动颜色/背景/边框。
- `animate-shine`：5s 延迟后在 CTA 或徽标上扫一道高光，`background: linear-gradient(110deg, transparent 40%, rgba(255,255,255,.45) 50%, transparent 60%); background-size: 200% 100%`。
- 一律尊重 `motion-reduce:transition-none`。

## 5. Tailwind v3 映射

```js
// tailwind.config.js
module.exports = {
  darkMode: 'class',
  theme: { extend: {
    colors: {
      'page-background': 'var(--page-background)', background: 'var(--background)',
      foreground: 'var(--foreground)', card: 'var(--card)', muted: { DEFAULT: 'var(--muted)', foreground: 'var(--muted-foreground)' },
      primary: { DEFAULT: 'var(--primary)', foreground: 'var(--primary-foreground)' },
      'accent-fill': { DEFAULT: 'var(--accent-fill)', hover: 'var(--accent-fill-hover)', foreground: 'var(--accent-fill-foreground)' },
      border: 'var(--border)', input: 'var(--input)', ring: 'var(--ring)', destructive: 'var(--destructive)',
    },
    fontFamily: { sans: ['"DM Sans"', 'system-ui', 'sans-serif'], serif: ['"Source Serif 4"', 'Georgia', 'serif'], mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'] },
    borderRadius: { DEFAULT: 'var(--radius)' },
    transitionTimingFunction: { 'out-quart': 'cubic-bezier(.22,1,.36,1)' },
    screens: { desk: '900px' },
  } },
};
```
注意 v3 下 `bg-accent-fill/[0.14]` 这类透明度修饰对 `var()` 颜色无效，改写为 `bg-[color-mix(in_srgb,var(--accent-fill)_14%,transparent)]`。

## 6. 反模式

- 多个金色按钮并列 → 金色失去「下一步」含义；次要动作一律描边或纯文字。
- 新增色相（蓝链接、紫渐变）→ 破坏「墨 + 金」双色系统；链接用下划线 `decoration-[color:var(--ah-line-strong)]`。
- 大阴影、毛玻璃卡片 → 站点几乎零阴影（`shadow-none`），层级靠 1px 线和背景差。
- 纯黑 #000 / 纯白 #fff 文字 → 用 `--foreground` 的 alpha 阶梯。
- 中文正文直接套 DM Sans → 需在 `font-sans` 后补中文字体（见 SKILL.md）。
