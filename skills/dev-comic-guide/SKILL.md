---
name: dev-comic-guide
description: 把文档、源码或技术主题改写成漫画风格图解：内容分析、分镜脚本、角色设定、图像提示词与 AI 出图。仅在明确要求漫画、条漫或漫画风教程时使用，不自动套用到普通配图。
metadata:
  author: MengEn-Ink
  category: design
---

# 漫画风格图解

改编自 [bcefghj/comic-guide-skill](https://github.com/bcefghj/comic-guide-skill)（MIT，见 [NOTICE.md](NOTICE.md)）。把一份文档、一段源码或一个技术主题，变成一组 AI 绘制的漫画 PNG：先出分镜和提示词，再交给图像生成。

## 先判断是否适用

- 用户明确要「漫画」「条漫」「漫画风图解」「动漫风格教程」：走本 Skill。
- 只要普通配图、流程图、架构图或数据图：按 [dev-agent-docs 的配图路由](../dev-agent-docs/references/visual-assets.md) 选工具，不用本 Skill。
- 只要把技术讲通俗，不要求漫画：按 [dev-agent-docs](../dev-agent-docs/SKILL.md) 写稿。

## 输入

| 参数 | 说明 | 默认 |
|---|---|---|
| `<source>` | 文档路径、URL 或主题描述 | 必填 |
| `--style` | 画风 ID，见下方风格表 | `doraemon` |
| `--lang` | 脚本与图中文字的语言 | `zh` |
| `--chapters` | 话数 | 按内容自动 3–8 话 |
| `--aspect` | 图片比例 | `16:9` 横版；手机阅读用 `3:4` 竖版 |
| `--output` | 输出目录 | `./<topic>-guide/` |
| `--storyboard-only` | 只到分镜脚本 | — |
| `--prompts-only` | 到图像提示词为止，不生成图片 | — |

## 风格

| ID | 名称 | 适合场景 |
|---|---|---|
| `doraemon` | 哆啦A梦（默认） | 技术教程、架构解析 |
| `naruto` | 火影忍者 | 流程解析、实战教程 |
| `onepiece` | 海贼王 | 团队协作、系统组件 |
| `dragonball` | 龙珠 | 性能对比、基准测试 |
| `spyfamily` | 间谍过家家 | 安全系统、权限解析 |
| `chibi` | Q版萌系 | 入门教程、快速上手 |
| `guofeng` | 国风水墨 | 设计模式、哲学概念 |
| `ghibli` | 吉卜力 | 生态系统、工作流 |
| `shinchan` | 蜡笔小新 | 避坑指南、常见错误 |
| `conan` | 名侦探柯南 | Debug 教程、问题排查 |
| `custom` | 自定义 | 按用户的自然语言描述现写画风提示词和角色 |

画风提示词、角色外观、道具面板与图解描述按所选 ID 从 [styles.md](references/styles.md) 对应小节取用；`custom` 按用户描述现写，格式对齐 `styles.md`。

## 工作流

```
输入 → 内容分析 → 分镜脚本 → 角色定义 → 图像提示词 → 图像生成 → 输出汇总
```

1. **分析内容。** 读 `<source>`，提炼核心知识点，按逻辑拆成 3–8 话，每话定标题、2–4 个核心概念和难度级别，写 `analysis.md`。完成标准：每话主题互不重叠，合起来覆盖源材料要点。
2. **写分镜脚本。** 每话 4–6 个面板，按下方面板配比和规则排布，写 `storyboard.md`。`--storyboard-only` 到此为止。
3. **定角色。** 写 `characters.md`：名称、外观（可直接进 prompt 的英文描述）、表情变化、气泡颜色、口头禅。导师、学习者、主题吉祥物三类通常够用。
4. **写图像提示词。** 每话一份 `prompts/NN-chapter-slug.md`，按 [prompt-template.md](references/prompt-template.md) 的五段式写。`--prompts-only` 到此为止。
5. **生成图片。** 按 [dev-agent-docs 的配图路由](../dev-agent-docs/references/visual-assets.md) 确认当前环境可用的图像生成能力，每话一张 `NN-chapter-slug.png`，命名与提示词文件一致。没有可用的图像生成能力时，交付提示词并说明缺口，由用户用任意图像工具出图。
6. **汇总输出。** 核对文件齐全、每话一图，汇报文件列表、话数、风格和图片数量。

### 面板类型与配比

| 类型 | 用途 | 占比 |
|---|---|---|
| `title` | 章节标题面板，大字 + 角色 | 每话 1 个 |
| `dialogue` | 角色对话讲解概念 | 30–40% |
| `diagram` | 漫画风格的架构图、流程图 | 20–30% |
| `info` | 知识要点面板，图标 + 列表 | 10–20% |
| `reaction` | 角色表情反应 | 10% |
| `summary` | 本话总结，木牌、卷轴或公告板 | 每话 1 个 |

分镜规则：每话 4–6 个面板，横版 2×2 或 2×3 布局；开头必有 `title`，结尾必有 `summary`，`diagram` 前先用 `dialogue` 铺垫。

### 对话与比喻

- 导师发起话题，用简单比喻引入复杂概念；学习者替读者问出困惑。
- 每轮对话不超过 2 句，每个气泡中文不超过 15 字。复杂解说留在配套 Markdown 里，图里只放核心要点。
- 技术术语首次出现时给通俗比喻，同一套漫画里比喻保持一致。
- 每话结尾用学习者的「恍然大悟」收束。

| 技术概念 | 哆啦A梦 | 火影忍者 | 海贼王 |
|---|---|---|---|
| API | 任意门 | 通灵术 | 电话虫 |
| 数据库 | 四次元口袋 | 封印卷轴 | 历史正文 |
| 缓存 | 记忆面包 | 影分身 | 镜之船 |
| 多线程 | 缩小灯分身 | 多重影分身 | 路飞的档 |
| 安全机制 | 独裁者按钮 | 结界术 | 霸气 |
| 框架 | 百宝袋 | 忍具包 | 海贼船 |
| 插件/模块 | 道具 | 忍术 | 恶魔果实 |
| 部署 | 时光机出发 | 出任务 | 出航 |

其他风格按该风格的世界观自拟，写进 `characters.md` 并全篇沿用。

### 图里的文字

| 元素 | 上限 |
|---|---|
| 标题 | 10–12 字 |
| 对话气泡 | 12–15 字 |
| 标签/注释 | 4–6 字 |
| 要点列表 | 8–10 字/条 |

## 输出结构

```text
{topic}-guide/
├── analysis.md              # 内容分析
├── storyboard.md            # 分镜脚本
├── characters.md            # 角色定义
├── prompts/                 # 每话一份图像提示词
│   ├── 01-chapter-slug.md
│   └── ...
├── 01-chapter-slug.png      # 每话一张漫画图
└── ...
```

## 质量与边界

- 同一套漫画里画风描述、角色描述词和配色保持一致；每话提示词开头重复完整画风描述。
- 事实以源材料为准，不补造数据、结论或引语；生成式插图不能当真实截图、测量结果或技术关系证据。
- 未授权不把私密材料送进外部图像服务；输出目录不混入密钥、内网地址等敏感内容。
- 出图后打开图片核对：中文是否可读、气泡是否指对人、角色是否前后一致、有无裁切。文字糊了就缩短文案重出。

## 资源

- [styles.md](references/styles.md)：10 种画风与自定义的提示词模板、角色外观、道具面板、图解描述、布局描述词。
- [prompt-template.md](references/prompt-template.md)：五段式提示词结构、各面板类型模板、字数控制与一致性规则。
- 示例：[分镜脚本](examples/openclaw-guide/storyboard.md)、[角色表](examples/openclaw-guide/characters.md)，`examples/openclaw-guide/prompts/` 下是 5 话提示词。
