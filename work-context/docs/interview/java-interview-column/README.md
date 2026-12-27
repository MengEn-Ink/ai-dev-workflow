# Java 面试全解析

一套只聚焦 Java 技术面试的专栏，共 37 篇。前 11 篇打 Java 语言基础，中间覆盖集合、IO、并发、Spring 与数据库，后段汇总消息队列、分布式、MySQL、Redis、设计模式、算法和 JVM 的高频题。原专栏的开篇推销、结语及求职软技能内容已删除，主题收敛为技术知识点与面试题。

## 怎么读

- 时间紧时，先读第 12、13、14 篇梳理集合，再读第 18 至 24 篇覆盖线程与并发，最后用第 32、33、36 篇补 MySQL、Redis 和 JVM。
- 每篇先看正文知识点和开头的漫画 / 讲解图，再遮住答案口述「相关面试题」，能说清结论、原理和一个反例再继续。
- 需要按最新面试口径复习时，配合 [Java 后端开发面试讲义](../java-backend/README.md) 使用：那份讲义按 JDK 17 / 21 重写了口述答案，并补充了 LeetCode Hot 100 与面经对照。

## 漫画图解

20 张原创四格漫画，先看图建立直觉，再回正文抠细节：

| 位置 | 漫画 | 记什么 |
| --- | --- | --- |
| 本页顶部 | 37 篇学习地图 | 基础 → 集合 → 并发 → 框架 → 数据库 → 进阶 |
| 第 02 篇 | [Integer 缓存的小秘密](02-primitives-wrappers.md) | -128–127 复用对象，比较用 equals |
| 第 04 篇 | [i++ 和 ++i 的区别](04-operators-flow.md) | i++ 先取值再自增，++i 先自增再取值 |
| 第 09 篇 | [内部类四兄弟与枚举](09-inner-enum.md) | 成员 / 静态 / 局部 / 匿名；枚举是 final 类 |
| 第 11 篇 | [浅克隆与深克隆](11-clone-serialization.md) | 浅克隆共享引用，深克隆递归复制 |
| 第 13 篇 | [HashMap 怎么存数据](13-map.md) | 数组 + 链表 + 红黑树，冲突与扩容 |
| 第 14 篇 | [泛型擦除](14-generics-iterator.md) | 检查在编译期，运行前类型被擦除 |
| 第 15 篇 | [队列家族](15-queue.md) | Queue、Deque、阻塞队列与延迟队列 |
| 第 18 篇 | [线程的一生](18-thread.md) | 新建 → 就绪 → 阻塞 / 等待 → 终止 |
| 第 19 篇 | [线程池接单记](19-threadpoolexecutor.md) | 核心线程 → 队列 → 非核心线程 → 拒绝策略 |
| 第 22 篇 | [synchronized 与 ReentrantLock](22-synchronized-reentrantlock.md) | 自动锁 vs 手动锁，各自适用场景 |
| 第 24 篇 | [CAS 与 ABA 陷阱](24-locks-cas.md) | 比较并交换，ABA 用版本号解决 |
| 第 26 篇 | [Spring MVC 请求的旅行](26-springmvc.md) | DispatcherServlet → Handler → ViewResolver |
| 第 27 篇 | [Spring Boot 自动配置](27-springboot.md) | starter 引依赖，自动配置按条件生效 |
| 第 30 篇 | [消息队列三段式](30-message-queue.md) | 生产者 → Broker → 消费者，可靠性与幂等 |
| 第 31 篇 | [注册中心：服务的通讯录](31-distributed-framework.md) | 提供者注册，消费者订阅 |
| 第 33 篇 | [缓存三兄弟](33-redis.md) | 穿透、击穿、雪崩的成因与解法 |
| 第 34 篇 | [设计模式四件套](34-design-patterns.md) | 单例、工厂、代理、观察者 |
| 第 35 篇 | [二分查找：每次砍一半](35-algorithms.md) | 有序、循环条件、防溢出 mid、收缩边界 |
| 第 36 篇 | [JVM 内存地图](36-jvm.md) | 栈私有、堆共享，对象多在 Eden 出生 |

## 目录

### 基础篇 · 01–11

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 01 | [Java 程序是如何执行的](01-java-execution.md) | 发展简史、JDK / JRE / JVM、编译执行与热点代码判定 |
| 02 | [基本数据类型和包装类](02-primitives-wrappers.md) | 8 种基本类型、包装类缓存、自动装箱拆箱与相等性 |
| 03 | [深入理解字符串](03-string.md) | String 不可变、常量池、StringBuilder / StringBuffer 与常用 API |
| 04 | [运算符和流程控制](04-operators-flow.md) | 算术与条件运算符、if / switch / 循环、自增陷阱 |
| 05 | [异常处理](05-exceptions.md) | 异常体系、try-catch-finally、受检异常与常见异常题 |
| 06 | [时间操作](06-date-time.md) | Date / Calendar、JDK 8 时间 API 与日期计算 |
| 07 | [数组和排序算法](07-array-sort.md) | 数组声明、遍历、拷贝、填充、冒泡与选择排序 |
| 08 | [类与 Object](08-class-object.md) | 类与对象、构造方法、继承、访问修饰符和 Object 常用方法 |
| 09 | [内部类和枚举](09-inner-enum.md) | 成员 / 静态 / 局部 / 匿名内部类、枚举类及其序列化 |
| 10 | [抽象类和接口](10-abstract-interface.md) | 抽象类与接口的差异、JDK 8 接口默认方法与静态方法 |
| 11 | [克隆和序列化](11-clone-serialization.md) | 浅克隆与深克隆、Serializable、serialVersionUID |

### 集合与数据结构 · 12–15

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 12 | [集合详解之 Collection](12-collection.md) | List / Set / Queue 家族、集合与数组互转、比较器 |
| 13 | [集合详解之 Map](13-map.md) | HashMap 数据结构、put / get 流程、扩容与 TreeMap |
| 14 | [泛型和迭代器](14-generics-iterator.md) | 泛型优点、通配符、类型擦除和 Iterator / foreach |
| 15 | [数据结构之队列](15-queue.md) | Queue、Deque、阻塞队列、优先队列与延迟队列 |

### IO 与代理 · 16–17

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 16 | [java.io 包下的类](16-io.md) | BIO / NIO / AIO、字节流与字符流、缓冲流和 Files |
| 17 | [JDK 原生动态代理](17-dynamic-proxy.md) | 反射基础、JDK 动态代理与 CGLIB 的差异 |

### 并发篇 · 18–24

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 18 | [为什么需要线程](18-thread.md) | 进程与线程、线程创建、优先级、线程状态和死锁 |
| 19 | [线程池之 ThreadPoolExecutor](19-threadpoolexecutor.md) | 核心参数、任务提交与执行流程、拒绝策略 |
| 20 | [线程池之 Executors](20-executors.md) | 六种常用线程池的创建方式、适用场景和注意事项 |
| 21 | [ThreadLocal 有什么用](21-threadlocal.md) | ThreadLocal 隔离机制、InheritableThreadLocal 与内存泄漏 |
| 22 | [synchronized 和 ReentrantLock](22-synchronized-reentrantlock.md) | 线程安全、synchronized 锁升级、ReentrantLock 与条件队列 |
| 23 | [Java 并发包中的高级同步工具](23-juc-tools.md) | CountDownLatch、CyclicBarrier、Semaphore 和 Phaser |
| 24 | [Java 中的各种锁和 CAS](24-locks-cas.md) | 乐观锁 / 悲观锁、公平锁、读写锁、自旋锁、CAS 与 ABA |

### 框架与数据访问 · 25–29

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 25 | [Spring 核心功能演示](25-spring-core.md) | IoC、DI、AOP、Bean 生命周期和常用注解 |
| 26 | [Spring MVC 核心组件](26-springmvc.md) | 请求执行流程、核心组件、类型转换、拦截器与注解 |
| 27 | [Spring Boot 的创建方式](27-springboot.md) | 项目创建、内置容器、配置文件和自动配置 |
| 28 | [MyBatis 核心组件](28-mybatis.md) | 核心接口、XML 映射、SqlSession 生命周期与执行流程 |
| 29 | [对数据库的基本操作步骤](29-database-basics.md) | MyBatis 注解版、JDBC 操作步骤与事务基础 |

### 分布式与数据库 · 30–33

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 30 | [消息队列面试题汇总](30-message-queue.md) | RabbitMQ、Kafka 对比、消息可靠性与常见问题 |
| 31 | [Java 分布式框架面试题合集](31-distributed-framework.md) | Dubbo、Zookeeper、Spring Cloud 与分布式事务 |
| 32 | [MySQL 面试题汇总](32-mysql.md) | 存储引擎、索引、事务、锁、优化和常见 SQL 题 |
| 33 | [Redis 面试题汇总](33-redis.md) | 数据结构、缓存穿透 / 击穿 / 雪崩、持久化、主从与集群 |

### 进阶专题 · 34–37

| 篇 | 主题 | 重点 |
| --- | --- | --- |
| 34 | [设计模式常见面试题汇总](34-design-patterns.md) | 创建型、结构型、行为型模式及 Spring 中的经典应用 |
| 35 | [算法常用面试题汇总](35-algorithms.md) | 排序、查找、链表、树与高频手写算法题 |
| 36 | [JVM 面试题汇总](36-jvm.md) | 内存区域、垃圾回收、类加载与常用 JVM 参数 |
| 37 | [常见面试题翻车合集](37-common-mistakes.md) | 高频易错题、并发与分布式场景的踩坑点 |

## 整理说明

- 全文只保留 Java 技术面试内容：已删除原专栏开篇推销、鸡汤结语，以及简历、着装、礼仪、谈薪等非技术求职章节，并把剩余章节连续重排为 37 篇。
- 已删除读者交流群、二维码、个人微信、公众号等引流内容，统一了标题层级、列表、表格与代码块格式。
- 原专栏配图所在图床已下线，无法恢复；已补充 19 张原创四格漫画和 9 组讲解图（另有本页总览漫画 1 张），原有缺图章节均有图解可看。漫画和图解用于建立直觉，具体结论以正文为准。
- 内容写于 2019 年前后，已经修正了明显错别字和失效链接；JDK 版本、垃圾回收器、锁优化等随时间变化的描述已在相关章节补充版本提示，最新口径以《Java 后端开发面试讲义》为准。

相关：[Java 后端开发面试讲义](../java-backend/README.md) · [面试速查](../interview-cheatsheet.md) · [知识网站](../../../site/index.html)
