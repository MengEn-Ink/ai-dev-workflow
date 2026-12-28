#!/usr/bin/env python3
"""Build the offline DeliveryAI knowledge site from work-context Markdown docs."""

from __future__ import annotations

import html
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
ASSETS = SITE / "assets"
JAVA_INTERVIEW = "java-backend-interview"
JAVA_INTERVIEW_DOCS = DOCS / "interview/java-backend"
JAVA_INTERVIEW_CHAPTERS = sorted(JAVA_INTERVIEW_DOCS.glob("[0-9][0-9]-*.md"))
JAVA_COLUMN = "java-interview-column"
JAVA_COLUMN_DOCS = DOCS / "interview/java-interview-column"
JAVA_COLUMN_CHAPTERS = sorted(JAVA_COLUMN_DOCS.glob("[0-9][0-9]-*.md"))
REVIEW_ROUTES = (
    ("review-java", "Java 高频面试", "先练集合、并发、JVM、Spring、MySQL、Redis 和消息可靠性；最后做一轮 Hot 100。"),
    ("review-agent", "Agent 面试考点", "按 A 面四维练项目贡献、Agent 工程、评测与 E2E、编程基本功。"),
    ("review-resume", "简历项目深挖", "沿着简历里的技术决策练讲述和追问，分清自己的职责与实际验收结果。"),
)


def java_chapter_slug(path: Path) -> str:
    return f"{JAVA_INTERVIEW}-{path.name[:2]}"


def java_column_slug(path: Path) -> str:
    return f"{JAVA_COLUMN}-{path.name[:2]}"


JAVA_COLUMN_COMICS = {
    "README.md": (
        "column-overview.webp",
        "Java 面试全解析 37 篇学习地图漫画",
        "先看地图：基础 → 集合 → 并发 → 框架 → 数据库 → 进阶，按顺序推进。",
    ),
    "02-primitives-wrappers.md": (
        "integer-cache.webp",
        "Integer 缓存：127 相等，128 不等",
        "缓存区间是 -128 到 127；区间内复用同一对象，超出后各自创建对象，值比较统一用 equals。",
    ),
    "04-operators-flow.md": (
        "increment-difference.webp",
        "i++ 和 ++i 的区别：先取值还是先自增",
        "i++ 先返回旧值再自增，++i 先自增再返回新值；循环边界和表达式里尤其容易出错。",
    ),
    "09-inner-enum.md": (
        "inner-classes.webp",
        "内部类四兄弟与枚举",
        "成员内部类、静态内部类、局部内部类、匿名内部类；枚举本质是继承 Enum 的 final 类。",
    ),
    "11-clone-serialization.md": (
        "clone-depth.webp",
        "浅克隆与深克隆：引用类型复制到哪一层",
        "浅克隆只复制对象本身，引用字段仍指向原对象；深克隆递归复制引用对象，可用序列化等方式实现。",
    ),
    "13-map.md": (
        "hashmap-structure.webp",
        "HashMap 怎么存数据：哈希找桶、冲突成链、满则扩容",
        "JDK 8 及以后是数组 + 链表 + 红黑树；链表长度达到 8 且容量达到 64 才会树化。",
    ),
    "14-generics-iterator.md": (
        "generics-erasure.webp",
        "泛型与类型擦除：编译后类型去哪了",
        "泛型检查主要发生在编译期，运行前类型参数会被擦除；通配符记住 PECS：生产者 extends，消费者 super。",
    ),
    "15-queue.md": (
        "queue-family.webp",
        "队列家族：普通队列、双端队列、阻塞队列与延迟队列",
        "Queue 先进先出，Deque 两端进出，BlockingQueue 用于生产者消费者，DelayQueue 按到期时间出队。",
    ),
    "18-thread.md": (
        "thread-lifecycle.webp",
        "线程的一生：从新建到终止",
        "NEW → RUNNABLE → BLOCKED / WAITING / TIMED_WAITING → TERMINATED；创建方式有继承 Thread、实现 Runnable / Callable 和线程池。",
    ),
    "19-threadpoolexecutor.md": (
        "threadpool-flow.webp",
        "线程池接单顺序：核心线程 → 队列 → 非核心线程 → 拒绝策略",
        "任务先交给核心线程，再进队列；队列满了才创建非核心线程，仍放不下才触发拒绝策略。",
    ),
    "22-synchronized-reentrantlock.md": (
        "sync-vs-reentrantlock.webp",
        "synchronized 与 ReentrantLock：两把锁怎么选",
        "synchronized 由 JVM 管理加锁释放；ReentrantLock 是 API 锁，支持公平锁、可中断、超时获取和多个条件队列，但必须手动 unlock。",
    ),
    "24-locks-cas.md": (
        "cas-aba.webp",
        "CAS 与 ABA 陷阱：值回退了，中间却变过",
        "CAS 比较并交换；ABA 问题用版本号解决，Java 提供 AtomicStampedReference。",
    ),
    "26-springmvc.md": (
        "springmvc-flow.webp",
        "一次 Spring MVC 请求的旅行",
        "DispatcherServlet 统一调度，HandlerMapping 找处理器，Controller 处理业务，ViewResolver 解析视图。",
    ),
    "27-springboot.md": (
        "springboot-autoconfig.webp",
        "Spring Boot 自动配置：约定大于配置",
        "启动类上的 @SpringBootApplication 组合了配置类、自动配置和组件扫描；starter 引入依赖，内嵌容器让项目可以直接 java -jar 运行。",
    ),
    "30-message-queue.md": (
        "message-queue-flow.webp",
        "消息队列三段式：生产者、Broker 与消费者",
        "消息队列解决异步、解耦、削峰；可靠性要看发送确认、Broker 持久化、消费 ACK 与幂等。",
    ),
    "31-distributed-framework.md": (
        "zookeeper-registry.webp",
        "注册中心：分布式服务的通讯录",
        "服务提供者注册到 Zookeeper，消费者订阅并拿到地址列表；Dubbo 负责远程调用，Spring Cloud 提供微服务全家桶。",
    ),
    "33-redis.md": (
        "redis-cache.webp",
        "缓存三兄弟：穿透、击穿、雪崩",
        "穿透做空值缓存或布隆过滤器，击穿用互斥锁或逻辑过期，雪崩给过期时间加随机值。",
    ),
    "34-design-patterns.md": (
        "design-patterns.webp",
        "设计模式四件套：单例、工厂、代理与观察者",
        "单例控制实例数量，工厂封装对象创建，代理增强访问，观察者处理事件通知；Spring 里到处是它们的身影。",
    ),
    "35-algorithms.md": (
        "binary-search.webp",
        "二分查找：每次把范围砍一半",
        "前提是有序；用 left + (right - left) / 2 防溢出，循环条件 left <= right，更新边界别写死。",
    ),
    "36-jvm.md": (
        "jvm-memory.webp",
        "JVM 内存地图：线程私有、线程共享与分代回收",
        "栈私有、堆共享；对象多在 Eden 出生，GC 按分代回收。",
    ),
}

JAVA_COLUMN_GROUPS = [
    (1, 11, "基础篇"),
    (12, 15, "集合与数据结构"),
    (16, 17, "IO 与代理"),
    (18, 24, "并发篇"),
    (25, 29, "框架与数据访问"),
    (30, 33, "分布式与数据库"),
    (34, 37, "进阶专题"),
]


def java_column_group(num: int) -> str:
    for start, end, name in JAVA_COLUMN_GROUPS:
        if start <= num <= end:
            return name
    return "专栏"


def java_column_focus() -> dict[str, str]:
    text = (JAVA_COLUMN_DOCS / "README.md").read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\|\s*(\d{2})\s*\|\s*\[[^\]]+\]\([^)]+\)\s*\|\s*(.+?)\s*\|$", line)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def java_column_comic(filename: str) -> str:
    hit = JAVA_COLUMN_COMICS.get(filename)
    if not hit:
        return ""
    name, alt, caption = hit
    return (
        '<figure class="book-figure comic-figure">'
        f'<a href="assets/java-interview/{name}" target="_blank" rel="noreferrer">'
        f'<img src="assets/java-interview/{name}" alt="{html.escape(alt, quote=True)}" loading="lazy">'
        "</a>"
        f"<figcaption>{esc(caption)}</figcaption>"
        "</figure>"
    )


def _jflow(nodes: list[tuple[str, str, str, str]]) -> str:
    rows = [nodes[i : i + 3] for i in range(0, len(nodes), 3)] if len(nodes) > 4 else [nodes]
    parts = ['<div class="flow-wrap">']
    for row in rows:
        parts.append('<div class="flow-row">')
        for i, (kicker, title, desc, accent) in enumerate(row):
            if i:
                parts.append('<div class="flow-arrow">→</div>')
            parts.append(
                f'<div class="flow-node accent-{accent}"><span class="node-kicker">{esc(kicker)}</span>'
                f'<strong>{esc(title)}</strong><span class="node-desc">{esc(desc)}</span></div>'
            )
        parts.append("</div>")
    parts.append("</div>")
    return "".join(parts)


def _jstack(layers: list[tuple[str, str, str, str]]) -> str:
    parts = ['<div class="stack">']
    for index, title, desc, accent in layers:
        parts.append(
            f'<div class="stack-layer accent-{accent}"><span class="layer-index">{esc(index)}</span>'
            f'<div><strong>{esc(title)}</strong><p>{esc(desc)}</p></div></div>'
        )
    parts.append("</div>")
    return "".join(parts)


def _jcards(cards: list[tuple[str, str, str, str]]) -> str:
    parts = ['<div class="topic-grid four">']
    for index, title, desc, accent in cards:
        parts.append(
            f'<div class="topic-card accent-{accent}"><span class="topic-index">{esc(index)}</span>'
            f'<h3>{esc(title)}</h3><p>{esc(desc)}</p></div>'
        )
    parts.append("</div>")
    return "".join(parts)


def _jcompare(cols: list[tuple[str, str, str, str]]) -> str:
    cls = "compare-grid three" if len(cols) == 3 else "compare-grid"
    parts = [f'<div class="{cls}">']
    for kicker, title, desc, accent in cols:
        parts.append(
            f'<div class="compare-col accent-{accent}"><span class="col-kicker">{esc(kicker)}</span>'
            f'<h3>{esc(title)}</h3><p>{esc(desc)}</p></div>'
        )
    parts.append("</div>")
    return "".join(parts)


def java_column_diagrams(filename: str) -> str:
    if filename == "01-java-execution.md":
        return diagram(
            "Java 执行链路",
            "图解",
            _jflow([
                ("01", ".java 源码", "编写 Java 源文件", "teal"),
                ("02", "javac 编译", "词法 / 语法 / 语义分析", "amber"),
                ("03", ".class 字节码", "与平台无关的中间码", "blue"),
                ("04", "类加载器", "装载、验证、准备、解析", "teal"),
                ("05", "解释执行 / JIT", "热点代码编译优化", "amber"),
                ("06", "机器码", "交给操作系统执行", "green"),
            ]),
            "先编译成字节码，再由 JVM 加载与执行；热点代码由 JIT 编译成机器码，兼顾跨平台与性能。",
            "流程",
        )
    if filename == "03-string.md":
        return diagram(
            "字符串的两种创建方式",
            "图解",
            _jcompare([
                ("字面量", 'String a = "abc"', "指向字符串常量池中的同一个对象；内容相同时 a == b 通常为 true。", "teal"),
                ("new 创建", 'new String("abc")', "在堆里新建对象；c == d 为 false，比较内容要用 equals。", "amber"),
                ("怎么比较", "== vs equals", "== 比引用地址，equals 比内容；常量池与堆不是一回事。", "blue"),
            ]),
            "面试常考：字面量复用常量池对象，new 每次在堆里创建新对象。",
            "对比",
        )
    if filename == "05-exceptions.md":
        return diagram(
            "异常体系速记",
            "图解",
            _jstack([
                ("01", "Throwable", "所有异常和错误的根类，只有它及其子类能被 throw。", "rose"),
                ("02", "Error", "严重错误，程序一般无法处理，如 OutOfMemoryError、StackOverflowError。", "amber"),
                ("03", "Exception", "程序可以处理的异常，分为受检异常和运行时异常。", "blue"),
                ("04", "受检异常", "IOException、SQLException 等，编译期强制捕获或声明抛出。", "teal"),
                ("05", "运行时异常", "RuntimeException 及其子类，如空指针、越界，编译器不强制处理。", "green"),
            ]),
            "先分清 Error 与 Exception，再区分受检异常和 RuntimeException。",
            "层级",
        )
    if filename == "12-collection.md":
        return diagram(
            "集合体系一张图",
            "图解",
            _jcards([
                ("01", "List", "有序可重复：ArrayList、LinkedList、Vector。", "teal"),
                ("02", "Set", "不重复：HashSet、TreeSet、LinkedHashSet。", "amber"),
                ("03", "Queue / Deque", "队列与双端队列：ArrayDeque、PriorityQueue。", "blue"),
                ("04", "Map", "键值映射：HashMap、TreeMap、ConcurrentHashMap。", "rose"),
            ]),
            "Collection 是单列集合根接口；Map 是键值映射，单独成体系，不属于 Collection。",
            "全景",
        )
    if filename == "16-io.md":
        return diagram(
            "BIO、NIO 与 AIO",
            "图解",
            _jcompare([
                ("BIO", "同步阻塞", "流模型，一连接一线程；编程简单，连接多了线程开销大。", "teal"),
                ("NIO", "同步非阻塞", "Channel、Buffer、Selector 多路复用；一个线程管理多个连接。", "amber"),
                ("AIO", "异步非阻塞", "基于回调或 Future，I/O 完成后由操作系统通知。", "blue"),
            ]),
            "记住三个关键词：BIO 阻塞、NIO 多路复用、AIO 异步回调。",
            "对比",
        )
    if filename == "21-threadlocal.md":
        return diagram(
            "ThreadLocal 隔离模型",
            "图解",
            _jcompare([
                ("线程 A", "ThreadLocalMap", "每个线程持有自己的 Map，key 是 ThreadLocal 的弱引用，value 是线程副本。", "teal"),
                ("线程 B", "互不干扰", "访问同一个 ThreadLocal 也读到自己 Map 中的值，实现线程隔离。", "amber"),
                ("用后清理", "remove()", "key 被回收后会留下 value 无法访问，线程池场景尤其要在 finally 中 remove。", "rose"),
            ]),
            "数据存在每个线程自己的 ThreadLocalMap 里，不是存在 ThreadLocal 对象里。",
            "模型",
        )
    if filename == "23-juc-tools.md":
        return diagram(
            "四个并发同步工具",
            "图解",
            _jcards([
                ("01", "CountDownLatch", "等待若干线程完成，计数到零放行，一次性。", "teal"),
                ("02", "CyclicBarrier", "一组线程互相等待到屏障点，可重复使用。", "amber"),
                ("03", "Semaphore", "控制同时访问的许可数量，用于限流。", "blue"),
                ("04", "Phaser", "多阶段动态同步，可增删参与线程。", "rose"),
            ]),
            "都用于线程协作：CountDownLatch 等别人，CyclicBarrier 互相等，Semaphore 管许可，Phaser 分阶段。",
            "对比",
        )
    if filename == "28-mybatis.md":
        return diagram(
            "MyBatis 执行流程",
            "图解",
            _jflow([
                ("01", "配置文件 / 注解", "数据源、Mapper、SQL 映射", "teal"),
                ("02", "SqlSessionFactoryBuilder", "解析配置并构建", "amber"),
                ("03", "SqlSessionFactory", "全局单例，创建会话", "blue"),
                ("04", "SqlSession", "一次会话，非线程安全", "teal"),
                ("05", "Executor / Mapper", "执行 SQL、处理结果映射", "amber"),
                ("06", "数据库", "返回结果并关闭会话", "green"),
            ]),
            "核心对象：SqlSessionFactory 全局唯一，SqlSession 每次请求创建并及时关闭。",
            "流程",
        )
    if filename == "32-mysql.md":
        return diagram(
            "索引四件事",
            "图解",
            _jcards([
                ("01", "B+ 树", "非叶子存键和指针，叶子存数据或主键，叶子间有链表。", "teal"),
                ("02", "聚簇索引", "InnoDB 主键索引，叶子节点直接存整行数据。", "amber"),
                ("03", "二级索引", "叶子存主键值，查非索引列需要回表。", "blue"),
                ("04", "覆盖索引", "查询列都在索引里，无需回表，explain 可见 Using index。", "rose"),
            ]),
            "从 B+ 树到聚簇索引、二级索引、回表、覆盖索引，是 MySQL 索引题的主线。",
            "索引",
        )
    return ""


def java_column_pager(index: int, compact: bool = False) -> str:
    chapters = JAVA_COLUMN_CHAPTERS
    items: list[str] = []
    if index > 0:
        prev_path = chapters[index - 1]
        prev_title, _ = first_h1(prev_path.read_text(encoding="utf-8"))
        items.append(
            f'<a class="pager-link prev" href="{java_column_slug(prev_path)}.html">'
            f'<span>← 上一篇</span><strong>{esc(prev_title or prev_path.stem)}</strong></a>'
        )
    else:
        items.append('<span class="pager-link disabled"><span>← 上一篇</span><strong>已经是第一篇</strong></span>')
    items.append(
        f'<a class="pager-link index" href="{JAVA_COLUMN}.html"><span>专栏目录</span><strong>Java 面试全解析</strong></a>'
    )
    if index + 1 < len(chapters):
        next_path = chapters[index + 1]
        next_title, _ = first_h1(next_path.read_text(encoding="utf-8"))
        items.append(
            f'<a class="pager-link next" href="{java_column_slug(next_path)}.html">'
            f'<span>下一篇 →</span><strong>{esc(next_title or next_path.stem)}</strong></a>'
        )
    else:
        items.append('<span class="pager-link disabled"><span>下一篇 →</span><strong>已经是最后一篇</strong></span>')
    cls = "chapter-pager compact" if compact else "chapter-pager"
    return f'<nav class="{cls}" aria-label="章节翻页">' + "".join(items) + "</nav>"


def cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def join_lines(lines: list[str]) -> str:
    out = ""
    for line in lines:
        line = line.strip()
        if not out:
            out = line
        elif re.search(r"[A-Za-z0-9]$", out) and re.match(r"[A-Za-z0-9\u4e00-\u9fff]", line):
            out += " " + line
        elif re.search(r"[\u4e00-\u9fff]$", out) and re.match(r"[A-Za-z0-9]", line):
            out += " " + line
        else:
            out += line
    return out


DOC_TO_PAGE = {
    **{f"docs/interview/review/{slug}.md": f"{slug}.html" for slug, _, _ in REVIEW_ROUTES},
    "docs/book/README.md": "book.html",
    "docs/book/part-01-foundations.md": "book-01-foundations.html",
    "docs/book/part-02-context.md": "book-02-context.html",
    "docs/book/part-03-runtime.md": "book-03-runtime.html",
    "docs/book/part-04-orchestration.md": "book-04-orchestration.html",
    "docs/book/part-05-quality.md": "book-05-quality.html",
    "docs/book/part-06-deliveryai.md": "book-06-deliveryai.html",
    "docs/book/part-07-interview.md": "book-07-interview.html",
    "docs/book/appendix.md": "book-appendix.html",
    "docs/interview/evaluation-flow.md": "evaluation.html",
    "docs/interview/evaluation-qa.md": "evaluation-qa.html",
    "docs/interview/agent-evaluation-practices.md": "evaluation-practices.html",
    "docs/interview/agent-eval-public-update-2026-12.md": "evaluation-practices-2026.html",
    "docs/interview/e2e-flow.md": "e2e.html",
    "docs/interview/e2e-qa.md": "e2e-qa.html",
    "docs/interview/agent-dev-evaluation-a-side.md": "agent-dev-evaluation-a-side.html",
    "docs/projects/e2e.md": "e2e-project.html",
    "docs/architecture/deliveryai-architecture.md": "architecture.html",
    "docs/architecture/deliveryai-public-cloud-architecture.md": "architecture-cloud.html",
    "docs/projects/deliveryai.md": "architecture-project.html",
    "docs/research/ai-customer-service-practice.md": "customer-service.html",
    "docs/research/rag-knowledge-retrieval-dialogue.md": "customer-service-rag.html",
    "docs/research/customer-service-landscape-2026.md": "customer-service-landscape.html",
    "docs/research/ai-workflow-platform-shift.md": "customer-service-platform-shift.html",
    "docs/interview/interview-cheatsheet.md": "interview.html",
    "docs/glossary.md": "glossary.html",
    "docs/knowledge/tech-glossary.md": "glossary.html",
    "docs/knowledge/tech-background.md": "tech-background.html",
    "docs/knowledge/knowledge-system.md": "knowledge-map.html",
    "docs/interview/java-backend/README.md": f"{JAVA_INTERVIEW}.html",
    **{
        path.relative_to(ROOT).as_posix(): f"{java_chapter_slug(path)}.html"
        for path in JAVA_INTERVIEW_CHAPTERS
    },
    "docs/interview/java-interview-column/README.md": f"{JAVA_COLUMN}.html",
    **{
        path.relative_to(ROOT).as_posix(): f"{java_column_slug(path)}.html"
        for path in JAVA_COLUMN_CHAPTERS
    },
}


def resolve_link(url: str, source_path: Path) -> tuple[str, bool]:
    if not url or url.startswith("#"):
        return url, False
    if url.startswith(("http://", "https://", "mailto:")):
        return url, True
    path_part, _, anchor = url.partition("#")
    if not path_part:
        return "#" + anchor, False
    target = (source_path.parent / path_part).resolve()
    try:
        rel = target.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel = None
    if rel is not None:
        page = DOC_TO_PAGE.get(rel)
        if page:
            return page + (("#" + anchor) if anchor else ""), False
    try:
        site_rel = target.relative_to(SITE.resolve()).as_posix()
        return site_rel + (("#" + anchor) if anchor else ""), False
    except ValueError:
        pass
    # Local source files that are not part of the site remain reachable.
    try:
        rel_from_site = Path(os.path.relpath(target, SITE.resolve())).as_posix()
        return rel_from_site + (("#" + anchor) if anchor else ""), False
    except ValueError:
        return url, False


def inline_md(text: str, source_path: Path) -> str:
    code_spans: list[str] = []

    def stash_code(match: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{esc(match.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    text = re.sub(r"`([^`]+)`", stash_code, text)
    text = esc(text)

    def link_repl(match: re.Match[str]) -> str:
        label = match.group(1)
        raw_url = match.group(2)
        href, external = resolve_link(raw_url, source_path)
        target = ' target="_blank" rel="noreferrer"' if external else ""
        return f'<a href="{html.escape(href, quote=True)}"{target}>{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link_repl, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    for idx, code in enumerate(code_spans):
        text = text.replace(f"\x00CODE{idx}\x00", code)
    return text


def strip_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5 :]
    return text


def first_h1(text: str) -> tuple[str | None, str]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^#\s+(.+)$", line)
        if m:
            return m.group(1).strip(), "\n".join(lines[:i] + lines[i + 1 :])
    return None, text


def is_block_start(lines: list[str], i: int) -> bool:
    line = lines[i]
    if not line.strip():
        return True
    if line.lstrip().startswith("```"):
        return True
    if re.match(r"^#{1,5}\s+", line):
        return True
    if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
        return True
    if line.lstrip().startswith(">"):
        return True
    if re.match(r"^!\[[^\]]*\]\([^)]+\)\s*$", line.strip()):
        return True
    if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]):
        return True
    if re.match(r"^\s*([-*]|\d+\.)\s+", line):
        return True
    return False


def render_table(lines: list[str], i: int, source_path: Path) -> tuple[str, int]:
    rows: list[list[str]] = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        raw = lines[i].strip().strip("|")
        cells = [c.strip() for c in raw.split("|")]
        rows.append(cells)
        i += 1
    if len(rows) < 2:
        return "", i
    header = rows[0]
    body = [r for r in rows[2:] if any(c.strip() for c in r)]
    cols = len(header)
    table_attrs = f' class="wide" style="--cols:{cols}"' if cols >= 4 else ""
    out = [f'<div class="table-wrap"><table{table_attrs}><thead><tr>']
    for cell in header:
        out.append(f"<th>{inline_md(cell, source_path)}</th>")
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>")
        for idx, cell in enumerate(row):
            tag = "th" if idx == 0 else "td"
            out.append(f"<{tag}>{inline_md(cell, source_path)}</{tag}>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out), i


def parse_list_items(lines: list[str], i: int) -> tuple[list[tuple[int, bool, str]], int]:
    items: list[tuple[int, bool, str]] = []
    while i < len(lines):
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", lines[i])
        if not m:
            if items and lines[i].strip() and lines[i].startswith("  "):
                indent, ordered, text = items[-1]
                items[-1] = (indent, ordered, text + " " + lines[i].strip())
                i += 1
                continue
            break
        indent = len(m.group(1))
        ordered = m.group(2) not in {"-", "*"}
        items.append((indent, ordered, m.group(3).strip()))
        i += 1
    return items, i


def build_list_html(items: list[tuple[int, bool, str]], start: int, source_path: Path) -> tuple[str, int]:
    if start >= len(items):
        return "", start
    base_indent, ordered = items[start][0], items[start][1]
    tag = "ol" if ordered else "ul"
    out = [f'<{tag} class="md-list">']
    i = start
    while i < len(items) and items[i][0] == base_indent and items[i][1] == ordered:
        _, _, text = items[i]
        i += 1
        out.append(f"<li>{inline_md(text, source_path)}")
        if i < len(items) and items[i][0] > base_indent:
            child, i = build_list_html(items, i, source_path)
            out.append(child)
        out.append("</li>")
    out.append(f"</{tag}>")
    return "".join(out), i


SEQ_PARTICIPANT_RE = re.compile(r"^(?:participant|actor)\s+([A-Za-z0-9_]+)(?:\s+as\s+(.+))?$")
SEQ_MSG_RE = re.compile(r"^([A-Za-z0-9_]+)\s*(->>|-->>|->|-->)\s*([A-Za-z0-9_]+)\s*:\s*(.+)$")


def parse_sequence(code: str) -> tuple[list[str], list[tuple], bool] | None:
    """Parse the Mermaid sequence subset used in docs; return None when unsupported."""
    lines = [line.strip() for line in code.splitlines() if line.strip()]
    if not lines or lines[0] != "sequenceDiagram":
        return None
    participants: list[str] = []
    ids: dict[str, int] = {}
    steps: list[tuple] = []
    autonumber = False
    depth = 0
    for line in lines[1:]:
        if line.startswith("%%"):
            continue
        if line == "autonumber":
            autonumber = True
            continue
        part = SEQ_PARTICIPANT_RE.match(line)
        if part:
            pid = part.group(1)
            if pid not in ids:
                ids[pid] = len(participants)
                participants.append((part.group(2) or pid).strip())
            continue
        if line == "alt" or line.startswith("alt "):
            steps.append(("alt", line[3:].strip()))
            depth += 1
            continue
        if line == "else" or line.startswith("else "):
            if depth == 0:
                return None
            steps.append(("else", line[4:].strip()))
            continue
        if line == "end":
            if depth == 0:
                return None
            steps.append(("end",))
            depth -= 1
            continue
        msg = SEQ_MSG_RE.match(line)
        if msg:
            src, arrow, dst, text = msg.groups()
            for pid in (src, dst):
                if pid not in ids:
                    ids[pid] = len(participants)
                    participants.append(pid)
            kind = "reply" if arrow.startswith("--") else "call"
            steps.append((kind, ids[src], ids[dst], text.strip()))
            continue
        return None
    if depth or not participants or not any(step[0] in ("call", "reply") for step in steps):
        return None
    return participants, steps, autonumber


def seq(participants: list[str], steps: list[tuple], autonumber: bool = True) -> str:
    """Render an HTML/CSS sequence diagram: columns are participants, rows are steps."""
    cols = len(participants)
    out = [f'<div class="seq" style="--seq-cols:{cols}">', '<div class="seq-actors">']
    for label in participants:
        out.append(f'<div class="seq-actor">{esc(label)}</div>')
    out.append("</div>")
    out.append('<div class="seq-body">')
    for idx in range(cols):
        left = (idx + 0.5) / cols * 100
        out.append(f'<span class="seq-rail" aria-hidden="true" style="left:{left:.4f}%"></span>')
    number = 0
    open_branches = 0
    for step in steps:
        kind = step[0]
        if kind in ("alt", "else"):
            if kind == "else":
                out.append("</div>")
            else:
                open_branches += 1
            out.append('<div class="seq-branch">')
            out.append(
                f'<div class="seq-branch-head"><span class="seq-tag">{kind}</span>'
                f"<span>{esc(step[1])}</span></div>"
            )
            continue
        if kind == "end":
            out.append("</div>")
            open_branches -= 1
            continue
        _, src, dst, text = step
        if autonumber:
            number += 1
        if src == dst:
            cls = "seq-step is-self"
            style = f"grid-column:{src + 1} / {src + 2}"
        else:
            lo, hi = (src, dst) if src < dst else (dst, src)
            span = hi - lo + 1
            style = f"grid-column:{lo + 1} / {hi + 2};--seq-inset:{50 / span:.4f}%"
            cls = "seq-step"
            if kind == "reply":
                cls += " is-reply"
            if src > dst:
                cls += " is-left"
        no = f'<span class="seq-no">{number}</span>' if autonumber else ""
        loop = '<span class="seq-loop" aria-hidden="true">↻</span>' if src == dst else ""
        out.append(
            f'<div class="{cls}" style="{style}"><span class="seq-msg">'
            f'{no}{loop}<span class="seq-text">{esc(text)}</span></span></div>'
        )
    out.extend("</div>" for _ in range(open_branches))
    out.append("</div></div>")
    return "".join(out)


def seq_figure(participants: list[str], steps: list[tuple], autonumber: bool = True) -> str:
    return (
        '<div class="diagram-card seq-card"><div class="diagram-body">'
        f"{seq(participants, steps, autonumber)}"
        "</div></div>"
    )


@dataclass
class FlowNode:
    id: str
    label: str
    shape: str = "rect"
    group: str | None = None


@dataclass
class FlowEdge:
    src: str
    dst: str
    label: str = ""
    style: str = "solid"


@dataclass
class FlowGroup:
    id: str
    title: str
    direction: str = ""


@dataclass
class Flowchart:
    direction: str
    nodes: dict[str, FlowNode]
    edges: list[FlowEdge]
    groups: list[FlowGroup]
    order: list[str]


FLOW_HEADER_RE = re.compile(r"^(?:flowchart|graph)\s+(TD|TB|LR|RL|BT)$")
FLOW_SUBGRAPH_RE = re.compile(r'^subgraph\s+([A-Za-z0-9_]+)(?:\["(.*)"\])?$')
FLOW_NODE_TOKEN_RE = re.compile(r"^([A-Za-z0-9_]+)(.*)$")
FLOW_EDGE_SPLIT_RE = re.compile(r'\s*(<-->|-\.->|-->|---|==>)\s*(?:\|([^|]*)\|)?')
FLOW_SHAPES = (
    (re.compile(r'^\["(.*)"\]$'), "rect"),
    (re.compile(r'^\{"(.*)"\}$'), "decision"),
    (re.compile(r'^\("(.*)"\)$'), "round"),
)


def _flow_label(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1]
    return text.replace('\\"', '"').strip()


def parse_flowchart(code: str) -> Flowchart | None:
    lines = [line.strip() for line in code.splitlines() if line.strip()]
    if not lines:
        return None
    header = FLOW_HEADER_RE.match(lines[0])
    if not header:
        return None
    direction = header.group(1)
    nodes: dict[str, FlowNode] = {}
    edges: list[FlowEdge] = []
    groups: list[FlowGroup] = []
    order: list[str] = []
    stack: list[FlowGroup] = []

    def add_node(token: str) -> str | None:
        match = FLOW_NODE_TOKEN_RE.match(token)
        if not match:
            return None
        node_id, rest = match.group(1), match.group(2).strip()
        label = None
        shape = "rect"
        if rest:
            for pattern, candidate_shape in FLOW_SHAPES:
                shape_match = pattern.match(rest)
                if shape_match:
                    label = _flow_label(shape_match.group(1))
                    shape = candidate_shape
                    break
            if label is None:
                return None
        group_id = stack[-1].id if stack else None
        if node_id not in nodes:
            nodes[node_id] = FlowNode(node_id, label or node_id, shape, group_id)
            order.append(node_id)
        elif label is not None:
            nodes[node_id].label = label
            nodes[node_id].shape = shape
        return node_id

    for line in lines[1:]:
        if line.startswith("%%") or line.startswith("classDef ") or line.startswith("class ") or line.startswith("style ") or line.startswith("linkStyle "):
            continue
        subgraph = FLOW_SUBGRAPH_RE.match(line)
        if subgraph:
            group = FlowGroup(subgraph.group(1), _flow_label(subgraph.group(2) or subgraph.group(1)))
            groups.append(group)
            stack.append(group)
            continue
        if line == "end":
            if not stack:
                return None
            stack.pop()
            continue
        if line.startswith("direction "):
            value = line.split(None, 1)[1].strip()
            if value not in {"TD", "TB", "LR", "RL", "BT"}:
                return None
            if stack:
                stack[-1].direction = value
            else:
                direction = value
            continue
        parts = FLOW_EDGE_SPLIT_RE.split(line)
        if len(parts) == 1:
            if add_node(line) is None:
                return None
            continue
        previous = add_node(parts[0].strip())
        if previous is None:
            return None
        for index in range(1, len(parts), 3):
            op = parts[index]
            label = _flow_label(parts[index + 1] or "")
            if op == "<-->":
                return None
            target = add_node(parts[index + 2].strip())
            if target is None:
                return None
            style = "dotted" if op == "-.->" else "line" if op == "---" else "solid"
            edges.append(FlowEdge(previous, target, label, style))
            previous = target
    if stack:
        return None
    if not nodes:
        return None
    return Flowchart(direction, nodes, edges, groups, order)


def _flow_node_html(node: FlowNode, incoming: list[FlowEdge]) -> str:
    lines = [part.strip() for part in re.split(r"<br\s*/?>", node.label) if part.strip()]
    title = lines[0] if lines else node.id
    desc = " · ".join(lines[1:]) if len(lines) > 1 else ""
    tags = [edge.label for edge in incoming if edge.label]
    tag_html = f'<span class="mflow-edge-tag">{esc(" · ".join(tags))}</span>' if tags else ""
    kicker = "判断" if node.shape == "decision" else ""
    kicker_html = f'<span class="node-kicker">{esc(kicker)}</span>' if kicker else ""
    desc_html = f'<span class="node-desc">{esc(desc)}</span>' if desc else ""
    cls = "flow-node is-decision" if node.shape == "decision" else "flow-node"
    return f'<div class="{cls}">{tag_html}{kicker_html}<strong>{esc(title)}</strong>{desc_html}</div>'


def _flow_chain_html(ids: list[str], fc: Flowchart, direction: str, arrow: str | None = None) -> str:
    arrow = arrow or ("→" if direction in {"LR", "RL"} else "↓")
    parts: list[str] = []
    for index, node_id in enumerate(ids):
        group = fc.nodes[node_id].group
        incoming = [edge for edge in fc.edges if edge.dst == node_id and fc.nodes[edge.src].group == group]
        parts.append(_flow_node_html(fc.nodes[node_id], incoming))
        if index < len(ids) - 1:
            next_id = ids[index + 1]
            connected = any(edge.src == node_id and edge.dst == next_id for edge in fc.edges)
            if connected:
                parts.append(f'<div class="flow-arrow" aria-hidden="true">{arrow}</div>')
    return "".join(parts)


def _flow_layers(fc: Flowchart) -> tuple[list[list[str]], list[FlowEdge]]:
    order_index = {node_id: index for index, node_id in enumerate(fc.order)}
    adjacency: dict[str, list[FlowEdge]] = {node_id: [] for node_id in fc.order}
    for edge in fc.edges:
        if edge.src != edge.dst and order_index[edge.src] < order_index[edge.dst]:
            adjacency.setdefault(edge.src, []).append(edge)
    state: dict[str, int] = {}
    back_edges: set[int] = set()

    def dfs(node_id: str) -> None:
        state[node_id] = 1
        for edge in adjacency.get(node_id, []):
            if state.get(edge.dst, 0) == 0:
                dfs(edge.dst)
            elif state.get(edge.dst) == 1:
                back_edges.add(id(edge))
        state[node_id] = 2

    for node_id in fc.order:
        if state.get(node_id, 0) == 0:
            dfs(node_id)

    forward = [
        edge
        for edge in fc.edges
        if id(edge) not in back_edges and edge.src != edge.dst and order_index[edge.src] < order_index[edge.dst]
    ]
    indegree = {node_id: 0 for node_id in fc.order}
    for edge in forward:
        indegree[edge.dst] += 1
    layer = {node_id: 0 for node_id in fc.order}
    queue = [node_id for node_id in fc.order if indegree[node_id] == 0]
    while queue:
        node_id = queue.pop(0)
        for edge in forward:
            if edge.src != node_id:
                continue
            layer[edge.dst] = max(layer[edge.dst], layer[node_id] + 1)
            indegree[edge.dst] -= 1
            if indegree[edge.dst] == 0:
                queue.append(edge.dst)
    buckets: dict[int, list[str]] = {}
    for node_id in fc.order:
        buckets.setdefault(layer[node_id], []).append(node_id)
    layers = [buckets[key] for key in sorted(buckets)]
    cross_edges = [
        edge
        for edge in fc.edges
        if edge.src != edge.dst and (order_index[edge.dst] < order_index[edge.src] or layer[edge.dst] <= layer[edge.src])
    ]
    return layers, cross_edges


def _flow_figure(fc: Flowchart) -> str:
    def edge_notes(edge: FlowEdge) -> str:
        arrow = "⇢" if edge.style == "line" else "→"
        label = f"（{esc(edge.label)}）" if edge.label else ""
        return f'<span>{esc(fc.nodes[edge.src].label.split("<br")[0])} {arrow} {esc(fc.nodes[edge.dst].label.split("<br")[0])}{label}</span>'

    if fc.groups:
        group_ids = {group.id for group in fc.groups}
        blocks: list[str] = []
        for group in fc.groups:
            ids = [node_id for node_id in fc.order if fc.nodes[node_id].group == group.id]
            if not ids:
                continue
            group_edges = [edge for edge in fc.edges if edge.src in ids and edge.dst in ids]
            if group_edges:
                inner = f'<div class="mflow-chain is-lr">{_flow_chain_html(ids, fc, "LR", "→")}</div>'
            else:
                nodes_html = "".join(_flow_node_html(fc.nodes[node_id], []) for node_id in ids)
                inner = f'<div class="mflow-layer">{nodes_html}</div>'
            blocks.append(
                '<div class="mflow-group">'
                f'<div class="mflow-group-title">{esc(group.title)}</div>'
                f"{inner}</div>"
            )
        outside = [node_id for node_id in fc.order if fc.nodes[node_id].group not in group_ids]
        if outside:
            blocks.append(f'<div class="mflow-chain is-{fc.direction.lower()}">{_flow_chain_html(outside, fc, fc.direction)}</div>')
        cross = [edge for edge in fc.edges if fc.nodes[edge.src].group != fc.nodes[edge.dst].group]
        notes = f'<div class="branch-note">{"".join(edge_notes(edge) for edge in cross)}</div>' if cross else ""
        return f'<div class="mflow">{"".join(blocks)}{notes}</div>'

    outgoing: dict[str, int] = {}
    incoming: dict[str, int] = {}
    for edge in fc.edges:
        outgoing[edge.src] = outgoing.get(edge.src, 0) + 1
        incoming[edge.dst] = incoming.get(edge.dst, 0) + 1
    is_chain = all(outgoing.get(node_id, 0) <= 1 for node_id in fc.order) and all(incoming.get(node_id, 0) <= 1 for node_id in fc.order)
    if is_chain and len(fc.order) > 1:
        ids = list(fc.order)
        if len(ids) <= 4:
            return f'<div class="mflow-chain is-{fc.direction.lower()}">{_flow_chain_html(ids, fc, fc.direction)}</div>'
        per_row = 4
        rows: list[str] = []
        for start in range(0, len(ids), per_row):
            chunk = ids[start : start + per_row]
            rows.append(f'<div class="mflow-chain is-{fc.direction.lower()}">{_flow_chain_html(chunk, fc, fc.direction, "→")}</div>')
        separator = '<div class="mflow-continue" aria-hidden="true">↓</div>'
        return f'<div class="mflow">{separator.join(rows)}</div>'

    layers, cross_edges = _flow_layers(fc)
    layer_index = {node_id: idx for idx, layer in enumerate(layers) for node_id in layer}
    incoming_by_node: dict[str, list[FlowEdge]] = {node_id: [] for node_id in fc.order}
    for edge in fc.edges:
        if layer_index[edge.dst] > layer_index[edge.src]:
            incoming_by_node[edge.dst].append(edge)
    if fc.direction in {"LR", "RL"}:
        columns: list[str] = []
        for idx, layer in enumerate(layers):
            nodes_html = "".join(_flow_node_html(fc.nodes[node_id], incoming_by_node[node_id]) for node_id in layer)
            columns.append(f'<div class="mflow-col">{nodes_html}</div>')
            if idx < len(layers) - 1:
                columns.append('<div class="mflow-arrow" aria-hidden="true">→</div>')
        body = f'<div class="mflow is-lr">{"".join(columns)}</div>'
    else:
        rows_html: list[str] = []
        for idx, layer in enumerate(layers):
            nodes_html = "".join(_flow_node_html(fc.nodes[node_id], incoming_by_node[node_id]) for node_id in layer)
            rows_html.append(f'<div class="mflow-layer">{nodes_html}</div>')
            if idx < len(layers) - 1:
                rows_html.append('<div class="mflow-arrow" aria-hidden="true">↓</div>')
        body = f'<div class="mflow">{"".join(rows_html)}</div>'
    notes = f'<div class="branch-note">{"".join(edge_notes(edge) for edge in cross_edges)}</div>' if cross_edges else ""
    return body + notes


def flow_figure(fc: Flowchart) -> str:
    return f'<div class="diagram-card mflow-card"><div class="diagram-body">{_flow_figure(fc)}</div></div>'


STATE_HEADER_RE = re.compile(r"^stateDiagram(?:-v2)?$")
STATE_TRANSITION_RE = re.compile(r"^(\[\*\]|[A-Za-z0-9_]+)\s*-->\s*(\[\*\]|[A-Za-z0-9_]+)(?:\s*:\s*(.+))?$")


def parse_state_diagram(code: str) -> tuple[list[str], list[tuple[str, str, str]], str] | None:
    lines = [line.strip() for line in code.splitlines() if line.strip()]
    if not lines or not STATE_HEADER_RE.match(lines[0]):
        return None
    transitions: list[tuple[str, str, str]] = []
    notes: list[str] = []
    in_note = False
    for line in lines[1:]:
        if line.startswith("note "):
            in_note = True
            continue
        if in_note:
            if line == "end note":
                in_note = False
            else:
                notes.append(line)
            continue
        if line.startswith("%%") or line.startswith("classDef ") or line.startswith("class "):
            continue
        match = STATE_TRANSITION_RE.match(line)
        if not match:
            return None
        transitions.append((match.group(1), match.group(2), (match.group(3) or "").strip()))
    if not transitions:
        return None
    states: list[str] = []
    for src, dst, _ in transitions:
        for state in (src, dst):
            if state != "[*]" and state not in states:
                states.append(state)
    return states, transitions, " ".join(notes)


def state_figure(parsed: tuple[list[str], list[tuple[str, str, str]], str]) -> str:
    states, transitions, note = parsed
    outgoing: dict[str, list[tuple[str, str]]] = {}
    for src, dst, label in transitions:
        outgoing.setdefault(src, []).append((dst, label))
    best_path: list[str] = []
    error_states = {state for state in states if re.search(r"FAIL|CANCEL|ERROR", state, re.I)}

    def walk(state: str, path: list[str]) -> None:
        nonlocal best_path
        if len(path) > len(best_path):
            best_path = list(path)
        for dst, _ in outgoing.get(state, []):
            if dst == "[*]" or dst in path or dst in error_states:
                continue
            walk(dst, path + [dst])

    walk("[*]", [])
    if not best_path:
        def walk_all(state: str, path: list[str]) -> None:
            nonlocal best_path
            if len(path) > len(best_path):
                best_path = list(path)
            for dst, _ in outgoing.get(state, []):
                if dst == "[*]" or dst in path:
                    continue
                walk_all(dst, path + [dst])

        walk_all("[*]", [])
    accents = ["amber", "teal", "blue", "blue", "green"]
    pills: list[str] = []
    for index, state in enumerate(best_path):
        accent = accents[min(index, len(accents) - 1)]
        pills.append(f'<span class="state-pill accent-{accent}">{esc(state)}</span>')
        if index < len(best_path) - 1:
            pills.append('<span class="state-arrow">→</span>')
    main_edges = {(best_path[i], best_path[i + 1]) for i in range(len(best_path) - 1)}
    branches = [
        f'<span>↳ {esc(src)} → {esc(dst)}{f"（{esc(label)}）" if label else ""}</span>'
        for src, dst, label in transitions
        if (src, dst) not in main_edges and src != "[*]" and dst != "[*]"
    ]
    body = f'<div class="state-flow">{"".join(pills)}</div>'
    if branches:
        body += f'<div class="state-branch">{"".join(branches)}</div>'
    if note:
        body += f'<div class="branch-note"><span>{esc(note)}</span></div>'
    return f'<div class="diagram-card mflow-card"><div class="diagram-body">{body}</div></div>'


def render_code(lang: str, code: str) -> str:
    if lang.lower() == "mermaid":
        source = (
            '<details class="mermaid-source"><summary>Mermaid 图示源码</summary>'
            f'<pre><code class="language-mermaid">{esc(code)}</code></pre></details>'
        )
        parsed = parse_sequence(code)
        if parsed:
            return seq_figure(*parsed) + source
        flow = parse_flowchart(code)
        if flow:
            return flow_figure(flow) + source
        state = parse_state_diagram(code)
        if state:
            return state_figure(state) + source
        return source
    cls = f' class="language-{esc(lang)}"' if lang else ""
    return f'<div class="code-wrap"><pre><code{cls}>{esc(code)}</code></pre></div>'


def render_markdown(
    text: str,
    source_path: Path,
    heading_start: int = 1,
) -> tuple[str, list[tuple[int, str, str]], int]:
    text = strip_frontmatter(text)
    lines = text.splitlines()
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    heading_no = heading_start
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.lstrip().startswith("```"):
            lang = line.strip()[3:].strip()
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            out.append(render_code(lang, "\n".join(code_lines)))
            continue
        heading = re.match(r"^(#{1,5})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if level == 1:
                i += 1
                continue
            hid = f"sec-{heading_no}"
            heading_no += 1
            toc.append((level, title, hid))
            q_attr = ' class="md-q"' if re.match(r"^\d+[.、]\s*\S", title) else ""
            out.append(f'<h{level} id="{hid}"{q_attr}>{inline_md(title, source_path)}</h{level}>')
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>")
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]):
            table_html, i = render_table(lines, i, source_path)
            out.append(table_html)
            continue
        if line.lstrip().startswith(">"):
            quote_lines: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote_lines.append(lines[i].lstrip()[1:].lstrip())
                i += 1
            quote_html, quote_toc, heading_no = render_markdown(
                "\n".join(quote_lines), source_path, heading_no
            )
            out.append(f"<blockquote>{quote_html}</blockquote>")
            toc.extend(quote_toc)
            continue
        image = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", line.strip())
        if image:
            alt, src = image.group(1).strip(), image.group(2).strip()
            href, external = resolve_link(src, source_path)
            target = ' target="_blank" rel="noreferrer"' if external else ""
            caption = f"<figcaption>{esc(alt)}</figcaption>" if alt else ""
            figure_class = "book-figure flowchart-figure" if href.startswith("assets/flowcharts/") else "book-figure"
            out.append(
                f'<figure class="{figure_class}">'
                f'<a href="{html.escape(href, quote=True)}"{target}>'
                f'<img src="{html.escape(href, quote=True)}" alt="{html.escape(alt, quote=True)}" loading="lazy">'
                "</a>"
                f"{caption}</figure>"
            )
            i += 1
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", line):
            items, i = parse_list_items(lines, i)
            list_html, consumed = build_list_html(items, 0, source_path)
            out.append(list_html)
            continue
        para: list[str] = []
        while i < len(lines) and not is_block_start(lines, i):
            para.append(lines[i].strip())
            i += 1
        if para:
            out.append(f"<p>{inline_md(join_lines(para), source_path)}</p>")
    return "\n".join(out), toc, heading_no


@dataclass
class SourcePart:
    path: Path
    title: str | None = None
    sections: list[str] | None = None


def extract_sections(text: str, prefixes: list[str]) -> str:
    lines = text.splitlines()
    out: list[str] = []
    current = False
    for line in lines:
        if line.startswith("## "):
            heading = line[3:].strip()
            current = any(heading.startswith(prefix) for prefix in prefixes)
        if current:
            out.append(line)
    return "\n".join(out).strip()


def render_source(part: SourcePart, heading_start: int) -> tuple[str, list[tuple[int, str, str]], int, str]:
    raw = part.path.read_text(encoding="utf-8")
    title, body = first_h1(raw)
    if part.sections is not None:
        body = extract_sections(body, part.sections)
    part_title = part.title or title or part.path.stem
    body_html, toc, next_heading = render_markdown(body, part.path, heading_start)
    return part_title, body_html, toc, next_heading


def flowchart_asset(name: str, title: str) -> str:
    asset = f"assets/flowcharts/{name}"
    elements = json.loads((SITE / f"{asset}.excalidraw").read_text(encoding="utf-8"))["elements"]
    labels = [element["text"] for element in elements if element["type"] == "text" and not element["isDeleted"]]
    description = "".join(f'<li>{esc(" · ".join(label.splitlines()))}</li>' for label in labels)
    return (
        '<figure class="book-figure flowchart-figure">'
        f'<a href="{asset}.png"><img src="{asset}.png" alt="{html.escape(title, quote=True)}" loading="lazy"></a>'
        f'<figcaption><a href="{asset}.excalidraw" download>可编辑源文件</a></figcaption>'
        '</figure>'
        f'<details class="flowchart-text"><summary>图中文字</summary><ul>{description}</ul></details>'
    )


def diagram(title: str, kicker: str, body: str, caption: str, badge: str = "") -> str:
    badge_html = f'<span class="diagram-badge">{esc(badge)}</span>' if badge else ""
    return (
        '<section class="diagram-card">'
        '<div class="diagram-head"><div>'
        f'<span class="diagram-kicker">{esc(kicker)}</span>'
        f"<h2>{esc(title)}</h2>"
        f"</div>{badge_html}</div>"
        f'<div class="diagram-body">{body}</div>'
        f'<p class="diagram-caption">{esc(caption)}</p>'
        "</section>"
    )


def eval_diagrams() -> str:
    systems = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-amber"><span class="col-kicker">事后 / 批量</span><h3>离线评测中心</h3><p>评测集、评估器、实验、Case、报告；把结果沉淀为可复跑的数据。</p></div>'
        + '<div class="compare-col accent-rose"><span class="col-kicker">执行中 / 门禁</span><h3>工作流节点评估</h3><p>节点级 gate：检查交付是否满足冻结要求，产出 passed / failed 与处置。</p></div>'
        + '<div class="compare-col accent-teal"><span class="col-kicker">人工发起 / 改进</span><h3>评测优化系统</h3><p>问题池 → 评测集 → 基线 / 候选 → 报告 → 人工采纳，把分数接到改动。</p></div>'
        + "</div>"
    )
    loop = flowchart_asset("site-eval-02", "评测优化的端到端闭环")
    graders = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-teal"><span class="col-kicker">确定性</span><h3>代码评分</h3><p>测试、状态检查、格式、工具参数、静态分析。快、可复现，但对合理变体容易误杀。</p></div>'
        + '<div class="compare-col accent-blue"><span class="col-kicker">开放式</span><h3>模型裁判</h3><p>Rubric、自然语言断言、成对比较。能处理主观质量，但需要校准偏差和多次运行。</p></div>'
        + '<div class="compare-col accent-amber"><span class="col-kicker">校准</span><h3>人工评分</h3><p>专家抽检、争议仲裁、校准裁判模型。最接近真实判断，但慢且贵。</p></div>'
        + "</div>"
    )
    states = (
        '<div class="stack">'
        '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>优化任务：评测集有没有准备好</strong>'
        '<div class="state-flow">'
        '<span class="state-pill accent-amber">PENDING_GENERATION</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-teal">GENERATING</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">UPLOADING</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">IMPORTING</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-green">READY</span>'
        '</div>'
        '<div class="state-branch"><span>↳ 任一阶段明确失败 → FAILED</span><span>↳ 取消 → CANCELLED</span><span>↳ 结果不明 → 保留阶段等待对账</span><span>↳ FAILED / CANCELLED → 原地重置 attempt_no + 1</span></div>'
        '</div></div>'
        '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>工作流优化：工作流改得怎么样</strong>'
        '<div class="state-flow">'
        '<span class="state-pill accent-teal">baseline-evaluation</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">analyze-report</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-amber">optimize-candidate</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-rose">evaluate-candidate</span>'
        '</div>'
        '<div class="state-branch"><span>↳ 全部 succeeded / skipped → COMPLETED</span><span>↳ 结果：FINAL_REPORT / NO_CHANGES / COMPLETED_WITHOUT_REPORT</span><span>↳ 采纳是单独的人工动作</span></div>'
        '</div></div>'
        '</div>'
    )
    blockers = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-amber"><span class="col-kicker">卡点 1</span><h3>外部写入结果不明</h3><p>三态处理：撤销意图可重试、明确 4xx 进 FAILED、超时保留阶段等对账；不自动重试。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">卡点 2</span><h3>任务不收敛</h3><p>GetOptimizationTask 到期推进导入，30s 节流、缓存上限 1024、用任务自己的身份。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">卡点 3</span><h3>重新发起裂历史</h3><p>原地重置 + attempt_no；唯一键加轮次，旧轮次归档隐藏，任务 ID 不变。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">卡点 4</span><h3>报告不可比</h3><p>ReportsComparable 校验同 benchmark / 同 case 集；不可比不生成 comparison，只列 delta。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">卡点 5</span><h3>门禁通过率虚高</h3><p>分母用全部实例节点，含没有门禁记录的节点；同一节点多次评估取第一条。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">卡点 6</span><h3>采纳并发 / 重复点击</h3><p>锁任务行 → 锁候选工作流 → 改名、eval→custom、写回 ID；重复调用幂等返回。</p></div>'
        '</div>'
    )
    answer = flowchart_asset("site-eval-06", "面试答题五步")
    return (
        diagram("三套评测系统，别混在一起", "图 01", systems, "离线评测负责打分，节点评估负责执行中的门禁，评测优化负责把问题接到改动与采纳。", "边界")
        + diagram("评测优化的端到端闭环", "图 02", loop, "每一步都有冻结输入和状态；报告由后端生成，comparison 只列 delta，最后由人决定是否采纳。", "闭环")
        + diagram("评分器组合", "图 03", graders, "代码优先、模型补主观、人工做校准；没有一种评分器能单独覆盖 Agent 的全部行为。", "方法")
        + diagram("两条状态线：任务与工作流优化", "图 04", states, "任务状态管评测集有没有准备好，工作流阶段管工作流改得怎么样；评测集 READY 之前不能发起优化。", "状态")
        + diagram("六个卡点与解法", "图 05", blockers, "面试里先讲现象和根因，再讲方案、取舍和验证；不要把“接口能调通”说成“闭环验收”。", "卡点")
        + diagram("面试答题五步", "图 06", answer, "结论 → 背景 → 实现 → 验证 → 取舍 / 风险；每步带一个具体状态机或失败恢复例子。", "答题")
    )


def e2e_diagrams() -> str:
    layers = (
        '<div class="stack">'
        + '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>事实源</strong><p>IDL pin · Action scope · EnvRegistry · Ginkgo labels · UI manifest / profile</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>执行</strong><p>API Ginkgo · UI agent-browser · quality-gate DAG · probe</p></div></div>'
        + '<div class="stack-layer accent-amber"><span class="layer-index">03</span><div><strong>证据</strong><p>JUnit / JSON · 截图 · 日志 · fixture / cleanup 账本</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">04</span><div><strong>判定</strong><p>FINAL_VERDICT · 失败归因 · RELEASE_DECISION · 固定报告</p></div></div>'
        + "</div>"
    )
    ui = flowchart_asset("site-e2e-02", "UI 两段式 Agent 协议")
    dag = flowchart_asset("site-e2e-03", "固定质量门禁 DAG")
    verdict = flowchart_asset("site-e2e-04", "测试事实与发布判断分离")
    return (
        diagram("E2E 的四层结构", "图 01", layers, "测试不是“跑一下”，而是事实源、执行、证据和判定的完整链路。", "分层")
        + diagram("UI 两段式 Agent 协议", "图 02", ui, "调度器不能同步 exec 一个 Agent，所以用文件交接；runner 只校验，不补写 PASS。", "协议")
        + diagram("固定质量门禁 DAG", "图 03", dag, "required 节点只有 PASSED 放行；gate-aggregate 无条件执行并保留上游失败原因。", "门禁")
        + diagram("测试事实与发布判断分离", "图 04", verdict, "环境问题、测试问题和待核查项保留原始异常，不自动阻塞；只有确认产品缺陷阻塞发布。", "双层")
    )


def arch_diagrams() -> str:
    control = flowchart_asset("site-arch-01", "控制面与执行面")
    domain = flowchart_asset("site-arch-02", "从需求到 Agent Turn")
    turn = (
        '<div class="state-flow">'
        '<span class="state-pill accent-amber">pending</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-teal">ready</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">running</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-green">succeeded</span>'
        '<div class="state-branch"><span>↳ cancel_requested → cancelled</span><span>↳ lease 过期 → ready / failed</span><span>↳ 回传失败 → failed</span></div>'
        "</div>"
    )
    tenant = (
        '<div class="tenant-grid">'
        '<div class="tenant-box accent-rose"><span class="col-kicker">一级边界</span><h3>Account</h3><p>认证 Principal 绑定 AccountID；所有租户查询强制带 account_id。</p></div>'
        '<div class="tenant-box accent-amber"><span class="col-kicker">空间边界</span><h3>Product</h3><p>Product 子资源同时带 account_id + product_id；成员与角色决定动作。</p></div>'
        '<div class="tenant-box accent-teal"><span class="col-kicker">资源边界</span><h3>Action / Resource</h3><p>Repository 作用域查询 + Service 授权；异步任务恢复租户上下文。</p></div>'
        "</div>"
    )
    return (
        diagram("控制面与执行面", "图 01", control, "API 不直接跑长任务；Orchestrator、Daemon、Sandbox 和模型服务各管一段生命周期。", "全景")
        + diagram("从需求到 Agent Turn", "图 02", domain, "工作流是统一执行载体；Workflow 保存 AgentSession / Turn 的 ID，Agent 领域不反向感知 Workflow。", "领域")
        + diagram("Agent Turn 状态与 Lease", "图 03", turn, "Claim 成功才进入 running；取消、失联、超时都通过 lease fencing 和状态机收敛。", "状态机")
        + diagram("多租户三层边界", "图 04", tenant, "AccountID 是一级租户，ProductID 是空间隔离，Action 和 Repository 共同守住资源边界。", "隔离")
    )


def cs_diagrams() -> str:
    rag = flowchart_asset("site-cs-01", "从 RAG 到生产级 Harness")
    stages = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">探索期</span><h3>安全评测守底线</h3><p>多类别风险测试集、风控拦截与止损，先压线上风险浓度。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">增长期</span><h3>对话效果评测</h3><p>UserAgent 多轮预演、1:1 工程环境复刻、裁判模型元评估与人工校准。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">爆发期</span><h3>多 Agent 复用</h3><p>语音客服、自动化工作流等场景复用评测框架、方法论和工程链路。</p></div></div>'
        "</div>"
    )
    tools = flowchart_asset("site-cs-03", "虚拟工具与实体工具")
    return (
        diagram("从 RAG 到生产级 Harness", "图 01", rag, "RAG 解决知识供给，Harness 解决上下文、工具、澄清、观测和灰度；两者缺一不可。", "链路")
        + diagram("客服评测体系三阶段", "图 02", stages, "先安全、再效果、再复用；评测框架和工程链路最终要服务多个场景。", "演进")
        + diagram("虚拟工具与实体工具", "图 03", tools, "信息核验可以反复调用；产生真实业务影响的工具必须用户确认后执行。", "工具")
    )


def interview_diagrams() -> str:
    map_html = (
        '<div class="topic-grid four">'
        '<a class="topic-card accent-teal" href="evaluation.html"><span class="topic-index">01</span><h3>Agent 评测</h3><p>问题池、评测集、基线 / 候选、报告、采纳</p><span class="topic-meta">44 问</span></a>'
        '<a class="topic-card accent-amber" href="e2e.html"><span class="topic-index">02</span><h3>端到端测试</h3><p>API / UI、两段式协议、固定 DAG、发布判断</p><span class="topic-meta">61 问</span></a>'
        '<a class="topic-card accent-blue" href="architecture.html"><span class="topic-index">03</span><h3>技术架构</h3><p>控制面 / 执行面、Workflow、Turn、租户隔离</p><span class="topic-meta">架构</span></a>'
        '<a class="topic-card accent-rose" href="customer-service.html"><span class="topic-index">04</span><h3>智能客服</h3><p>RAG、Harness、工具、评测、沙箱</p><span class="topic-meta">研究</span></a>'
        "</div>"
    )
    answer = flowchart_asset("site-interview-02", "面试答题四步法")
    return (
        diagram("四条主题线与 105 个问答", "图 01", map_html, "先选主题，再按“结论 → 背景 → 实现 → 验证”展开；不要从接口名开始背。", "地图")
        + diagram("面试答题四步法", "图 02", answer, "被追问方案取舍时，先讲目标、约束和代价，再讲当前选择。", "模板")
    )


def agent_side_diagrams() -> str:
    dimensions = (
        '<div class="topic-grid four">'
        '<div class="topic-card accent-teal"><span class="topic-index">01</span><h3>项目经历</h3><p>背景、架构、个人贡献、量化证据、取舍与边界</p><span class="topic-meta">真实性</span></div>'
        '<div class="topic-card accent-amber"><span class="topic-index">02</span><h3>Agent 基础</h3><p>模型接口、Loop、工具、上下文、Harness、协议与安全</p><span class="topic-meta">机制</span></div>'
        '<div class="topic-card accent-blue"><span class="topic-index">03</span><h3>Agent 评测</h3><p>五层评测、评分器、Judge 校准、pass@k / pass^k、E2E</p><span class="topic-meta">证据</span></div>'
        '<div class="topic-card accent-rose"><span class="topic-index">04</span><h3>编程语言</h3><p>并发、事务、幂等、状态机、SQL 与手写题</p><span class="topic-meta">实现</span></div>'
        "</div>"
    )
    qna = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">评测问答</span><h3>44 题</h3><p>问题池、优化任务、评测集、报告、门禁通过率与采纳。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">E2E 问答</span><h3>61 题</h3><p>环境认证、API / UI、两段式协议、质量门禁、报告与探针。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">面试速记</span><h3>10 分钟</h3><p>四维结论、八句话和五条表述红线。</p></div>'
        "</div>"
    )
    return (
        diagram("A 面四维考察地图", "图 01", dimensions, "项目给证据，Agent 与评测给方法，编程语言给实现能力；四条线要能互相印证。", "地图")
        + diagram("问答题怎么用", "图 02", qna, "先按主题读原文，再用四维核对和面试速记收口；未闭环状态和实现边界不能省略。", "问答")
    )


def eval_optimization_diagrams() -> str:
    stages = flowchart_asset("site-eval-optimization-01", "工作流优化四阶段")
    comparable = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">前提 1</span><h3>同 Benchmark</h3><p>benchmark ID + 版本一致，case 数和 case 集合一致。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">前提 2</span><h3>报告可用</h3><p>两边都有 task / experiment / run，cases 数量正确且 item_key 唯一。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">结果</span><h3>只列 Delta</h3><p>comparison 给 baseline / candidate / delta，不替人判断好坏。</p></div>'
        "</div>"
    )
    return (
        diagram("工作流优化四阶段", "图 01", stages, "四阶段在一个工作流实例里顺序推进；源工作流只读，优化只作用于独立候选。", "阶段")
        + diagram("报告可比性校验", "图 02", comparable, "不可比就不生成 comparison，保留原始报告；未取到的值写 null，不估算。", "报告")
    )


def e2e_ui_diagrams() -> str:
    body = flowchart_asset("site-e2e-ui-01", "UI 两段式 Agent 协议")
    return diagram("UI 两段式 Agent 协议", "图 01", body, "调度器不能同步 exec 一个 Agent，所以用文件交接；runner 只调度和校验，不补写 PASS。", "协议")


def e2e_gate_diagrams() -> str:
    dag = flowchart_asset("site-e2e-03", "固定质量门禁 DAG")
    verdict = flowchart_asset("site-e2e-gate-02", "测试事实与发布判断")
    return (
        diagram("固定质量门禁 DAG", "图 01", dag, "required 节点只有 PASSED 放行；gate-aggregate 无条件执行并保留上游失败原因。", "门禁")
        + diagram("测试事实与发布判断", "图 02", verdict, "环境问题、测试问题和待核查项保留原始异常，不自动阻塞。", "双层")
    )


def arch_execution_diagrams() -> str:
    domain = flowchart_asset("site-arch-execution-01", "从业务入口到 Agent Turn")
    turn = (
        '<div class="state-flow">'
        '<span class="state-pill accent-amber">pending</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-teal">ready</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">running</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-green">succeeded</span>'
        '<div class="state-branch"><span>↳ cancel_requested → cancelled</span><span>↳ lease 过期 → ready / failed</span><span>↳ 回传失败 → failed</span></div>'
        "</div>"
    )
    return (
        diagram("从业务入口到 Agent Turn", "图 01", domain, "Workflow 保存 AgentSession / Turn 的 ID，Agent 领域不反向感知 Workflow。", "领域")
        + diagram("Agent Turn 状态与 Lease", "图 02", turn, "Claim 成功才进入 running；取消、失联、超时都通过 lease fencing 和状态机收敛。", "状态机")
    )


def arch_platform_diagrams() -> str:
    tenant = (
        '<div class="tenant-grid">'
        '<div class="tenant-box accent-rose"><span class="col-kicker">一级边界</span><h3>Account</h3><p>认证 Principal 绑定 AccountID；租户查询强制带 account_id。</p></div>'
        '<div class="tenant-box accent-amber"><span class="col-kicker">空间边界</span><h3>Product</h3><p>Product 子资源同时带 account_id + product_id。</p></div>'
        '<div class="tenant-box accent-teal"><span class="col-kicker">资源边界</span><h3>Action / Resource</h3><p>Service 授权 + Repository 作用域 + 异步上下文恢复。</p></div>'
        "</div>"
    )
    reliability = flowchart_asset("site-arch-platform-02", "可靠性的四个动作")
    return (
        diagram("多租户三层边界", "图 01", tenant, "AccountID 是一级租户，ProductID 是空间隔离，Action 和 Repository 共同守住资源边界。", "隔离")
        + diagram("可靠性的四个动作", "图 02", reliability, "外部副作用不放进数据库事务；先写意图，再异步执行、对账和补偿。", "可靠性")
    )


def cs_practice_diagrams() -> str:
    diff = (
        '<div class="compare-grid two">'
        '<div class="compare-col accent-teal"><span class="col-kicker">电商</span><h3>实物商品与标准售后</h3><p>货架 → 下单 → 发货 → 收货 → 售后；知识来自平台、商家、挖掘和 SOP。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">本地生活</span><h3>到店服务与非标履约</h3><p>买券 → 预约 → 到店 → 核销/退款；行业差异大，需要按行业和场景分机器人。</p></div>'
        "</div>"
    )
    stages = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">探索期</span><h3>安全评测</h3><p>多类别风险测试集、风控拦截与止损。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">增长期</span><h3>对话效果评测</h3><p>UserAgent 多轮预演、1:1 环境、裁判元评估。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">爆发期</span><h3>多 Agent 复用</h3><p>框架、方法论和工程链路复用。</p></div></div>'
        "</div>"
    )
    return (
        diagram("电商与本地生活的交易链路差异", "图 01", diff, "平台统一的是底座，不是一套话术；知识和流程要按行业与场景分开。", "差异")
        + diagram("客服评测三阶段", "图 02", stages, "先安全、再效果、再复用；评测框架最终服务多个场景。", "演进")
    )


def knowledge_diagrams() -> str:
    stack = (
        '<div class="stack">'
        '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>基础设施</strong><p>FaaS · 容器 · 沙箱 · 对象存储 · MySQL · Kafka · Hive</p></div></div>'
        '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>执行与编排</strong><p>Workflow · DAG · NodeExecution · AgentSession · AgentTurn · Daemon · Lease</p></div></div>'
        '<div class="stack-layer accent-amber"><span class="layer-index">03</span><div><strong>Agent 能力</strong><p>Prompt · Skill · MCP · Tool · Context · Memory · Harness · Model Gateway</p></div></div>'
        '<div class="stack-layer accent-rose"><span class="layer-index">04</span><div><strong>质量与决策</strong><p>RAG · Benchmark · Rubric · Judge · E2E · Quality Gate · Release Decision</p></div></div>'
        "</div>"
    )
    flow = flowchart_asset("site-knowledge-02", "一条请求怎么穿过系统")
    return (
        diagram("技术概念的四层结构", "图 01", stack, "从基础设施到执行、Agent 能力，再到质量与决策；先定位层次，再记名词。", "分层")
        + diagram("一条请求怎么穿过系统", "图 02", flow, "FaaS 是短函数，沙箱是隔离环境，Agent 是执行体，Turn 是一次调用。", "链路")
    )


def glossary_diagrams() -> str:
    body = (
        '<div class="topic-grid four">'
        '<a class="topic-card accent-teal" href="tech-background.html"><span class="topic-index">01</span><h3>基础设施</h3><p>FaaS、容器、沙箱、对象存储、Kafka、Hive、HTTP/RPC</p></a>'
        '<a class="topic-card accent-amber" href="architecture-execution.html"><span class="topic-index">02</span><h3>Agent 与工作流</h3><p>Workflow、DAG、Session、Turn、Daemon、Lease、Skill、MCP</p></a>'
        '<a class="topic-card accent-blue" href="evaluation.html"><span class="topic-index">03</span><h3>评测与门禁</h3><p>Benchmark、Case、Rubric、Judge、pass@k、E2E、Release Decision</p></a>'
        '<a class="topic-card accent-rose" href="customer-service.html"><span class="topic-index">04</span><h3>智能客服</h3><p>RAG、知识库、UserAgent、SOP、虚拟工具/实体工具、转人工</p></a>'
        "</div>"
    )
    return diagram("名词表的五个入口", "图 01", body, "按主题进入，不要按字母背；先理解概念在系统里的位置。", "索引")


def eval_practices_diagrams() -> str:
    objects = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">对话</span><h3>单轮 / 多轮问答</h3><p>答案正确性、引用支撑、澄清质量；规则 + Rubric + UserAgent 预演。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">执行</span><h3>工具 / 执行型 Agent</h3><p>环境最终状态、测试、工具参数与调用链；不只看最后回复。</p></div>'
        '<div class="compare-col accent-blue"><span class="col-kicker">系统</span><h3>工作流 / 线上服务</h3><p>节点证据、门禁结论、一次通过率；线上看业务指标、风险和成本。</p></div>'
        "</div>"
    )
    evolution = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">阶段 1</span><h3>人工抽检与线上问题</h3><p>从真实失败和工单里发现问题，先建立业务语言和样本池。</p></div></div>'
        '<div class="timeline-item accent-blue"><span class="timeline-dot"></span><div><span class="col-kicker">阶段 2</span><h3>固定 Case 集</h3><p>把可复现问题固化成任务、输入、成功标准和参考解。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">阶段 3</span><h3>自动评分器</h3><p>代码规则优先，模型裁判补主观，人工负责校准和争议仲裁。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">阶段 4</span><h3>版本冻结与配对比较</h3><p>固定模型、工具、环境与评测集，基线 / 候选看 delta 和翻转。</p></div></div>'
        '<div class="timeline-item accent-green"><span class="timeline-dot"></span><div><span class="col-kicker">阶段 5</span><h3>门禁与线上回读</h3><p>先 shadow 再 blocking，最后用线上指标验证真实效果。</p></div></div>'
        "</div>"
    )
    split = (
        '<div class="topic-grid four">'
        '<a class="topic-card accent-teal" href="evaluation.html"><span class="topic-index">01</span><h3>离线评测中心</h3><p>评测集、评估器、任务、报告；把批量打分做成平台能力。</p><span class="topic-meta">执行底座</span></a>'
        '<a class="topic-card accent-amber" href="evaluation-optimization.html"><span class="topic-index">02</span><h3>节点评分器池</h3><p>单节点、单 Case、计划与评分分开，评分必须引用证据。</p><span class="topic-meta">节点质量</span></a>'
        '<a class="topic-card accent-blue" href="evaluation-optimization.html"><span class="topic-index">03</span><h3>评测优化闭环</h3><p>问题池 → 基线 → 诊断 → 候选 → 复评 → 报告 → 采纳。</p><span class="topic-meta">改进闭环</span></a>'
        '<a class="topic-card accent-rose" href="e2e.html"><span class="topic-index">04</span><h3>E2E 门禁</h3><p>真实 API / UI 链路、三态结论、发布判断与证据。</p><span class="topic-meta">系统准出</span></a>'
        "</div>"
    )
    return (
        diagram("评测对象决定评分方式", "图 01", objects, "同一套评分器不能覆盖对话、工具执行和系统级验收；先分清对象，再选证据和评分方式。", "对象")
        + diagram("评测体系的共同演进路径", "图 02", evolution, "从人工抽检到固定 Case、自动评分、配对比较和门禁，最后一定要回到线上指标。", "演进")
        + diagram("内部评测体系的分工", "图 03", split, "离线评测负责批量打分，节点评分器负责单节点证据，优化闭环负责改进，E2E 负责发布准入。", "分工")
    )


def eval_public_2026_diagrams() -> str:
    edd = flowchart_asset("site-eval-public-2026-01", "评测驱动开发（EDD）闭环")
    judge = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-rose"><span class="col-kicker">偏差来源</span><h3>Judge 也会偏</h3><p>位置、长度、格式、自我偏好和评测意识都会让分数失真。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">校准手段</span><h3>把 Judge 当被测对象</h3><p>交换顺序、长度控制、多家族投票、人工对齐集和版本回归。</p></div>'
        '<div class="compare-col accent-teal"><span class="col-kicker">监控指标</span><h3>持续看稳定性</h3><p>决策翻转率、准确率 / 召回率、ECE、多 Judge 一致率和长度相关。</p></div>'
        "</div>"
    )
    evidence = (
        '<div class="stack">'
        '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>Transcript / Trajectory</strong><p>消息、工具调用、参数、中间结果与失败恢复。</p></div></div>'
        '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>服务端审计日志</strong><p>真实执行记录、权限、外部调用和异常，不依赖模型自报。</p></div></div>'
        '<div class="stack-layer accent-rose"><span class="layer-index">03</span><div><strong>环境最终快照</strong><p>测试结果、文件状态、数据库或外部系统的最终副作用。</p></div></div>'
        '</div><div class="branch-note"><span>Completion</span><span>Safety × 乘性门控</span><span>Robustness</span></div>'
    )
    routes = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">知识库路线</span><h3>检索 + 生成</h3><p>看 Context Precision / Recall、Faithfulness 和引用一致性。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">结构化 DB 路线</span><h3>查询 + 事实</h3><p>看查询准确率、结果正确性和关键字段是否对；传统上下文指标会失效。</p></div>'
        '<div class="compare-col accent-blue"><span class="col-kicker">Agent 工具路线</span><h3>路由 + 工具</h3><p>看路由选择、工具参数、执行成功和结果使用是否正确。</p></div>'
        "</div>"
    )
    return (
        diagram("评测驱动开发（EDD）闭环", "图 01", edd, "先定义好，再写 eval，再改一个行为；用隐藏集和多次运行降低背题与随机性。", "EDD")
        + diagram("Judge 偏差与校准", "图 02", judge, "Judge 不是标准答案；要像被测系统一样做对齐、偏差审计和版本回归。", "Judge")
        + diagram("轨迹、审计日志与环境快照", "图 03", evidence, "结果、轨迹和最终环境分开看；安全与鲁棒性不能藏在平均分里。", "证据")
        + diagram("RAG 与路由型 Agent 的分型评测", "图 04", routes, "知识库检索、结构化查询和 Agent 工具路线的失败模式不同，不能用一套指标量到底。", "路由")
    )


def architecture_qa_diagrams() -> str:
    decisions = flowchart_asset("site-architecture-qa-01", "架构取舍的决策链")
    risks = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-amber"><span class="col-kicker">外部依赖</span><h3>夹具与白名单</h3><p>外部系统、MCP、OAuth 和运行态节点不可用时，保留 BLOCKED，不伪造 PASS。</p></div>'
        '<div class="compare-col accent-blue"><span class="col-kicker">一致性</span><h3>Outbox 与补偿</h3><p>状态和副作用分开，未知结果先对账；幂等键、租约和 CAS 防重复。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">可验证性</span><h3>证据与样本</h3><p>固定版本、Trace、Token / 耗时和独立 E2E 样本，把“看起来跑通”变成可审计结论。</p></div>'
        "</div>"
    )
    return (
        diagram("架构取舍的决策链", "图 01", decisions, "先按请求生命周期拆控制面与执行面，再把长任务交给 Workflow，把质量判断拆成评测和 E2E。", "取舍")
        + diagram("架构风险与缓解", "图 02", risks, "最大的风险不是单个接口，而是跨系统链路的可验证性；用边界、补偿和证据分别收敛。", "风险")
    )


def architecture_project_diagrams() -> str:
    ends = (
        '<div class="compare-grid two">'
        '<div class="compare-col accent-teal"><span class="col-kicker">管理端</span><h3>企业管理员</h3><p>开通服务，配置 SSO、用户与权限、模型、沙箱模板、企业集成和全局开关。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">用户端</span><h3>空间管理员 / 成员</h3><p>创建空间，配置流程、数字助理、Skill / MCP、环境与自动化；成员处理需求和人工交互。</p></div>'
        "</div>"
    )
    modules = (
        '<div class="topic-grid four">'
        '<div class="topic-card accent-teal"><span class="topic-index">01</span><h3>需求与流程</h3><p>需求中心、流程模板、节点、自动化、人工交互和任务终态。</p></div>'
        '<div class="topic-card accent-amber"><span class="topic-index">02</span><h3>数字助理与工具</h3><p>Agent 模板、Skill、MCP、模型、沙箱模板和运行环境。</p></div>'
        '<div class="topic-card accent-blue"><span class="topic-index">03</span><h3>知识与评测</h3><p>产品知识库、产品上下文、评测中心、观测中心和报告。</p></div>'
        '<div class="topic-card accent-rose"><span class="topic-index">04</span><h3>集成与治理</h3><p>代码仓库、需求系统、办公协同、应用托管、登录与权限。</p></div>'
        "</div>"
    )
    return (
        diagram("产品两端与三类角色", "图 01", ends, "管理端负责全局配置，用户端以空间为边界；管理员、空间管理员和成员看到的是不同层的能力。", "角色")
        + diagram("产品模块地图", "图 02", modules, "需求、流程、数字助理、工具、知识、评测和集成围绕同一个空间组织，不是孤立功能清单。", "模块")
    )


def architecture_cloud_diagrams() -> str:
    cloud = flowchart_asset("site-architecture-cloud-01", "公有云总体架构")
    auth = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">AgentKit</span><h3>沙箱模板 / 实例</h3><p>平台服务 AK/SK 经 STS AssumeRole 创建；实例访问由 DeliveryAI 代理一层校验权限后转发，不暴露 AgentKit 链接。</p></div>'
        '<div class="compare-col accent-blue"><span class="col-kicker">TOS / CR</span><h3>Session 与镜像</h3><p>创建桶、构建镜像走 STS；上传和读取用短期 Token；镜像由沙箱启动时自动拉取。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">SkillHub / APMPlus</span><h3>Skill 与 Trace</h3><p>SkillHub 走 STS + API；沙箱内置 APMPlus 插件，把执行 Trace 上报到客户账号。</p></div>'
        "</div>"
    )
    evolve = (
        '<div class="timeline">'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">1.0 产品化改造</span><h3>基于 1.0 升级</h3><p>补自定义流程、Agent 注册和本地 Agent 并行开发；架构按长期方案设计，为迁移 2.0 留好分层。</p></div></div>'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">1.5 当前接入</span><h3>MA 下发整个任务</h3><p>MA 云端大脑不做过多规划拆解，把整个任务下发到队列，由 Sandbox 里的 Coding Agent 完整执行。</p></div></div>'
        '<div class="timeline-item accent-blue"><span class="timeline-dot"></span><div><span class="col-kicker">2.0 远期规划</span><h3>MA 规划与拆解</h3><p>云端大脑规划拆解，把小任务和命令下发给 Sandbox；云端负责最终结果检查和交付。</p></div></div>'
        "</div>"
    )
    return (
        diagram("公有云总体架构", "图 01", cloud, "Manager、控制面、Sandbox 和客户侧资源各管一段；客户账号下的资源通过 STS、短期 Token 和代理层访问。", "部署")
        + diagram("客户账号资源与鉴权链路", "图 02", auth, "沙箱、SkillHub、TOS、镜像和 Trace 都在客户账号下，平台只在授权链路上做代理与短期凭证。", "鉴权")
        + diagram("从 1.0 到 2.0 的演进", "图 03", evolve, "1.0 产品化改造是底座，1.5 是当前接入，2.0 是远期规划；每一步都保留可迁移的分层。", "演进")
    )


def cs_rag_diagrams() -> str:
    main = flowchart_asset("site-cs-rag-01", "RAG 对话主链路")
    indexes = (
        '<div class="stack">'
        '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>多场景召回</strong><p>DOC / WEB / VIDEO 三个索引，支持融合搜索或分别搜索；视频提权时只保留视频结果。</p></div></div>'
        '<div class="stack-layer accent-amber"><span class="layer-index">02</span><div><strong>Rerank 精排</strong><p>召回分阈值过滤后批量打分；表格加权最高 25%，再叠加专业词加权。</p></div></div>'
        '<div class="stack-layer accent-rose"><span class="layer-index">03</span><div><strong>过滤与截断</strong><p>阈值、排序、文档聚合、sentence_dedup、top_k，最后按文档内位置稳定排序。</p></div></div>'
        "</div>"
    )
    citation = flowchart_asset("site-cs-rag-03", "角标与跨 chunk 溯源")
    fallback = (
        '<div class="topic-grid four">'
        '<div class="topic-card accent-teal"><span class="topic-index">01</span><h3>Embedding 异常</h3><p>记录错误码，返回空向量，主流程继续，不把一次向量失败变成整轮崩溃。</p></div>'
        '<div class="topic-card accent-amber"><span class="topic-index">02</span><h3>Rerank 异常</h3><p>回退到召回分数继续过滤排序；精排为空时用原始查询重试。</p></div>'
        '<div class="topic-card accent-blue"><span class="topic-index">03</span><h3>复杂分析异常</h3><p>问题拆解失败时兜底回原子检索，不让增强链路阻断主链路。</p></div>'
        '<div class="topic-card accent-rose"><span class="topic-index">04</span><h3>段落或 LLM 异常</h3><p>段落缺失返回空列表；LLM 错误直接返回 error_code / error_msg。</p></div>'
        "</div>"
    )
    return (
        diagram("RAG 对话主链路", "图 01", main, "缓存先行、检索与内容处理分层、最后统一做 token 截断和角标溯源；流式与非流式共用后半段。", "主链路")
        + diagram("三索引、精排与过滤", "图 02", indexes, "召回、精排、过滤是三件事；表格和专业词加权发生在精排阶段，阈值和 top_k 在最后收敛。", "检索")
        + diagram("角标与跨 chunk 溯源", "图 03", citation, "模型编号不是最终编号；跨 chunk 合并、重排去重后再映射到文档、段落和句子。", "溯源")
        + diagram("异常与降级策略", "图 04", fallback, "增强链路失败时优先回退到可用主链路；错误保留错误码，不静默吞掉。", "降级")
    )


def cs_landscape_diagrams() -> str:
    players = (
        '<div class="topic-grid four">'
        '<div class="topic-card accent-teal"><span class="topic-index">01</span><h3>云厂商底座派</h3><p>模型、算力、云生态和行业交付一体，适合已有云与业务数据的企业。</p></div>'
        '<div class="topic-card accent-amber"><span class="topic-index">02</span><h3>专业客服平台派</h3><p>在线客服、呼叫中心、工单、质检和多渠道整合，产品成熟度高。</p></div>'
        '<div class="topic-card accent-blue"><span class="topic-index">03</span><h3>垂直行业与 AI 原生</h3><p>电商、金融、政务等场景纵深强，但通用全渠道能力要单独评估。</p></div>'
        '<div class="topic-card accent-rose"><span class="topic-index">04</span><h3>国际 CX 平台</h3><p>工单、SLA、自动化和开放 API 成熟，国内生态与本地化需评估。</p></div>'
        "</div>"
    )
    selection = (
        '<div class="topic-grid four">'
        '<div class="topic-card accent-teal"><span class="topic-index">01</span><h3>独立解决率</h3><p>会话内真正闭环、未转人工、短期内未重复咨询；不是答对率或 ASR 准确率。</p></div>'
        '<div class="topic-card accent-amber"><span class="topic-index">02</span><h3>业务动作闭环</h3><p>能否查单、查物流、改地址、建工单；写操作是否有权限、幂等和回滚。</p></div>'
        '<div class="topic-card accent-blue"><span class="topic-index">03</span><h3>证据与边界</h3><p>回答是否有原文引用和版本；知识不足时是否承认不知道并转人工。</p></div>'
        '<div class="topic-card accent-rose"><span class="topic-index">04</span><h3>迁移与资产归属</h3><p>知识、会话、Prompt、评测集和流程配置能否导出，停服后多久能搬走。</p></div>'
        "</div>"
    )
    rollout = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">第 1–2 周</span><h3>历史会话与场景优先级</h3><p>拉历史会话分类：答案是否固定、是否查系统、是否需人工判断、是否涉敏；确定首批 1–2 个场景。</p></div></div>'
        '<div class="timeline-item accent-blue"><span class="timeline-dot"></span><div><span class="col-kicker">第 3–5 周</span><h3>知识库与 RAG</h3><p>清洗、切分、版本、引用、权限；建立 100–300 条评测集。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">第 6–8 周</span><h3>只读工具与可回滚写操作</h3><p>先查单、查物流、查权益，再开放可回滚写操作；记录超时和降级。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">第 9–12 周</span><h3>灰度与周复盘</h3><p>先坐席辅助，再小流量自助；独立解决率、转人工率、投诉率和 P95 达标后放量。</p></div></div>'
        "</div>"
    )
    return (
        diagram("智能客服的四类玩家", "图 01", players, "选型先看阵营和生态，再看能力；没有一套产品同时适配所有行业和所有渠道。", "格局")
        + diagram("选型四问", "图 02", selection, "演示看对答如流，上线看能否稳定办完事；独立解决、动作闭环、证据和迁移要一起看。", "选型")
        + diagram("12 周落地节奏", "图 03", rollout, "先做高频场景和知识底座，再开放工具和灰度；评测集和验收信号从第一天就要有。", "落地")
    )


def cs_shift_diagrams() -> str:
    shift = (
        '<div class="compare-grid two">'
        '<div class="compare-col accent-amber"><span class="col-kicker">画布式平台</span><h3>人先拆流程</h3><p>业务人员拖拽节点和连线，模型填单个节点；上手快，但流程僵化、资产绑定平台。</p></div>'
        '<div class="compare-col accent-teal"><span class="col-kicker">Harness 范式</span><h3>Agent 在循环里决策</h3><p>Agent 规划、调工具、检查结果；确定性 Workflow / Skill 负责审批、权限、转人工和校验。</p></div>'
        "</div>"
    )
    timeline = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2024-02</span><h3>扣子国内版发布</h3><p>零代码 Agent 与工作流搭建平台，快速验证 Bot 和话术。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-05 / 07</span><h3>专业版下线、渠道收紧</h3><p>用户降为个人免费版，低代码智能体不再支持发布到部分渠道。</p></div></div>'
        '<div class="timeline-item accent-blue"><span class="timeline-dot"></span><div><span class="col-kicker">2026-08</span><h3>团队并入豆包体系</h3><p>AI 办公重心集中，独立平台的入口和资源被收拢。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">2026-10 / 11</span><h3>企业版分阶段下线</h3><p>停止新售新购，旧套餐继续按公告时间表收缩。</p></div></div>'
        '<div class="timeline-item accent-green"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12 / 2027</span><h3>品牌切换与最终下线</h3><p>二手信息称升级为轻量版；新版企业套餐最晚下线日期到 2027-12-31。</p></div></div>'
        "</div>"
    )
    migration = flowchart_asset("site-cs-shift-03", "选型与迁移原则")
    return (
        diagram("从画布式平台到 Harness 范式", "图 01", shift, "退潮的是独立画布生意，不是 Workflow；确定性流程会变成 Agent 的 Skill 或工具。", "范式")
        + diagram("平台收缩时间线", "图 02", timeline, "先分清企业版、个人版、渠道和品牌切换；标题里的“下线”往往省略了范围和阶段。", "时间线")
        + diagram("选型与迁移原则", "图 03", migration, "验证可以用画布，长期资产要能导出、能自托管、能评测和回滚。", "迁移")
    )


def knowledge_system_diagrams() -> str:
    groups = (
        '<div class="stack">'
        '<div class="stack-layer accent-amber"><span class="layer-index">01</span><div><strong>全书 · 9 页</strong><p>全书目录 + 七篇三十章 + 附录；按 Agent 体系学习地图重排。</p></div></div>'
        '<div class="stack-layer accent-teal"><span class="layer-index">02</span><div><strong>总览 · 6 页</strong><p>复习首页、三条复习路线、资料库与页面体系。</p></div></div>'
        '<div class="stack-layer accent-amber"><span class="layer-index">03</span><div><strong>Agent 评测 · 5 页</strong><p>全景、优化与报告、实现问答、项目经验、公开资料补编。</p></div></div>'
        '<div class="stack-layer accent-blue"><span class="layer-index">04</span><div><strong>端到端测试 · 5 页</strong><p>全景、UI 协议、门禁与报告、实现问答、项目资料。</p></div></div>'
        '<div class="stack-layer accent-rose"><span class="layer-index">05</span><div><strong>技术架构 · 6 页</strong><p>全景、执行链路、平台与数据、架构问答、项目介绍、公有云与私有化。</p></div></div>'
        '<div class="stack-layer accent-green"><span class="layer-index">06</span><div><strong>智能客服 · 5 页</strong><p>全景、业务与底座、RAG 链路、产品格局、平台退潮。</p></div></div>'
        '<div class="stack-layer accent-teal"><span class="layer-index">07</span><div><strong>知识库 · 2 页</strong><p>背景技术、技术名词表；解释概念和项目用法。</p></div></div>'
        '<div class="stack-layer accent-amber"><span class="layer-index">08</span><div><strong>面试资料 · 75 页</strong><p>Agent 面试速查、A 面四维、Java 后端讲义与 Java 面试全解析。</p></div></div>'
        "</div>"
    )
    pipeline = flowchart_asset("site-knowledge-system-02", "内容生产与发布流水线")
    paths = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">30 分钟</span><h3>面试速览</h3><p>面试速查 → 评测 / E2E 速答表；先能讲清主线和边界。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">1 小时</span><h3>项目深挖</h3><p>评测 → E2E → 架构；重点看状态机、证据和失败恢复。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">2 小时+</span><h3>架构评审</h3><p>背景技术 → 技术架构 → 评测与 E2E 接入；能画系统图、说取舍。</p></div>'
        "</div>"
    )
    legend = (
        '<div class="topic-grid four">'
        '<div class="topic-card accent-teal"><span class="topic-index">01</span><h3>流程 / 分层</h3><p>看谁先谁后、系统有哪几层；先读节点，再看箭头。</p></div>'
        '<div class="topic-card accent-amber"><span class="topic-index">02</span><h3>对比 / 矩阵</h3><p>看方案、角色或阶段的差异；横向比较同一维度。</p></div>'
        '<div class="topic-card accent-blue"><span class="topic-index">03</span><h3>状态 / DAG</h3><p>看主链路、分支、退出条件和并行汇聚。</p></div>'
        '<div class="topic-card accent-rose"><span class="topic-index">04</span><h3>时间线 / 索引</h3><p>看演进和落地节奏；时间线不是性能耗时。</p></div>'
        '</div><div class="branch-note"><span>青绿 = 主链路</span><span>琥珀 = 输入 / 风险</span><span>蓝色 = 平台 / 执行</span><span>玫红 = 决策 / 边界</span></div>'
    )
    maintain = flowchart_asset("site-knowledge-system-05", "页面维护闭环")
    return (
        diagram("页面体系：8 个导航组、113 个页面", "图 01", groups, "从首页选复习方向，需要补知识时再按主题查资料。", "地图")
        + diagram("内容生产与发布流水线", "图 02", pipeline, "Markdown 是唯一源文档，HTML 和搜索索引由脚本生成；发布前跑门禁，Pages 只托管静态产物。", "流水线")
        + diagram("三条阅读路径", "图 03", paths, "时间不同，顺序不同；面试速览先背主线，项目深挖看状态机，架构评审先补背景。", "路径")
        + diagram("图示类型与颜色约定", "图 04", legend, "颜色只做辅助，不替代文字；每张图都应有标题、编号、短标签和图注。", "图例")
        + diagram("页面维护闭环", "图 05", maintain, "改源文档、重建、检查、推送、线上回读；不要直接手改生成 HTML。", "维护")
    )


def build_home() -> tuple[str, list[tuple[int, str, str]], str]:
    body = """
<div class="home-intro">
  <div class="hero-copy">
    <span class="eyebrow">WORK CONTEXT · 2026-12-23</span>
    <h1>DeliveryAI 工作上下文与知识地图</h1>
    <p>把最近的项目内容按主题整理成可检索、可面试、可复盘的资料站：Agent 评测、端到端测试、DeliveryAI 技术架构、智能客服和面试速查。</p>
  </div>
  <div class="hero-stats">
    <div class="stat"><strong>61,000+</strong><span>中文字符</span></div>
    <div class="stat"><strong>5</strong><span>主题页面</span></div>
    <div class="stat"><strong>105</strong><span>专题问答</span></div>
    <div class="stat"><strong>20+</strong><span>图示与流程图</span></div>
  </div>
</div>

<section class="section-block">
  <div class="section-head"><div><span class="eyebrow">TOPICS</span><h2>从哪一块开始看</h2></div><span class="section-note">点击卡片进入专题页</span></div>
  <div class="topic-grid">
    <a class="topic-card accent-teal" href="evaluation.html">
      <span class="topic-index">01</span>
      <h3>Agent 评测</h3>
      <p>评测中心、工作流节点评估、评测优化闭环；问题池 → 评测集 → 基线 / 候选 → 报告 → 采纳。</p>
      <span class="topic-meta">14,000+ 字 · 44 问 · 5 张图</span>
    </a>
    <a class="topic-card accent-amber" href="e2e.html">
      <span class="topic-index">02</span>
      <h3>端到端测试</h3>
      <p>API / UI 分层、两段式 UI Agent 协议、固定质量门禁 DAG、测试事实与发布判断分离。</p>
      <span class="topic-meta">12,000+ 字 · 61 问 · 4 张图</span>
    </a>
    <a class="topic-card accent-blue" href="architecture.html">
      <span class="topic-index">03</span>
      <h3>DeliveryAI 技术架构</h3>
      <p>六仓地图、控制面 / 执行面、Workflow、AgentSession / Turn、Daemon、模型网关、多租户与产物。</p>
      <span class="topic-meta">10,000+ 字 · 4 张图 · 16 个章节</span>
    </a>
    <a class="topic-card accent-rose" href="customer-service.html">
      <span class="topic-index">04</span>
      <h3>智能客服</h3>
      <p>从规则机器人到生成式服务：RAG、Harness、工具权限、评测体系、长短期记忆与沙箱。</p>
      <span class="topic-meta">14,900+ 字 · 13 张原始图</span>
    </a>
    <a class="topic-card accent-green" href="interview.html">
      <span class="topic-index">05</span>
      <h3>面试速查</h3>
      <p>30 秒 / 2 分钟介绍、四步答题法、高频问题速答、数字与事实速查。</p>
      <span class="topic-meta">105 个问答索引</span>
    </a>
  </div>
</section>

<section class="section-block">
  <div class="section-head"><div><span class="eyebrow">READING PATHS</span><h2>按场景阅读</h2></div></div>
  <div class="path-grid">
    <div class="path-card"><span class="path-tag">30 分钟</span><h3>面试前快速过一遍</h3><p>先看面试速查的 30 秒 / 2 分钟介绍，再看评测和 E2E 的问答速答表。</p><a href="interview.html">进入面试速查 →</a></div>
    <div class="path-card"><span class="path-tag">1 小时</span><h3>准备项目深挖</h3><p>按“评测 → E2E → 技术架构”顺序读三篇全流程，重点看状态机、边界和失败恢复。</p><a href="evaluation.html">从评测开始 →</a></div>
    <div class="path-card"><span class="path-tag">2 小时+</span><h3>架构 / 方案评审</h3><p>先读技术架构，再回看评测和 E2E 如何接入；最后看智能客服的 Harness 和评测经验。</p><a href="architecture.html">进入技术架构 →</a></div>
  </div>
</section>

<section class="section-block">
  <div class="section-head"><div><span class="eyebrow">RECENT</span><h2>最近更新</h2></div><span class="section-note">截至 2026-12-23</span></div>
  <div class="timeline compact">
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>评测优化与 E2E 资料补齐</h3><p>补充评测优化全流程、44 个实现问答、其他项目评测经验、E2E 61 个问答和两段式 UI 协议。</p></div></div>
    <div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>DeliveryAI 技术架构长文</h3><p>整理六仓边界、控制面 / 执行面、Workflow / AgentSession / Turn / Daemon、模型网关、多租户和 Artifact。</p></div></div>
    <div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-21</span><h3>智能客服研究</h3><p>从规则机器人到生成式服务：RAG、生产级 Harness、工具权限、评测、记忆和沙箱。</p></div></div>
  </div>
</section>

<section class="section-block callout-section">
  <div class="callout accent-teal">
    <div><span class="eyebrow">NOTE</span><h2>关于这份站点</h2></div>
    <p>站点由 <code>work-context/scripts/build_site.py</code> 从 Markdown 文档生成，离线可打开。所有资料已脱敏；内部链接、系统 ID、工单号和人员信息不在正文中出现。具体数字和状态均带日期，动态数量以仓库最新命令或报告为准。</p>
  </div>
</section>
"""
    return body, [], "home"


def build_page(
    slug: str,
    title: str,
    eyebrow: str,
    description: str,
    sources: list[SourcePart],
    diagrams_html: str,
    stats: list[tuple[str, str]],
) -> tuple[str, list[tuple[int, str, str]], str]:
    body_parts: list[str] = []
    toc: list[tuple[int, str, str]] = []
    heading_no = 1
    for idx, source in enumerate(sources, 1):
        part_title, part_html, part_toc, heading_no = render_source(source, heading_no)
        if len(sources) > 1:
            part_id = f"part-{idx}"
            toc.append((2, part_title, part_id))
            body_parts.append(
                f'<section class="doc-part"><h2 class="part-title" id="{part_id}">{esc(part_title)}</h2>{part_html}</section>'
            )
        else:
            body_parts.append(f'<section class="doc-part">{part_html}</section>')
        toc.extend(part_toc)

    stats_html = "".join(
        f'<div class="stat"><strong>{esc(value)}</strong><span>{esc(label)}</span></div>'
        for value, label in stats
    )
    header = (
        '<header class="page-header">'
        f'<span class="eyebrow">{esc(eyebrow)}</span>'
        f"<h1>{esc(title)}</h1>"
        f'<p class="page-lead">{esc(description)}</p>'
        f'<div class="hero-stats compact">{stats_html}</div>'
        "</header>"
    )
    body = header + diagrams_html + "\n".join(body_parts)
    return body, toc, slug


def toc_html(toc: Iterable[tuple[int, str, str]]) -> str:
    items = list(toc)
    if not items:
        return ""
    out = ['<nav class="toc" aria-label="本页目录"><div class="toc-title">本页目录</div><ul>']
    for level, title, hid in items:
        if level > 3:
            continue
        clean_title = title.replace("`", "").replace("**", "")
        if level == 3 and re.match(r"^Q\d+[.、]", clean_title):
            continue
        out.append(f'<li class="toc-l{level}"><a href="#{hid}">{esc(clean_title)}</a></li>')
    out.append("</ul></nav>")
    return "".join(out)


NAV = [
    ("index.html", "总览", "home"),
    ("evaluation.html", "Agent 评测", "evaluation"),
    ("e2e.html", "端到端测试", "e2e"),
    ("architecture.html", "技术架构", "architecture"),
    ("customer-service.html", "智能客服", "customer-service"),
    ("interview.html", "面试速查", "interview"),
]


def page_shell(slug: str, body: str, toc: str, page_title: str, page_desc: str) -> str:
    nav = "".join(
        f'<a class="nav-link{" active" if key == slug else ""}" href="{href}">{label}</a>'
        for href, label, key in NAV
    )
    toc_block = f'<aside class="sidebar" id="sidebar"><div class="sidebar-inner">{toc}</div></aside>' if toc.strip() else ""
    shell_class = "page-shell no-sidebar" if not toc.strip() else "page-shell"
    full_title = page_title if slug == "index" else f"{page_title} · DeliveryAI 工作上下文"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(page_desc, quote=True)}">
  <title>{html.escape(full_title)}</title>
  <link rel="stylesheet" href="assets/style.css">
</head>
<body data-page="{slug}">
  <div class="reading-progress" id="readingProgress"></div>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="index.html" aria-label="回到总览">
        <span class="brand-mark" aria-hidden="true">D</span>
        <span class="brand-text"><strong>DeliveryAI</strong><span>工作上下文</span></span>
      </a>
      <button class="icon-button menu-button" id="menuButton" type="button" aria-label="打开目录">☰</button>
      <nav class="nav-links" aria-label="主导航">{nav}</nav>
      <div class="search-wrap">
        <input id="searchInput" type="search" placeholder="搜索页面、章节、关键词…" autocomplete="off" aria-label="搜索资料">
        <div id="searchResults" class="search-results" hidden></div>
      </div>
      <div class="topbar-actions">
        <button class="icon-button" id="themeButton" type="button" aria-label="切换主题">◐</button>
        <button class="icon-button" id="printButton" type="button" aria-label="打印本页">⎙</button>
      </div>
    </div>
  </header>
  <div class="{shell_class}">
    {toc_block}
    <main class="content" id="mainContent">
      {body}
      <footer class="page-footer">
        <span>DeliveryAI 工作上下文 · 资料已脱敏 · 更新于 2026-12-23</span>
        <a href="index.html">回到总览</a>
      </footer>
    </main>
  </div>
  <button class="back-to-top" id="backToTop" type="button" aria-label="回到顶部">↑</button>
  <script src="assets/search-index.js"></script>
  <script src="assets/app.js"></script>
</body>
</html>
"""


def build_search_index(pages: list[tuple[str, str, list[tuple[int, str, str]]]]) -> str:
    entries: list[dict[str, str]] = []
    for slug, title, toc in pages:
        entries.append({"page": slug, "title": title, "heading": title, "href": slug + ".html", "level": "0"})
        for level, heading, hid in toc:
            if level > 3:
                continue
            entries.append(
                {
                    "page": slug,
                    "title": title,
                    "heading": heading,
                    "href": f"{slug}.html#{hid}",
                    "level": str(level),
                }
            )
    return "window.SEARCH_INDEX = " + json.dumps(entries, ensure_ascii=False, indent=2) + ";\n"


def main() -> None:
    SITE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    pages: list[tuple[str, str, str, str, str]] = []

    home_body, home_toc, _ = build_home()
    pages.append(("index", "DeliveryAI 工作上下文", home_body, "", "DeliveryAI 工作上下文、Agent 评测、端到端测试、技术架构、智能客服与面试速查。"))

    eval_body, eval_toc, _ = build_page(
        "evaluation",
        "Agent 评测：从评测中心到评测优化闭环",
        "EVALUATION · AGENT EVALS",
        "三套评测系统的边界、评测优化全流程、报告与可比性、评分器组合，以及 44 个实现问答和其他项目经验对照。",
        [
            SourcePart(DOCS / "interview/evaluation-flow.md"),
            SourcePart(DOCS / "interview/evaluation-qa.md"),
            SourcePart(DOCS / "interview/agent-evaluation-practices.md"),
        ],
        eval_diagrams(),
        [("3", "套评测系统"), ("44", "个实现问答"), ("4", "个优化阶段"), ("5", "张图示")],
    )
    pages.append(("evaluation", "Agent 评测", eval_body, toc_html(eval_toc), "评测优化系统、离线评测中心、节点评估、评分器和项目实践对照。"))

    e2e_body, e2e_toc, _ = build_page(
        "e2e",
        "端到端测试：真实链路、质量门禁与发布判断",
        "E2E · QUALITY GATE",
        "API / UI 分层、两段式 UI Agent 协议、固定质量门禁 DAG、固定报告、探针与 SLO，以及 61 个实现问答和项目资料。",
        [
            SourcePart(DOCS / "interview/e2e-flow.md"),
            SourcePart(DOCS / "interview/e2e-qa.md"),
            SourcePart(DOCS / "projects/e2e.md"),
        ],
        e2e_diagrams(),
        [("4", "层结构"), ("61", "个实现问答"), ("4", "节点 DAG"), ("6", "个探针退出码")],
    )
    pages.append(("e2e", "端到端测试", e2e_body, toc_html(e2e_toc), "DeliveryAI E2E 的架构、执行、证据、质量门禁、报告与发布判断。"))

    arch_body, arch_toc, _ = build_page(
        "architecture",
        "DeliveryAI 技术架构与实现细节",
        "ARCHITECTURE · PLATFORM",
        "从六仓地图、控制面 / 执行面到 Workflow、AgentSession / Turn、Daemon、模型网关、多租户、Artifact 和评测 / E2E 接入。",
        [
            SourcePart(DOCS / "architecture/deliveryai-architecture.md"),
            SourcePart(DOCS / "projects/deliveryai.md"),
        ],
        arch_diagrams(),
        [("6", "个核心仓库"), ("4", "层执行对象"), ("3", "层租户边界"), ("16", "个章节")],
    )
    pages.append(("architecture", "技术架构", arch_body, toc_html(arch_toc), "DeliveryAI 技术架构、领域模型、工作流、Agent 执行、模型网关和多租户实现。"))

    cs_body, cs_toc, _ = build_page(
        "customer-service",
        "智能客服：从 RAG 到生产级 Harness",
        "RESEARCH · CUSTOMER SERVICE",
        "智能客服四阶段演进、多源知识与 RAG、生产级 Harness、工具权限、评测体系、长短期记忆和沙箱。",
        [SourcePart(DOCS / "research/ai-customer-service-practice.md")],
        cs_diagrams(),
        [("4", "个演进阶段"), ("3", "个评测阶段"), ("13", "张原始图"), ("14,900+", "中文字符")],
    )
    pages.append(("customer-service", "智能客服", cs_body, toc_html(cs_toc), "智能客服的演进、RAG、Harness、工具、评测、记忆和沙箱实践。"))

    interview_body, interview_toc, _ = build_page(
        "interview",
        "面试速查与答题地图",
        "INTERVIEW · CHEATSHEET",
        "把评测、E2E、技术架构和智能客服四条线串成一套可讲叙事：30 秒 / 2 分钟介绍、高频问答、答题模板和数字速查。",
        [
            SourcePart(DOCS / "interview/interview-cheatsheet.md"),
            SourcePart(DOCS / "glossary.md"),
        ],
        interview_diagrams(),
        [("105", "个专题问答"), ("4", "条主题线"), ("4", "步答题法"), ("30s", "快速介绍")],
    )
    pages.append(("interview", "面试速查", interview_body, toc_html(interview_toc), "DeliveryAI 面试速查、答题模板、高频问题和术语表。"))

    search_pages: list[tuple[str, str, list[tuple[int, str, str]]]] = []
    for slug, title, body, toc, desc in pages:
        if slug == "index":
            html_doc = page_shell(slug, body, "", title, desc)
            search_pages.append((slug, title, home_toc))
        elif slug == "evaluation":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, eval_toc))
        elif slug == "e2e":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, e2e_toc))
        elif slug == "architecture":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, arch_toc))
        elif slug == "customer-service":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, cs_toc))
        else:
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, interview_toc))
        html_doc = "\n".join(line.rstrip() for line in html_doc.splitlines()) + "\n"
        (SITE / f"{slug}.html").write_text(html_doc, encoding="utf-8")

    (ASSETS / "search-index.js").write_text(build_search_index(search_pages), encoding="utf-8")

    total_cjk = sum(cjk_count(p.read_text(encoding="utf-8")) for p in DOCS.rglob("*.md"))
    print(f"Built {len(pages)} pages into {SITE}")
    print(f"Docs CJK characters: {total_cjk}")


def build_home_v2() -> tuple[str, list[tuple[int, str, str]]]:
    entries = "".join(
        f'<li><a class="review-entry" href="{slug}.html">'
        f'<strong>{esc(title)}</strong><span>{esc(description)}</span></a></li>'
        for slug, title, description in REVIEW_ROUTES
    )
    return f"""
<section class="review-intro">
  <h1>面试复习工作台</h1>
  <p>先不看答案，试着把这题讲清楚。对照要点补漏，再把考点带回简历里的真实项目。</p>
  <a class="cta-gold" data-review-resume hidden>继续复习</a>
</section>
<section aria-labelledby="review-routes">
  <h2 id="review-routes">选择复习方向</h2>
  <ul class="review-entries">{entries}</ul>
</section>
<section class="review-library-link" aria-labelledby="review-library">
  <h2 id="review-library">需要补课时再查资料</h2>
  <p>全书、Java 讲义和专栏、Agent 评测、E2E、架构、客服专题与术语都在这里。</p>
  <a class="text-link" href="review-library.html">打开资料库</a>
</section>
""", []


def build_review_page(slug: str, title: str) -> tuple[str, list[tuple[int, str, str]]]:
    path = DOCS / "interview/review" / f"{slug}.md"
    intro, *sections = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)
    intro_html, _, _ = render_markdown(intro, path)
    toc = []
    cards = []
    seen = set()
    for section in sections:
        header, _, answer = section.partition("\n")
        item_id, _, question = header.partition(" | ")
        # 复习记录和跨页链接绑定固定 ID，改题面不会清空进度。
        if not re.fullmatch(r"[a-z][a-z0-9-]*", item_id) or item_id in seen or not question.strip() or not answer.strip():
            raise ValueError(f"{path.name}: invalid or duplicate review item {header!r}")
        seen.add(item_id)
        toc.append((2, question.strip(), item_id))
        answer_html, _, _ = render_markdown(answer, path)
        buttons = "".join(
            f'<button type="button" data-review-rate="{rating}" aria-pressed="false">{label}</button>'
            for rating, label in (("again", "不会"), ("hard", "模糊"), ("known", "熟练"))
        )
        cards.append(
            f'<article class="review-item" id="{item_id}" data-review-item>'
            f'<h2>{esc(question.strip())}</h2>'
            '<details><summary>查看答题要点</summary>'
            f'<div class="review-answer">{answer_html}</div></details>'
            f'<div class="review-ratings" role="group" aria-label="掌握程度" hidden>{buttons}</div>'
            '</article>'
        )
    return (
        f'<section class="review-intro"><h1>{esc(title)}</h1>{intro_html}'
        '<div class="review-toolbar" hidden>'
        '<button type="button" data-review-filter aria-pressed="false">只看不会和模糊</button>'
        '<p data-review-count role="status"></p></div></section>'
        f'<p data-review-empty hidden>还没有标记为「不会」或「模糊」的题。</p>{"".join(cards)}',
        toc,
    )


def build_library() -> tuple[str, list[tuple[int, str, str]]]:
    body = """
<section class="hero-grid">
  <div class="hero-copy">
    <span class="eyebrow">WORK CONTEXT / 2026-12-25</span>
    <h1>面试复习资料库</h1>
    <p>按 Agent 体系学习地图重排的全书，加上可检索、可面试、可复盘的功能页面：Agent 评测、端到端测试、DeliveryAI 技术架构、智能客服、背景技术和名词表。</p>
    <div class="hero-actions">
      <a class="cta-gold" href="book.html">从全书开始读 →</a>
      <a class="text-link" href="evaluation.html">从评测开始</a>
      <a class="text-link" href="tech-background.html">先补背景技术</a>
      <a class="text-link" href="knowledge-map.html">查看页面体系</a>
    </div>
  </div>
  <aside class="quick-panel">
    <span class="mono-label">KNOWLEDGE SYSTEM</span>
    <div class="quick-stats">
      <div><strong>113</strong><span>功能页面</span></div>
      <div><strong>370,000+</strong><span>中文字符</span></div>
      <div><strong>105</strong><span>专题问答</span></div>
      <div><strong>81</strong><span>可编辑流程图与图解</span></div>
    </div>
  </aside>
</section>

<section class="section-band">
  <div class="band-intro">
    <span class="band-index">01</span>
    <h2>按功能进入</h2>
    <p>每个功能点单独成页，先看全景，再按问题深入。</p>
    <span class="mono-note">Start with /evaluation</span>
  </div>
  <div class="index-list">
    <a class="index-row" href="book.html"><span class="row-num">01</span><span class="row-main"><strong>Agent 工程体系（全书）</strong><span>六阶段主线 · 七篇三十章 · 封面与篇首漫画 · 学习地图</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="evaluation.html"><span class="row-num">02</span><span class="row-main"><strong>Agent 评测</strong><span>评测全景 · 优化与报告 · 44 个问答 · 项目经验 · 公开资料补编</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="e2e.html"><span class="row-num">03</span><span class="row-main"><strong>端到端测试</strong><span>E2E 全景 · UI 两段式协议 · 门禁与报告 · 61 个问答 · 项目资料</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="architecture.html"><span class="row-num">04</span><span class="row-main"><strong>DeliveryAI 技术架构</strong><span>架构全景 · 执行链路 · 平台与数据 · 架构问答 · 项目介绍</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="customer-service.html"><span class="row-num">05</span><span class="row-main"><strong>智能客服</strong><span>演进 · RAG 链路 · 产品格局 · 平台退潮 · 业务与底座</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="tech-background.html"><span class="row-num">06</span><span class="row-main"><strong>知识库</strong><span>背景技术：FaaS、沙箱、Turn、Lease、Outbox、RAG 等</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="glossary.html"><span class="row-num">07</span><span class="row-main"><strong>技术名词表</strong><span>按平台、Agent、评测、可靠性、智能客服分类的 50+ 名词</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="agent-dev-evaluation-a-side.html"><span class="row-num">08</span><span class="row-main"><strong>面试与 A 面四维</strong><span>30 秒 / 2 分钟介绍、四步答题法、A 面四维与 105 个问答索引</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="java-backend-interview.html"><span class="row-num">09</span><span class="row-main"><strong>Java 后端开发面试讲义</strong><span>34 章 · LeetCode Hot 100、牛客字节面经与 Java 后端实战</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="java-interview-column.html"><span class="row-num">10</span><span class="row-main"><strong>Java 面试全解析</strong><span>37 篇 · 基础、集合、并发、框架、数据库与 JVM · 19 张漫画 + 9 组讲解图</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="knowledge-map.html"><span class="row-num">11</span><span class="row-main"><strong>页面体系</strong><span>页面分组、图示读法、阅读路径和维护闭环</span></span><span class="row-arrow">→</span></a>
  </div>
</section>

<section class="section-band">
  <div class="band-intro">
    <span class="band-index">02</span>
    <h2>按场景阅读</h2>
    <p>时间不同，阅读顺序不同。</p>
  </div>
  <div class="path-grid">
    <div class="path-card"><span class="path-tag">30 MIN</span><h3>面试前快速过一遍</h3><p>先看面试速查的 30 秒 / 2 分钟介绍，再看评测和 E2E 的速答表。</p><a href="interview.html">进入面试速查 →</a></div>
    <div class="path-card"><span class="path-tag">1 HOUR</span><h3>准备项目深挖</h3><p>按“评测 → E2E → 技术架构”顺序读三篇全景，重点看状态机、边界和失败恢复。</p><a href="evaluation.html">从评测开始 →</a></div>
    <div class="path-card"><span class="path-tag">2 HOURS+</span><h3>架构 / 方案评审</h3><p>先补背景技术和名词，再读技术架构；最后看评测与 E2E 如何接入。</p><a href="tech-background.html">先补背景 →</a></div>
  </div>
</section>

<section class="section-band">
  <div class="band-intro">
    <span class="band-index">03</span>
    <h2>最近更新</h2>
    <p>截至 2026-12-27。</p>
  </div>
  <div class="timeline compact">
    <div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-27</span><h3>《Java 面试全解析》37 篇技术版上线</h3><p>收敛为 37 篇 Java 技术面试内容，删除开篇推销、鸡汤结语与求职软技能章节并重新编号；补齐 19 张原创四格漫画和 9 组讲解图，原缺图章节全部有图解。</p></div></div>
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-25</span><h3>A 面四维与问答题上线</h3><p>新增 Agent 开发 / 评测岗 A 面页面，补齐四维能力拆解、项目事实核对、面试速记，并直接并入 44 道评测问答和 61 道 E2E 问答原文。</p></div></div>
    <div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-24</span><h3>《Agent 工程体系》全书上线</h3><p>按 Agent 体系学习地图重排七篇三十章：新增全书目录、七个篇章页和附录；封面与第 1、5 篇用哆啦A梦漫画，技术图用 HTML / CSS 流程图，新增 17 张图示。</p></div></div>
    <div class="timeline-item accent-blue"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-24</span><h3>页面体系与图示补充</h3><p>新增页面体系与知识地图，补齐评测实践、架构问答、RAG、客服格局和平台退潮等页面的图示与图注。</p></div></div>
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-24</span><h3>评测与智能客服补编</h3><p>补充 RAG 检索链路、2026 智能客服产品格局、AI 工作流平台退潮和评测公开资料补编，新增 4 个功能页。</p></div></div>
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>评测与 E2E 分功能拆分</h3><p>把评测、E2E 和架构拆成独立功能页，补充背景技术和 50+ 名词解释。</p></div></div>
    <div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>AI Hero 主题站点</h3><p>改用墨色 + 琥珀金主题，增加 62px 顶栏、264px 侧栏、搜索、目录和深色模式。</p></div></div>
    <div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-21</span><h3>智能客服研究</h3><p>RAG、生产级 Harness、工具权限、评测、记忆和沙箱。</p></div></div>
  </div>
</section>

<section class="section-band">
  <div class="callout accent-teal">
    <div><span class="eyebrow">NOTE</span><h2>内容管理约定</h2></div>
    <p>站点由 <code>work-context/scripts/build_site.py</code> 从 Markdown 生成，离线可打开。页面按功能拆分，源文档保持单一事实源；所有资料已脱敏，数字和状态带日期。</p>
  </div>
</section>
"""
    return body, []


def build_page_v2(
    slug: str,
    title: str,
    eyebrow: str,
    description: str,
    sources: list[SourcePart],
    diagrams_html: str,
    stats: list[tuple[str, str]],
) -> tuple[str, list[tuple[int, str, str]]]:
    body_parts: list[str] = []
    toc: list[tuple[int, str, str]] = []
    heading_no = 1
    for idx, source in enumerate(sources, 1):
        part_title, part_html, part_toc, heading_no = render_source(source, heading_no)
        if len(sources) > 1:
            part_id = f"part-{idx}"
            toc.append((2, part_title, part_id))
            body_parts.append(
                f'<section class="doc-part"><h2 class="part-title" id="{part_id}">{esc(part_title)}</h2>{part_html}</section>'
            )
        else:
            body_parts.append(f'<section class="doc-part">{part_html}</section>')
        toc.extend(part_toc)

    quick_stats = "".join(
        f'<div><strong>{esc(value)}</strong><span>{esc(label)}</span></div>'
        for value, label in stats
    )
    header = (
        '<header class="page-header hero-grid compact">'
        '<div class="hero-copy">'
        f'<span class="eyebrow">{esc(eyebrow)}</span>'
        f"<h1>{esc(title)}</h1>"
        f'<p class="page-lead">{esc(description)}</p>'
        "</div>"
        '<aside class="quick-panel">'
        '<span class="mono-label">AT A GLANCE</span>'
        f'<div class="quick-stats">{quick_stats}</div>'
        "</aside>"
        "</header>"
    )
    return header + diagrams_html + "\n".join(body_parts), toc


def toc_html_v2(toc: Iterable[tuple[int, str, str]]) -> str:
    items = list(toc)
    if not items:
        return ""
    out = ['<nav class="toc" aria-label="本页目录"><div class="toc-title">本页目录</div><ul>']
    for level, title, hid in items:
        if level > 3:
            continue
        clean_title = title.replace("`", "").replace("**", "")
        if level == 3 and re.match(r"^Q\d+[.、]", clean_title):
            continue
        out.append(f'<li class="toc-l{level}"><a href="#{hid}">{esc(clean_title)}</a></li>')
    out.append("</ul></nav>")
    return "".join(out)


NAV_GROUPS = [
    {
        "key": "book",
        "label": "全书",
        "pages": [
            ("book.html", "全书目录"),
            ("book-01-foundations.html", "01 基础"),
            ("book-02-context.html", "02 上下文"),
            ("book-03-runtime.html", "03 运行时"),
            ("book-04-orchestration.html", "04 编排"),
            ("book-05-quality.html", "05 评测与 E2E"),
            ("book-06-deliveryai.html", "06 项目实战"),
            ("book-07-interview.html", "07 面试与复盘"),
            ("book-appendix.html", "附录"),
        ],
    },
    {
        "key": "home",
        "label": "总览",
        "pages": [
            ("index.html", "复习首页"),
            *((f"{slug}.html", title) for slug, title, _ in REVIEW_ROUTES),
            ("review-library.html", "资料库"),
            ("knowledge-map.html", "页面体系"),
        ],
    },
    {
        "key": "evaluation",
        "label": "Agent 评测",
        "pages": [
            ("evaluation.html", "评测全景"),
            ("evaluation-optimization.html", "优化与报告"),
            ("evaluation-qa.html", "44 个问答"),
            ("evaluation-practices.html", "项目经验"),
            ("evaluation-practices-2026.html", "评测资料补编"),
        ],
    },
    {
        "key": "e2e",
        "label": "端到端测试",
        "pages": [
            ("e2e.html", "E2E 全景"),
            ("e2e-ui.html", "UI 两段式协议"),
            ("e2e-gate.html", "门禁与报告"),
            ("e2e-qa.html", "61 个问答"),
            ("e2e-project.html", "项目资料"),
        ],
    },
    {
        "key": "architecture",
        "label": "技术架构",
        "pages": [
            ("architecture.html", "架构全景"),
            ("architecture-execution.html", "执行链路"),
            ("architecture-platform.html", "平台与数据"),
            ("architecture-qa.html", "架构问答"),
            ("architecture-project.html", "项目介绍"),
            ("architecture-cloud.html", "公有云与私有化"),
        ],
    },
    {
        "key": "customer-service",
        "label": "智能客服",
        "pages": [
            ("customer-service.html", "客服全景"),
            ("customer-service-practice.html", "业务与底座"),
            ("customer-service-rag.html", "RAG 链路"),
            ("customer-service-landscape.html", "产品格局"),
            ("customer-service-platform-shift.html", "平台退潮"),
        ],
    },
    {
        "key": "knowledge",
        "label": "知识库",
        "pages": [
            ("tech-background.html", "背景技术"),
            ("glossary.html", "名词表"),
        ],
    },
    {
        "key": "interview",
        "label": "面试",
        "pages": [
            ("interview.html", "面试速查"),
            ("agent-dev-evaluation-a-side.html", "A 面四维"),
            (f"{JAVA_INTERVIEW}.html", "Java 后端面试讲义"),
            (f"{JAVA_COLUMN}.html", "Java 面试全解析"),
        ],
    },
]


def side_nav_html(active_slug: str, show_library: bool) -> str:
    out = ['<nav class="side-nav" aria-label="知识体系导航">']
    for group in sorted(NAV_GROUPS, key=lambda group: group["key"] != "home"):
        if group["key"] != "home" and not show_library:
            continue
        out.append('<div class="side-group">')
        out.append(f'<div class="side-group-title">{esc(group["label"])}</div>')
        for href, label in group["pages"]:
            is_active = href == f"{active_slug}.html"
            active_attr = ' class="side-link active" aria-current="page"' if is_active else ' class="side-link"'
            out.append(f'<a{active_attr} href="{href}">{esc(label)}</a>')
        out.append("</div>")
    out.append("</nav>")
    return "".join(out)


def top_nav_html(active_slug: str) -> str:
    entries = [(slug, title) for slug, title, _ in REVIEW_ROUTES] + [("review-library", "资料库")]
    return "".join(
        f'<a class="nav-link{" active" if slug == active_slug else ""}"'
        f'{" aria-current=page" if slug == active_slug else ""} href="{slug}.html">{esc(title)}</a>'
        for slug, title in entries
    )


def page_shell_v2(
    slug: str,
    nav_key: str,
    body: str,
    toc: str,
    page_title: str,
    page_desc: str,
) -> str:
    nav = top_nav_html(slug)
    side = side_nav_html(slug, nav_key != "home" or slug in ("review-library", "knowledge-map"))
    toc_block = f'<div class="toc-block">{toc}</div>' if toc.strip() else ""
    full_title = page_title if slug == "index" else f"{page_title} · DeliveryAI 知识体系"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(page_desc, quote=True)}">
  <title>{html.escape(full_title)}</title>
  <link rel="stylesheet" href="assets/style.css">
  <link rel="stylesheet" href="assets/aihero-theme.css">
</head>
<body data-page="{slug}">
  <div class="reading-progress" id="readingProgress"></div>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="index.html" aria-label="回到面试复习首页">
        <span class="brand-mark" aria-hidden="true">D</span>
        <span class="brand-text"><strong>面试复习</strong></span>
      </a>
      <button class="icon-button menu-button" id="menuButton" type="button" aria-label="打开导航">☰</button>
      <nav class="nav-links" aria-label="主导航">{nav}</nav>
      <div class="search-wrap">
        <input id="searchInput" type="search" placeholder="搜索页面、章节、关键词…" autocomplete="off" aria-label="搜索资料">
        <div id="searchResults" class="search-results" hidden></div>
      </div>
      <div class="topbar-actions">
        <button class="icon-button" id="themeButton" type="button" aria-label="切换主题">◐</button>
        <button class="icon-button" id="printButton" type="button" aria-label="打印本页">⎙</button>
      </div>
    </div>
  </header>
  <div class="page-shell">
    <aside class="sidebar" id="sidebar">
      <div class="sidebar-inner">
        {side}
        {toc_block}
      </div>
    </aside>
    <main class="content" id="mainContent">
      {body}
      <footer class="page-footer">
        <span>DeliveryAI 知识体系 · 资料已脱敏 · 更新于 2026-12-27</span>
        <a href="index.html">回到复习首页</a>
      </footer>
    </main>
  </div>
  <button class="back-to-top" id="backToTop" type="button" aria-label="回到顶部">↑</button>
  <script src="assets/search-index.js"></script>
  <script src="assets/app.js"></script>
</body>
</html>
"""


def book_diagrams() -> str:
    cover = (
        '<figure class="book-figure">'
        '<a href="assets/book/cover.webp">'
        '<img src="assets/book/cover.webp" alt="封面：Agent 工程体系 · 六阶段学习地图" loading="eager">'
        '</a>'
        '<figcaption>封面：Agent 工程体系 · 六阶段学习地图</figcaption>'
        '</figure>'
    )
    roadmap = flowchart_asset("site-book-01", "学习地图：六阶段主线")
    structure = (
        '<div class="stack">'
        + '<div class="stack-layer accent-amber"><span class="layer-index">01</span><div><strong>第一篇 基础：模型接口与单 Agent</strong><p>L0–L1 · 第 1–4 章 · 边界、模型接口、ReAct 循环、工具设计</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">02</span><div><strong>第二篇 上下文、记忆与检索</strong><p>L2 · 第 5–8 章 · 工作集、压缩、长期记忆、RAG、成本与 Prompt Cache</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">03</span><div><strong>第三篇 运行时与 Harness</strong><p>L3 · 第 9–12 章 · Runtime、Workspace、沙箱、长任务、模型网关</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">04</span><div><strong>第四篇 编排与多 Agent</strong><p>L4 · 第 13–16 章 · Workflow 五模式、多 Agent、协议、研发工作流</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">05</span><div><strong>第五篇 评测与端到端测试</strong><p>L5 · 第 17–22 章 · 评测体系、评分器、EDD、E2E、归因、Trace</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">06</span><div><strong>第六篇 项目实战：DeliveryAI</strong><p>第 23–27 章 · 架构、评测优化、E2E、智能客服、数据看板</p></div></div>'
        + '<div class="stack-layer accent-amber"><span class="layer-index">07</span><div><strong>第七篇 面试与复盘 + 附录</strong><p>第 28–30 章 · 答题框架、面试题库、STAR+E；名词、背景、学习地图、研究索引</p></div></div>'
        + "</div>"
    )
    return (
        cover
        + diagram("学习地图：六阶段主线", "图 01", roadmap, "按能力依赖排序；每一层都对应书里的章节和可以动手的练习。前沿专题是方向，不是必修。", "路线")
        + diagram("全书结构：七篇加附录", "图 02", structure, "先读第一篇到第五篇建立体系，再用第六篇回到项目，最后用第七篇准备面试。", "目录")
    )


def book_foundations_diagrams() -> str:
    comic = (
        '<figure class="book-figure">'
        '<a href="assets/book/part-01-comic.webp">'
        '<img src="assets/book/part-01-comic.webp" alt="第 1 篇开篇漫画：Agent 到底特别在哪？" loading="lazy">'
        '</a>'
        '<figcaption>第 1 篇开篇漫画：Agent 到底特别在哪？</figcaption>'
        '</figure>'
    )
    patterns = (
        '<div class="stack">'
        + '<div class="stack-layer accent-amber"><span class="layer-index">01</span><div><strong>Prompt Engineering</strong><p>一切交给模型，一次性输出；简单场景够用，长任务容易超上下文、效果不稳。</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">02</span><div><strong>Workflow</strong><p>代码决定路径，模型只在节点里干活；边界清晰，能覆盖八到九成固定场景。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">03</span><div><strong>Single Agent</strong><p>模型决定下一步，有记忆、工具和目标；核心是 ReAct 循环，要管上下文和预算。</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">04</span><div><strong>Multi-Agent</strong><p>用分工给模型减负，上下文隔离、工具各管一摊；协调成本和评测组合上升。</p></div></div>'
        + '<div class="stack-layer accent-green"><span class="layer-index">+</span><div><strong>Harness（更高一层）</strong><p>决定用哪种模式、怎么管上下文和状态、怎么接工具和权限；换框架不清零。</p></div></div>'
        + "</div>"
    )
    loop = flowchart_asset("site-book-foundations-02", "最小 Agent Loop")
    return (
        comic
        + diagram("四种设计模式与 Harness", "图 01", patterns, "自主性和复杂度从低到高；Harness 不是第五种模式，而是决定用哪种模式的运行时。", "分层")
        + diagram("最小 Agent Loop", "图 02", loop, "循环很短，难的是控制项：步数、Token、耗时、超时、重复检测、取消、失败分类、最终校验。", "循环")
    )


def book_context_diagrams() -> str:
    window = (
        '<div class="stack">'
        + '<div class="stack-layer accent-amber"><span class="layer-index">01</span><div><strong>系统指令</strong><p>角色、规则、禁止边界；稳定、简洁、可缓存。</p></div></div>'
        + '<div class="stack-layer accent-amber"><span class="layer-index">02</span><div><strong>工具定义</strong><p>工具名、描述、Schema；顺序稳定，别中途改。</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">03</span><div><strong>当前任务</strong><p>目标、验收标准、输入；写清楚，别只给一句愿望。</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">04</span><div><strong>检索与记忆</strong><p>相关文档、历史结论；只放相关片段，带来源。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">05</span><div><strong>最近对话</strong><p>最近几轮消息与工具结果；过长要裁剪或压缩。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">06</span><div><strong>摘要与草稿</strong><p>压缩后的结论、中间产出；带版本和可回查引用。</p></div></div>'
        + "</div>"
    )
    compress = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-teal"><span class="col-kicker">窗口内</span><h3>工作集</h3><p>目标、验收标准、关键事实、当前结论、可回查引用。下一步判断要用的，留在这里。</p></div>'
        + '<div class="compare-col accent-blue"><span class="col-kicker">窗口外</span><h3>快照与明细</h3><p>完整日志、源码、文件、中间产物；放文件、对象存储或快照，只给模型一个指针。</p></div>'
        + '<div class="compare-col accent-amber"><span class="col-kicker">跨会话</span><h3>长期记忆</h3><p>偏好、经验、知识；写入前判断价值、置信度、隐私和过期时间，允许用户更正与删除。</p></div>'
        + "</div>"
    )
    return (
        diagram("上下文窗口的组成", "图 01", window, "顺序尽量稳定，方便 Prompt Cache 命中；外部内容当作数据，不当指令。", "工作集")
        + diagram("压缩：窗口内与窗口外", "图 02", compress, "压缩是状态重建：保留事实、摘要过程、外置知识给指针；摘要要带来源和版本。", "压缩")
    )


def book_runtime_diagrams() -> str:
    harness = (
        '<div class="stack">'
        + '<div class="stack-layer accent-amber"><span class="layer-index">01</span><div><strong>Loop 控制器</strong><p>驱动思考、行动、观察；显式状态机、预算、取消、失败分类。</p></div></div>'
        + '<div class="stack-layer accent-amber"><span class="layer-index">02</span><div><strong>上下文管理</strong><p>工作集、压缩、检索、缓存；每步决定给模型看什么。</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">03</span><div><strong>工具注册与执行</strong><p>Schema 校验、权限、超时、幂等、审计；把提议变成动作。</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">04</span><div><strong>状态存储</strong><p>数据库、版本化、checkpoint；让长任务可恢复。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">05</span><div><strong>沙箱</strong><p>容器 / microVM、配额、网络白名单；隔离执行环境。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">06</span><div><strong>审批与策略</strong><p>服务端审批状态、一次性提交、可恢复；高风险动作人审。</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">07</span><div><strong>Trace 与评测钩子</strong><p>结构化 trace、回放、离线评测、告警。</p></div></div>'
        + "</div>"
    )
    state = (
        '<div class="state-flow">'
        '<span class="state-pill accent-amber">pending</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-teal">written</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-green">verified</span><span class="state-arrow">↔</span>'
        '<span class="state-pill accent-rose">stale</span>'
        '<div class="state-branch"><span>↳ 原子落盘：临时文件 + fsync + os.replace</span><span>↳ 唤醒前哈希审计：不一致自动降级 stale</span><span>↳ finish() 触发全量确定性校验</span></div>'
        "</div>"
    )
    return (
        diagram("Harness 的七个部件", "图 01", harness, "模型只是决策器；长任务能不能跑住，看的是外围运行时。", "运行时")
        + diagram("长任务外置状态机", "图 02", state, "状态要外置、版本化、能审计；只在末尾加门禁救不了开局走偏。", "状态")
    )


def book_orchestration_diagrams() -> str:
    workflows = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-amber"><span class="col-kicker">顺序</span><h3>Prompt chaining</h3><p>固定串行，中间加校验门；适合步骤清晰、可分解的任务。</p></div>'
        + '<div class="compare-col accent-amber"><span class="col-kicker">分类</span><h3>Routing</h3><p>先分类，再分发到专门的提示、工具或模型。</p></div>'
        + '<div class="compare-col accent-teal"><span class="col-kicker">并行</span><h3>Parallelization</h3><p>拆独立子任务并行（sectioning），或同一任务多跑几次投票（voting）。</p></div>'
        + "</div>"
        + '<div class="compare-grid three" style="margin-top:10px">'
        + '<div class="compare-col accent-blue"><span class="col-kicker">动态</span><h3>Orchestrator-workers</h3><p>中心模型动态拆任务，分给 worker，再汇总；子任务数量不确定时用。</p></div>'
        + '<div class="compare-col accent-rose"><span class="col-kicker">迭代</span><h3>Evaluator-optimizer</h3><p>一个模型生成，另一个按标准评价并反馈；评价标准要清楚。</p></div>'
        + '<div class="compare-col accent-green"><span class="col-kicker">选择</span><h3>先简单，后复杂</h3><p>能一次生成就一次生成；能固定路径就 Workflow；子任务不确定才上编排。</p></div>'
        + "</div>"
    )
    protocols = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-teal"><span class="col-kicker">MCP</span><h3>连工具</h3><p>Host 管体验与策略，Client 维护连接，Server 暴露工具 / 资源 / 提示模板。</p></div>'
        + '<div class="compare-col accent-blue"><span class="col-kicker">A2A</span><h3>连 Agent</h3><p>Agent Card 做能力发现，支持长任务、流式与异步通知。</p></div>'
        + '<div class="compare-col accent-amber"><span class="col-kicker">AG-UI</span><h3>连前端</h3><p>Agent 与前端应用的实时双向事件流。</p></div>'
        + "</div>"
    )
    return (
        diagram("五种 Workflow 模式", "图 01", workflows, "五种模式是积木，可以组合；能用简单方案解决，就不要上复杂编排。", "编排")
        + diagram("三个协议，各管一段", "图 02", protocols, "MCP 连工具，A2A 连 Agent，AG-UI 连前端；协议不自动解决安全与质量。", "协议")
    )


def book_quality_diagrams() -> str:
    comic = (
        '<figure class="book-figure">'
        '<a href="assets/book/part-05-comic.webp">'
        '<img src="assets/book/part-05-comic.webp" alt="第 5 篇开篇漫画：分数高了，为什么还不能上线？" loading="lazy">'
        '</a>'
        '<figcaption>第 5 篇开篇漫画：分数高了，为什么还不能上线？</figcaption>'
        '</figure>'
    )
    levels = (
        '<div class="stack">'
        + '<div class="stack-layer accent-amber"><span class="layer-index">01</span><div><strong>组件</strong><p>Schema 合法率、检索 Recall@K、工具成功率 → 确定性断言。</p></div></div>'
        + '<div class="stack-layer accent-teal"><span class="layer-index">02</span><div><strong>轨迹</strong><p>工具选择、参数、顺序、重复调用、步数 → 规则 + 轨迹 Judge。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">03</span><div><strong>结果</strong><p>正确性、完整性、忠实度、任务成功率 → Golden set、人工、LLM Judge。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">04</span><div><strong>系统</strong><p>P50 / P95 延迟、Token、成本、超时率 → 线上观测与 A/B。</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">05</span><div><strong>安全</strong><p>越权率、注入成功率、敏感数据泄露率 → 红队用例。</p></div></div>'
        + "</div>"
    )
    e2e = (
        '<div class="stack">'
        + '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>事实源</strong><p>环境登记、API 契约、执行范围、UI manifest / profile。</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>执行</strong><p>API 测试、UI 浏览器 Agent、质量门禁 DAG、探针。</p></div></div>'
        + '<div class="stack-layer accent-amber"><span class="layer-index">03</span><div><strong>证据</strong><p>JUnit / JSON、截图、日志、fixture / cleanup 账本。</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">04</span><div><strong>判定</strong><p>FINAL_VERDICT、失败归因、RELEASE_DECISION、固定报告。</p></div></div>'
        + "</div>"
    )
    verdict = flowchart_asset("site-e2e-04", "测试事实与发布判断分离")
    return (
        comic
        + diagram("评测的五个层级", "图 01", levels, "只看最终文本会掩盖「碰巧答对」的危险轨迹；五层要分开看。", "五层")
        + diagram("E2E 的四层结构", "图 02", e2e, "测试不是「跑一下」，而是事实源、执行、证据和判定的完整链路。", "四层")
        + diagram("测试事实与发布判断分离", "图 03", verdict, "环境问题、测试问题和待核查项保留原始异常；只有确认产品缺陷阻塞发布。", "双层")
    )


def book_deliveryai_diagrams() -> str:
    architecture = flowchart_asset("site-book-deliveryai-01", "DeliveryAI 控制面与执行面")
    eval_loop = flowchart_asset("site-eval-02", "评测优化闭环")
    return (
        diagram("DeliveryAI 控制面与执行面", "图 01", architecture, "控制面负责状态与编排，执行面负责 Daemon、Sandbox 和模型调用；所有状态变化都要有幂等和恢复路径。", "架构")
        + diagram("评测优化闭环", "图 02", eval_loop, "每一步都有冻结输入和状态；报告由后端生成，最后由人决定是否采纳。", "闭环")
    )


def book_interview_diagrams() -> str:
    steps = flowchart_asset("site-book-interview-01", "四步答题法")
    lines = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-amber"><span class="col-kicker">01</span><h3>Agent 评测</h3><p>判断 Agent / 工作流有没有变好：问题池 → 评测集 → 基线 / 候选 → 报告 → 采纳。</p></div>'
        + '<div class="compare-col accent-teal"><span class="col-kicker">02</span><h3>端到端测试</h3><p>判断真实产品链路能不能发布：API / UI 分层、固定 DAG、双层判定、证据。</p></div>'
        + '<div class="compare-col accent-blue"><span class="col-kicker">03</span><h3>DeliveryAI 架构</h3><p>多 Agent 平台怎么组织、怎么恢复：控制面 / 执行面、Session / Turn、Daemon、租户隔离。</p></div>'
        + "</div>"
        + '<div class="compare-grid three" style="margin-top:10px">'
        + '<div class="compare-col accent-rose"><span class="col-kicker">04</span><h3>智能客服</h3><p>生成式服务怎么从 RAG 走到生产：知识治理、Harness、工具、评测、沙箱。</p></div>'
        + '<div class="compare-col accent-green"><span class="col-kicker">方法</span><h3>四步答题法</h3><p>结论 → 背景 → 实现 → 验证与取舍；被追问时先讲目标、约束和代价。</p></div>'
        + '<div class="compare-col accent-amber"><span class="col-kicker">陷阱</span><h3>七个常见坑</h3><p>混三套评测、把 BLOCKED 说成通过、把测试事实当发布判断、把模型自报当证据。</p></div>'
        + "</div>"
    )
    return (
        diagram("四步答题法", "图 01", steps, "先给结论，再讲取舍，最后给证据；不要一上来堆接口名。", "方法")
        + diagram("四条主题线与常见陷阱", "图 02", lines, "四条线各有一句话定位；被问到时先定位主题，再展开。", "地图")
    )


def main_v2() -> None:
    SITE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    records: list[tuple[str, str, str, list[tuple[int, str, str]], str, str]] = []

    def add(
        slug: str,
        nav_key: str,
        title: str,
        eyebrow: str,
        description: str,
        sources: list[SourcePart],
        diagrams_html: str,
        stats: list[tuple[str, str]],
        after_body: str = "",
    ) -> None:
        body, toc = build_page_v2(slug, title, eyebrow, description, sources, diagrams_html, stats)
        records.append((slug, nav_key, title, body + after_body, toc, description))

    home_body, home_toc = build_home_v2()
    records.append(("index", "home", "面试复习工作台", home_body, home_toc, "Java 高频面试、Agent 面试考点与简历项目深挖。"))
    for slug, title, description in REVIEW_ROUTES:
        body, toc = build_review_page(slug, title)
        records.append((slug, "home", title, body, toc, description))
    library_body, library_toc = build_library()
    records.append(("review-library", "home", "面试复习资料库", library_body, library_toc, "全书、Java 讲义与专栏、Agent 评测、E2E、架构、客服和术语。"))

    add(
        "book",
        "book",
        "Agent 工程体系",
        "BOOK / AGENT ENGINEERING",
        "按 Agent 体系学习地图重排的全书：六阶段主线、七篇三十章，从模型接口到评测、端到端测试与 DeliveryAI 实战。",
        [SourcePart(DOCS / "book/README.md")],
        book_diagrams(),
        [("7", "篇"), ("30", "章"), ("6", "阶段"), ("3", "条阅读路线")],
    )
    add(
        "book-01-foundations",
        "book",
        "第一篇 基础：模型接口与单 Agent",
        "BOOK / PART 01",
        "L0–L1：Agent 的边界与分层、模型接口、ReAct 循环、工具设计与 ACI。",
        [SourcePart(DOCS / "book/part-01-foundations.md")],
        book_foundations_diagrams(),
        [("4", "章"), ("L0–L1", "阶段"), ("2", "张图示"), ("12", "个自测")],
    )
    add(
        "book-02-context",
        "book",
        "第二篇 上下文、记忆与检索",
        "BOOK / PART 02",
        "L2：上下文是工作集，讲清压缩、长期记忆、RAG 与 Prompt Cache。",
        [SourcePart(DOCS / "book/part-02-context.md")],
        book_context_diagrams(),
        [("4", "章"), ("L2", "阶段"), ("2", "张图示"), ("12", "个自测")],
    )
    add(
        "book-03-runtime",
        "book",
        "第三篇 运行时与 Harness",
        "BOOK / PART 03",
        "L3：Harness 的七个部件、Workspace 与沙箱、长任务状态机、模型网关与路由。",
        [SourcePart(DOCS / "book/part-03-runtime.md")],
        book_runtime_diagrams(),
        [("4", "章"), ("L3", "阶段"), ("2", "张图示"), ("12", "个自测")],
    )
    add(
        "book-04-orchestration",
        "book",
        "第四篇 编排与多 Agent",
        "BOOK / PART 04",
        "L4：五种 Workflow 模式、多 Agent 与 Dynamic Workflow、MCP / A2A / AG-UI、研发工作流。",
        [SourcePart(DOCS / "book/part-04-orchestration.md")],
        book_orchestration_diagrams(),
        [("4", "章"), ("L4", "阶段"), ("2", "张图示"), ("12", "个自测")],
    )
    add(
        "book-05-quality",
        "book",
        "第五篇 评测与端到端测试",
        "BOOK / PART 05",
        "L5：评测五层、评分器与 Judge 校准、EDD、E2E 与质量门禁、失败归因、可观测性。",
        [SourcePart(DOCS / "book/part-05-quality.md")],
        book_quality_diagrams(),
        [("6", "章"), ("L5", "阶段"), ("3", "张图示"), ("18", "个自测")],
    )
    add(
        "book-06-deliveryai",
        "book",
        "第六篇 项目实战：DeliveryAI",
        "BOOK / PART 06",
        "把前五篇放回真实项目：DeliveryAI 架构、评测优化、E2E、智能客服与数据看板。",
        [SourcePart(DOCS / "book/part-06-deliveryai.md")],
        book_deliveryai_diagrams(),
        [("5", "章"), ("项目", "实战"), ("2", "张图示"), ("15", "个自测")],
    )
    add(
        "book-07-interview",
        "book",
        "第七篇 面试与复盘",
        "BOOK / PART 07",
        "答题框架、Agent 体系面试题库和 STAR+E 项目复盘，把书里的知识变成能讲出来的答案。",
        [SourcePart(DOCS / "book/part-07-interview.md")],
        book_interview_diagrams(),
        [("3", "章"), ("面试", "场景"), ("2", "张图示"), ("60+", "道题")],
    )
    add(
        "book-appendix",
        "book",
        "附录：名词、背景与学习资料",
        "BOOK / APPENDIX",
        "技术名词摘选、背景技术、六阶段学习地图、课程清单、研究索引和页面维护说明。",
        [SourcePart(DOCS / "book/appendix.md")],
        "",
        [("5", "个附录"), ("12", "个名词"), ("6", "个阶段"), ("13", "份资料")],
    )

    add(
        "knowledge-map",
        "home",
        "页面体系与知识地图",
        "SYSTEM / PAGE MAP",
        "复习路线、资料分组、图示读法与静态站点的维护方式。",
        [SourcePart(DOCS / "knowledge/knowledge-system.md")],
        knowledge_system_diagrams(),
        [("113", "功能页面"), ("8", "导航组"), ("7", "图示类型"), ("1", "唯一源文档")],
    )

    add(
        "evaluation",
        "evaluation",
        "评测全景：三套系统与优化链路",
        "EVALUATION / OVERVIEW",
        "先分清离线评测、节点评估和评测优化三套系统，再看端到端链路、卡点解法与面试讲法。",
        [SourcePart(DOCS / "interview/evaluation-flow.md", sections=["1. ", "2. ", "3. ", "8. ", "11. ", "12. "])],
        eval_diagrams(),
        [("3", "套评测系统"), ("4", "个优化阶段"), ("44", "个实现问答"), ("6", "张图示")],
    )
    add(
        "evaluation-optimization",
        "evaluation",
        "优化与报告：从优化任务到人工采纳",
        "EVALUATION / OPTIMIZATION",
        "优化任务状态机、生成与导入、四阶段工作流优化、报告可比性、门禁通过率和采纳事务。",
        [SourcePart(DOCS / "interview/evaluation-flow.md", sections=["4. ", "5. ", "6. ", "7. ", "9. ", "10. "])],
        eval_optimization_diagrams(),
        [("7", "个任务状态"), ("4", "个工作流阶段"), ("2", "层报告"), ("3", "张数据表")],
    )
    add(
        "evaluation-qa",
        "evaluation",
        "评测实现细节：44 个问答",
        "EVALUATION / FAQ",
        "按模块整理评测优化的实现细节：问题池、优化任务、评测集、报告、门禁通过率、采纳与开放题。",
        [SourcePart(DOCS / "interview/evaluation-qa.md")],
        eval_optimization_diagrams(),
        [("44", "个问答"), ("8", "个模块"), ("2", "个开放题"), ("1", "张速查表")],
    )
    add(
        "evaluation-practices",
        "evaluation",
        "其他项目评测经验与公开实践",
        "EVALUATION / PRACTICES",
        "客服平台、离线评测中心、节点评分器池、评测优化、E2E 门禁，以及公开 Agent 评测项目的共性做法。",
        [SourcePart(DOCS / "interview/agent-evaluation-practices.md")],
        eval_practices_diagrams(),
        [("5", "类内部实践"), ("6", "类公开框架"), ("8", "条原则"), ("3", "张图示")],
    )
    add(
        "evaluation-practices-2026",
        "evaluation",
        "评测公开资料补编：EDD、Judge 元评估与轨迹基准",
        "EVALUATION / PUBLIC PRACTICE 2026",
        "公众号与平台 2026 年新增评测资料：评测驱动开发、Judge 偏差校准、轨迹与动态基准、RAG 路由评测、可观测和发布门禁。",
        [SourcePart(DOCS / "interview/agent-eval-public-update-2026-12.md")],
        eval_public_2026_diagrams(),
        [("6", "条增量结论"), ("4", "类 Judge 偏差"), ("4", "项动态基准"), ("4", "张图示")],
    )

    add(
        "e2e",
        "e2e",
        "E2E 全景：API、环境与核心链路",
        "E2E / OVERVIEW",
        "E2E 的定位、仓库分层、API 执行链路、环境认证、核心业务闭环、当前状态和快速命令。",
        [SourcePart(DOCS / "interview/e2e-flow.md", sections=["1. ", "2. ", "3. ", "7. ", "8. ", "10. ", "12. "])],
        e2e_diagrams(),
        [("4", "层结构"), ("4", "节点 DAG"), ("6", "个退出码"), ("61", "个问答")],
    )
    add(
        "e2e-ui",
        "e2e",
        "UI 两段式 Agent 协议",
        "E2E / UI PROTOCOL",
        "为什么自然语言 UI 用例需要两段式执行、emit-plan / emit-result / collect 的边界、结果契约和退出码。",
        [SourcePart(DOCS / "interview/e2e-flow.md", sections=["4. "])],
        e2e_ui_diagrams(),
        [("3", "段协议"), ("3", "种结果"), ("4", "个退出码"), ("2", "次安全重试")],
    )
    add(
        "e2e-gate",
        "e2e",
        "质量门禁、归因与探针",
        "E2E / QUALITY GATE",
        "固定质量门禁 DAG、fail-closed、测试事实与发布判断分离、固定报告、探针退出码和 SLO 晋级。",
        [SourcePart(DOCS / "interview/e2e-flow.md", sections=["5. ", "6. ", "9. ", "11. "])],
        e2e_gate_diagrams(),
        [("4", "类归因"), ("4", "个 DAG 节点"), ("4", "个 SLO 指标"), ("3", "个晋级阶段")],
    )
    add(
        "e2e-qa",
        "e2e",
        "E2E 实现细节：61 个问答",
        "E2E / FAQ",
        "边界、认证隔离、API / UI、质量门禁、归因、当前状态和面试追问，共 61 个问答。",
        [SourcePart(DOCS / "interview/e2e-qa.md")],
        e2e_ui_diagrams(),
        [("61", "个问答"), ("10", "个章节"), ("6", "个退出码"), ("4", "类归因")],
    )
    add(
        "e2e-project",
        "e2e",
        "端到端测试项目资料",
        "E2E / PROJECT",
        "项目背景、目标边界、关键实现、难点取舍、当前状态和缺口。",
        [SourcePart(DOCS / "projects/e2e.md")],
        e2e_gate_diagrams(),
        [("4", "层架构"), ("4", "个模块"), ("6", "类缺口"), ("4", "类归因")],
    )

    add(
        "architecture",
        "architecture",
        "DeliveryAI 架构全景：六仓与领域模型",
        "ARCHITECTURE / OVERVIEW",
        "从产品全景、六仓地图到核心领域模型、请求入口、进程分工和关键不变量。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["1. ", "2. ", "3. ", "4. "])],
        arch_diagrams(),
        [("6", "个核心仓库"), ("4", "组领域对象"), ("4", "层结构"), ("16", "个章节")],
    )
    add(
        "architecture-execution",
        "architecture",
        "执行链路：Workflow、Session、Turn 与 Daemon",
        "ARCHITECTURE / EXECUTION",
        "工作流执行主链路、节点门禁、AgentSession / Turn、Daemon Claim、Lease、Sandbox 和模型网关。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["5. ", "6. ", "7. "])],
        arch_execution_diagrams(),
        [("4", "层执行对象"), ("3", "个进程"), ("4", "个状态"), ("1", "个事务边界")],
    )
    add(
        "architecture-platform",
        "architecture",
        "平台与数据：多租户、Artifact 与可靠性",
        "ARCHITECTURE / PLATFORM",
        "多租户与权限、数据与 Artifact、幂等与 Outbox、前端架构、评测 / E2E 接入和关键模块实现清单。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["8. ", "9. ", "10. ", "11. ", "12. ", "13. "])],
        arch_platform_diagrams(),
        [("3", "层租户边界"), ("5", "种 Artifact"), ("4", "个可靠性动作"), ("6", "个模块")],
    )
    add(
        "architecture-qa",
        "architecture",
        "架构问答与取舍",
        "ARCHITECTURE / FAQ",
        "架构取舍、当前风险、12 个架构面试问答和参考来源。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["14. ", "15. ", "16. "])],
        architecture_qa_diagrams(),
        [("12", "个问答"), ("5", "个取舍"), ("6", "类风险"), ("2", "张图示")],
    )
    add(
        "architecture-project",
        "architecture",
        "DeliveryAI 项目介绍",
        "ARCHITECTURE / PROJECT",
        "产品定位、核心概念、角色权限、模块地图、参与范围、技术亮点和当前状态。",
        [SourcePart(DOCS / "projects/deliveryai.md")],
        architecture_project_diagrams(),
        [("9", "个章节"), ("3", "类角色"), ("8", "个亮点"), ("3", "类状态")],
    )
    add(
        "architecture-cloud",
        "architecture",
        "公有云与私有化架构",
        "ARCHITECTURE / CLOUD",
        "公有云与私有化部署形态、Manager 管理端、登录认证、AgentKit Sandbox 与系统集成、客户账号资源与鉴权、产品化改造和研发治理。",
        [SourcePart(DOCS / "architecture/deliveryai-public-cloud-architecture.md")],
        architecture_cloud_diagrams(),
        [("2", "种交付形态"), ("5", "类账号资源"), ("4", "个关键模块"), ("3", "类治理")],
    )

    add(
        "customer-service",
        "customer-service",
        "智能客服全景：从 RAG 到 Harness",
        "CUSTOMER SERVICE / OVERVIEW",
        "智能客服的四阶段演进、多源知识与 RAG、生产级 Harness、工具调用、澄清续接和可观测性。",
        [SourcePart(DOCS / "research/ai-customer-service-practice.md", sections=["一、", "二、", "三、"])],
        cs_diagrams(),
        [("4", "个演进阶段"), ("4", "路知识"), ("3", "层风控"), ("2.0", "Harness")],
    )
    add(
        "customer-service-practice",
        "customer-service",
        "客服业务与共建底座",
        "CUSTOMER SERVICE / PRACTICE",
        "电商与本地生活差异、智能客服评测体系、长短期记忆、沙箱和跨业务共建。",
        [SourcePart(DOCS / "research/ai-customer-service-practice.md", sections=["四、", "五、", "六、"])],
        cs_practice_diagrams(),
        [("2", "类业务"), ("3", "个评测阶段"), ("3", "个底座"), ("2", "类差异")],
    )
    add(
        "customer-service-rag",
        "customer-service",
        "RAG 知识检索与对话链路拆解",
        "CUSTOMER SERVICE / RAG PIPELINE",
        "从对话入口到检索服务：主流程、ES 三索引、多场景检索与 Rerank、复杂问题拆解、角标溯源、缓存与降级。",
        [SourcePart(DOCS / "research/rag-knowledge-retrieval-dialogue.md")],
        cs_rag_diagrams(),
        [("3", "类知识索引"), ("10", "个章节"), ("4", "类核对疑点"), ("4", "张图示")],
    )
    add(
        "customer-service-landscape",
        "customer-service",
        "2026 智能客服产品格局与工程落地现状",
        "CUSTOMER SERVICE / LANDSCAPE 2026",
        "行业数据与口径、四类玩家对比、能力边界、十项评测指标、落地节奏，以及与本仓库项目的对照。",
        [SourcePart(DOCS / "research/customer-service-landscape-2026.md")],
        cs_landscape_diagrams(),
        [("4", "类玩家"), ("10", "项评测指标"), ("3", "类能力边界"), ("3", "张图示")],
    )
    add(
        "customer-service-platform-shift",
        "customer-service",
        "从 Coze 企业版下线看 AI 工作流平台退潮",
        "CUSTOMER SERVICE / PLATFORM SHIFT",
        "视频观点核对、Coze 时间线、同类平台对比与选型，落到智能客服项目的 Workflow + Agent 分层和资产可迁移性。",
        [SourcePart(DOCS / "research/ai-workflow-platform-shift.md")],
        cs_shift_diagrams(),
        [("10+", "同类平台"), ("6", "条观点核对"), ("6", "条落地启示"), ("3", "张图示")],
    )

    add(
        "tech-background",
        "knowledge",
        "背景技术：FaaS、沙箱、Turn 与评测",
        "KNOWLEDGE / BACKGROUND",
        "从 FaaS、沙箱、Agent、Harness、Workflow、Turn、Lease、RAG 到评测和发布判断的技术背景。",
        [SourcePart(DOCS / "knowledge/tech-background.md")],
        knowledge_diagrams(),
        [("18", "个主题"), ("16", "个核心概念"), ("3", "句话记住"), ("2", "张图")],
    )
    add(
        "glossary",
        "knowledge",
        "技术名词表",
        "KNOWLEDGE / GLOSSARY",
        "按平台、Agent、评测、可靠性和智能客服分类的名词解释：定义、项目用法和常见误区。",
        [SourcePart(DOCS / "knowledge/tech-glossary.md")],
        glossary_diagrams(),
        [("5", "个分类"), ("50+", "个名词"), ("3", "条记忆法"), ("1", "张索引图")],
    )

    add(
        "interview",
        "interview",
        "面试速查与答题地图",
        "INTERVIEW / CHEATSHEET",
        "把评测、E2E、技术架构和智能客服四条线串成一套可讲叙事：30 秒 / 2 分钟介绍、高频问答和数字速查。",
        [SourcePart(DOCS / "interview/interview-cheatsheet.md")],
        interview_diagrams(),
        [("105", "个专题问答"), ("4", "条主题线"), ("4", "步答题法"), ("30s", "快速介绍")],
    )
    add(
        "agent-dev-evaluation-a-side",
        "interview",
        "Agent 开发与评测岗 A 面：四维能力与问答题",
        "INTERVIEW / A-SIDE",
        "按项目经历、Agent 基础、Agent 评测和编程语言四个维度核对，附原提纲修订建议、面试速记，以及 44 道评测问答和 61 道 E2E 问答原文。",
        [SourcePart(DOCS / "interview/agent-dev-evaluation-a-side.md")],
        agent_side_diagrams(),
        [("4", "个考察维度"), ("105", "道问答题"), ("4", "处原提纲修正"), ("10", "分钟速记")],
    )

    add(
        JAVA_INTERVIEW,
        "interview",
        "Java 后端开发面试讲义",
        "INTERVIEW / JAVA BACKEND",
        "逐题复习 LeetCode Hot 100，结合牛客字节后端面经练算法变形、Java 基础和项目追问。",
        [SourcePart(JAVA_INTERVIEW_DOCS / "README.md")],
        "",
        [(str(len(JAVA_INTERVIEW_CHAPTERS)), "章"), ("100", "道 Hot 100 题"), ("11 万+", "正文汉字")],
    )
    for index, path in enumerate(JAVA_INTERVIEW_CHAPTERS):
        title, _ = first_h1(path.read_text(encoding="utf-8"))
        chapter_links = [f'<a class="text-link" href="{JAVA_INTERVIEW}.html">讲义目录</a>']
        if index > 0:
            previous_slug = java_chapter_slug(JAVA_INTERVIEW_CHAPTERS[index - 1])
            chapter_links.insert(0, f'<a class="text-link" href="{previous_slug}.html">上一章</a>')
        if index + 1 < len(JAVA_INTERVIEW_CHAPTERS):
            next_slug = java_chapter_slug(JAVA_INTERVIEW_CHAPTERS[index + 1])
            chapter_links.append(f'<a class="text-link" href="{next_slug}.html">下一章</a>')
        chapter_nav = '<nav class="hero-actions" aria-label="章节导航">' + "".join(chapter_links) + "</nav>"
        add(
            java_chapter_slug(path),
            "interview",
            title or path.stem,
            "JAVA BACKEND",
            "《Java 后端开发面试讲义》",
            [SourcePart(path)],
            "",
            [(f"{index + 1} / {len(JAVA_INTERVIEW_CHAPTERS)}", "章节")],
            after_body=chapter_nav,
        )

    column_focus = java_column_focus()
    add(
        JAVA_COLUMN,
        "interview",
        "Java 面试全解析",
        "INTERVIEW / JAVA COLUMN",
        "37 篇聚焦 Java 技术面试的专栏：基础、集合、IO、并发、Spring、MySQL、Redis、设计模式、算法与 JVM，配 19 张原创漫画和 9 组讲解图。",
        [SourcePart(JAVA_COLUMN_DOCS / "README.md")],
        java_column_comic("README.md"),
        [(str(len(JAVA_COLUMN_CHAPTERS)), "篇"), ("500+", "道面试题"), (str(len(JAVA_COLUMN_COMICS) - 1), "张漫画图解")],
    )
    for index, path in enumerate(JAVA_COLUMN_CHAPTERS):
        raw = path.read_text(encoding="utf-8")
        title, _ = first_h1(raw)
        num = path.name[:2]
        focus = column_focus.get(num, "《Java 面试全解析》")
        minutes = max(2, round(cjk_count(raw) / 320))
        questions = len(re.findall(r"^#{2,3}\s+\d+[.、]\s", raw, re.M))
        stats = [
            (f"{index + 1} / {len(JAVA_COLUMN_CHAPTERS)}", "篇"),
            (f"{minutes} 分钟", "预计阅读"),
        ]
        if questions:
            stats.append((str(questions), "道面试题"))
        diagrams_html = (
            java_column_pager(index, compact=True)
            + java_column_comic(path.name)
            + java_column_diagrams(path.name)
        )
        add(
            java_column_slug(path),
            "interview",
            title or path.stem,
            f"JAVA INTERVIEW · {java_column_group(index + 1)}",
            focus,
            [SourcePart(path)],
            diagrams_html,
            stats,
            after_body=java_column_pager(index),
        )

    search_pages: list[tuple[str, str, list[tuple[int, str, str]]]] = []
    for slug, nav_key, title, body, toc, desc in records:
        html_doc = page_shell_v2(slug, nav_key, body, toc_html_v2(toc), title, desc)
        html_doc = "\n".join(line.rstrip() for line in html_doc.splitlines()) + "\n"
        (SITE / f"{slug}.html").write_text(html_doc, encoding="utf-8")
        search_pages.append((slug, title, toc))

    (ASSETS / "search-index.js").write_text(build_search_index(search_pages), encoding="utf-8")
    total_cjk = sum(cjk_count(p.read_text(encoding="utf-8")) for p in DOCS.rglob("*.md"))
    print(f"Built {len(records)} pages into {SITE}")
    print(f"Docs CJK characters: {total_cjk}")


if __name__ == "__main__":
    main_v2()
