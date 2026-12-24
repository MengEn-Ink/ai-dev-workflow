# 哆啦A梦画风 — AI 图像生成提示词模板

> 上游原文：bcefghj/comic-guide-skill 的 `references/styles.md` 中 doraemon 小节（MIT，见 [NOTICE.md](../NOTICE.md)）。本仓库只保留哆啦A梦画风，其余风格已删除。

本 Skill 固定使用哆啦A梦画风。下面的画风描述词、角色外观、道具面板和技术图解描述直接用于 AI 图像生成提示词（prompt），非 CSS。

## 画风提示词

```
Doraemon anime art style, cute round character designs, soft pastel colors,
clean uniform outlines, bright cheerful atmosphere, blue and white color
scheme with red and yellow accents, kawaii Japanese cartoon style,
educational comic format, professional manga panel layout
```

## 角色外观描述

| 角色 | 外观描述（用于 prompt） | 角色身份 |
|------|----------------------|---------|
| 哆啦A梦 | A round blue robot cat with white belly, red nose, yellow bell collar, no ears, standing upright, cheerful expression | 导师 |
| 大雄 | A young Japanese boy with black hair, large round glasses, yellow shirt, blue shorts, innocent expression | 学习者 |
| 静香 | A young Japanese girl with brown hair in a ponytail, pink dress, gentle smile | 补充者 |
| 胖虎 | A large stocky boy with short black hair, orange shirt, intimidating but comical | 反面示范 |

## 道具面板描述

当引入新技术概念时，用"道具登场"面板：

```
A glowing magical gadget emerging from Doraemon's 4D pocket with sparkles
and light effects, the gadget labeled "[道具名称]" in bold Chinese text,
golden border frame, dramatic presentation style
```

## 技术图解风格

```
Cute cartoon-style technical diagram with rounded boxes, pastel colored
layers, adorable icons, Doraemon standing beside the diagram pointing at
it with a proud expression, labels in Chinese text, soft blue background
```

## 比喻映射

| 技术概念 | 哆啦A梦 |
|---|---|
| API | 任意门 |
| 数据库 | 四次元口袋 |
| 缓存 | 记忆面包 |
| 多线程 | 缩小灯分身 |
| 安全机制 | 独裁者按钮 |
| 框架 | 百宝袋 |
| 插件/模块 | 道具 |
| 部署 | 时光机出发 |

表里没有的概念，按哆啦A梦的世界观自拟一个比喻，写进 `characters.md` 并全篇沿用。

## 通用画风修饰词

每话提示词末尾附加：

```
High quality illustration, professional comic panel layout, speech bubbles
with text in Chinese characters, consistent character designs across panels,
clean readable text, educational content, no watermarks
```

## 面板布局描述词

| 布局 | 提示词描述 |
|------|----------|
| 2x2 四格 | `4 panels in a 2x2 grid layout, landscape 16:9` |
| 2x3 六格 | `6 panels in a 2x3 grid layout, landscape 16:9` |
| 竖版三格 | `3 panels stacked vertically, portrait 3:4 ratio` |
| 竖版四格 | `4 panels stacked vertically, portrait 3:4 ratio, webtoon style` |
| 标题大图+小图 | `1 large title panel on top, 3 smaller panels below in a row` |
