# Java 面试全解析

一套按「核心知识点 + 相关面试题」组织的 Java 面试专栏，共 40 篇。前 12 篇打 Java 语言基础，中间覆盖集合、IO、并发、Spring 与数据库，后段汇总消息队列、分布式、MySQL、Redis、设计模式、算法和 JVM 的高频题。

## 怎么读

- 时间紧时，先读第 13、14、15 篇梳理集合，再读第 20 至 25 篇覆盖线程池与并发，最后用第 33、34、37 篇补 MySQL、Redis 和 JVM。
- 每篇先看正文知识点，再遮住答案口述「相关面试题」，能说清结论、原理和一个反例再继续。
- 需要按最新面试口径复习时，配合 [Java 后端开发面试讲义](../java-backend/README.md) 使用：那份讲义按 JDK 17 / 21 重写了口述答案，并补充了 LeetCode Hot 100 与面经对照。

## 漫画图解

关键章节配了原创四格漫画，先看图建立直觉，再回到正文抠细节：

| 位置 | 漫画 | 记什么 |
| --- | --- | --- |
| 本页顶部 | [40 篇学习地图](01-offer.md) | 基础 → 集合 → 并发 → 框架 → 数据库 → 进阶 |
| 第 03 篇 | [Integer 缓存的小秘密](03-primitives-wrappers.md) | -128–127 复用对象，比较用 equals |
| 第 14 篇 | [HashMap 怎么存数据](14-map.md) | 数组 + 链表 + 红黑树，冲突与扩容 |
| 第 20 篇 | [线程池接单记](20-threadpoolexecutor.md) | 核心线程 → 队列 → 非核心线程 → 拒绝策略 |
| 第 25 篇 | [CAS 与 ABA 陷阱](25-locks-cas.md) | 比较并交换，ABA 用版本号解决 |
| 第 27 篇 | [Spring MVC 请求的旅行](27-springmvc.md) | DispatcherServlet → Handler → ViewResolver |
| 第 34 篇 | [缓存三兄弟](34-redis.md) | 穿透、击穿、雪崩的成因与解法 |
| 第 37 篇 | [JVM 内存地图](37-jvm.md) | 栈私有、堆共享，对象多在 Eden 出生 |

## 目录

### 开篇 · 01

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 01 | [如何轻松获得 Offer](01-offer.md) | 专栏缘起、内容大纲与学习建议 |

### 基础篇 · 02–12

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 02 | [Java 程序是如何执行的](02-java-execution.md) | 发展简史、JDK / JRE / JVM、编译执行与热点代码判定 |
| 03 | [基本数据类型和包装类](03-primitives-wrappers.md) | 8 种基本类型、包装类缓存、自动装箱拆箱与相等性 |
| 04 | [深入理解字符串](04-string.md) | String 不可变、常量池、StringBuilder / StringBuffer 与常用 API |
| 05 | [运算符和流程控制](05-operators-flow.md) | 算术与条件运算符、if / switch / 循环 |
| 06 | [异常处理](06-exceptions.md) | 异常体系、try-catch-finally、受检异常与常见异常题 |
| 07 | [时间操作](07-date-time.md) | Date / Calendar、JDK 8 时间 API 与日期计算 |
| 08 | [数组和排序算法](08-array-sort.md) | 数组声明、遍历、拷贝、填充、冒泡与选择排序 |
| 09 | [类与 Object](09-class-object.md) | 类与对象、构造方法、继承、访问修饰符和 Object 常用方法 |
| 10 | [内部类和枚举](10-inner-enum.md) | 成员 / 静态 / 局部 / 匿名内部类、枚举类及其序列化 |
| 11 | [抽象类和接口](11-abstract-interface.md) | 抽象类与接口的差异、JDK 8 接口默认方法与静态方法 |
| 12 | [克隆和序列化](12-clone-serialization.md) | 浅克隆与深克隆、Serializable、serialVersionUID |

### 集合与数据结构 · 13–16

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 13 | [集合详解之 Collection](13-collection.md) | List / Set / Queue 家族、集合与数组互转、比较器 |
| 14 | [集合详解之 Map](14-map.md) | HashMap 数据结构、put / get 流程、扩容与 TreeMap |
| 15 | [泛型和迭代器](15-generics-iterator.md) | 泛型优点、通配符、类型擦除和 Iterator / foreach |
| 16 | [数据结构之队列](16-queue.md) | Queue、Deque、阻塞队列、优先队列与延迟队列 |

### IO 与代理 · 17–18

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 17 | [java.io 包下的类](17-io.md) | BIO / NIO / AIO、字节流与字符流、缓冲流和 Files |
| 18 | [JDK 原生动态代理](18-dynamic-proxy.md) | 反射基础、JDK 动态代理与 CGLIB 的差异 |

### 并发篇 · 19–25

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 19 | [为什么需要线程](19-thread.md) | 进程与线程、线程创建、优先级、线程状态和死锁 |
| 20 | [线程池之 ThreadPoolExecutor](20-threadpoolexecutor.md) | 核心参数、任务提交与执行流程、拒绝策略 |
| 21 | [线程池之 Executors](21-executors.md) | 六种常用线程池的创建方式、适用场景和注意事项 |
| 22 | [ThreadLocal 有什么用](22-threadlocal.md) | ThreadLocal 隔离机制、InheritableThreadLocal 与内存泄漏 |
| 23 | [synchronized 和 ReentrantLock](23-synchronized-reentrantlock.md) | 线程安全、synchronized 锁升级、ReentrantLock 与条件队列 |
| 24 | [Java 并发包中的高级同步工具](24-juc-tools.md) | CountDownLatch、CyclicBarrier、Semaphore 和 Phaser |
| 25 | [Java 中的各种锁和 CAS](25-locks-cas.md) | 乐观锁 / 悲观锁、公平锁、读写锁、自旋锁、CAS 与 ABA |

### 框架与数据访问 · 26–30

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 26 | [Spring 核心功能演示](26-spring-core.md) | IoC、DI、AOP、Bean 生命周期和常用注解 |
| 27 | [Spring MVC 核心组件](27-springmvc.md) | 请求执行流程、核心组件、类型转换、拦截器与注解 |
| 28 | [Spring Boot 的创建方式](28-springboot.md) | 项目创建、内置容器、配置文件和自动配置 |
| 29 | [MyBatis 核心组件](29-mybatis.md) | 核心接口、XML 映射、SqlSession 生命周期与执行流程 |
| 30 | [对数据库的基本操作步骤](30-database-basics.md) | MyBatis 注解版、JDBC 操作步骤与事务基础 |

### 分布式与数据库 · 31–34

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 31 | [消息队列面试题汇总](31-message-queue.md) | RabbitMQ、Kafka 对比、消息可靠性与常见问题 |
| 32 | [Java 分布式框架面试题合集](32-distributed-framework.md) | Dubbo、Zookeeper、Spring Cloud 与分布式事务 |
| 33 | [MySQL 面试题汇总](33-mysql.md) | 存储引擎、索引、事务、锁、优化和常见 SQL 题 |
| 34 | [Redis 面试题汇总](34-redis.md) | 数据结构、缓存穿透 / 击穿 / 雪崩、持久化、主从与集群 |

### 进阶专题 · 35–38

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 35 | [设计模式常见面试题汇总](35-design-patterns.md) | 创建型、结构型、行为型模式及 Spring 中的经典应用 |
| 36 | [算法常用面试题汇总](36-algorithms.md) | 排序、查找、链表、树与高频手写算法题 |
| 37 | [JVM 面试题汇总](37-jvm.md) | 内存区域、垃圾回收、类加载与常用 JVM 参数 |
| 38 | [常见面试题翻车合集](38-common-mistakes.md) | 高频易错题、并发与分布式场景的踩坑点 |

### 结语与加餐 · 39–40

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 39 | [结语：日拱一卒无有尽，功不唐捐终入海](39-conclusion.md) | 学习力、思考力与行动力 |
| 40 | [加餐：Java 面试通关攻略](40-interview-playbook.md) | 面试前准备、面试中表现与面试后复盘 |

## 整理说明

- 已删除读者交流群、二维码、个人微信、公众号等引流内容，统一了标题层级、列表、表格与代码块格式。
- 原专栏配图托管在已下线的图床，无法恢复；已在 8 个关键章节补充原创四格漫画，其余页面保留完整文字。漫画用于建立直觉，具体结论以正文为准。
- 内容写于 2019 年前后，已经修正了明显错别字和失效链接；JDK 版本、垃圾回收器、锁优化等随时间变化的描述已在相关章节补充版本提示，最新口径以《Java 后端开发面试讲义》为准。

相关：[Java 后端开发面试讲义](../java-backend/README.md) · [面试速查](../interview-cheatsheet.md) · [知识网站](../../../site/index.html)
