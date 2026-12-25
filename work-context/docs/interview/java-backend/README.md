# Java 后端开发面试讲义

适用岗位要求包括计算机基础、Java、SQL、Spring / Spring Boot、MySQL 和业务逻辑拆分。Redis 出现在技术栈要求中。HDFS、Hive、Spark、YARN 是大数据加分项。文中「必会」「常见」「加分」依据 JD 的措辞和技术关联编排。

## 先练什么

时间紧时，先做 Java 集合、并发、线程池，手写二分、滑动窗口和前缀和。随后口述 Spring 事务，实做 MySQL 联表、分页与两会话练习。用一个自己的项目串起业务拆分、幂等、限流、排障和验证。熟悉 Redis 后，再根据面试方向补 HDFS、Hive、Spark 与 YARN。

需要按题查时，直接进章节搜索题名。准备口述时先遮住参考答案，按题设说结论、机制、一个反例与验证方式。案例中的数字均用于教学。

## Hot 100 与字节面经

先看面经对照，选 LRU、K 个一组翻转链表、接雨水、最长无重复子串和课程表闭卷练习，再沿力扣官方分组补齐 100 道题。每道题附原题、做法、复杂度和边界提示。

| 章 | 主题 | 重点 |
| --- | --- | --- |
| 30 | [Hot 100 上篇](30-hot100-arrays-lists.md) | 哈希、双指针、滑动窗口、子串、数组、矩阵、链表 |
| 31 | [Hot 100 中篇](31-hot100-trees-search.md) | 二叉树、图、回溯、二分查找 |
| 32 | [Hot 100 下篇](32-hot100-dp-and-heap.md) | 栈、堆、贪心、动态规划与常用技巧 |
| 33 | [牛客字节后端面经对照](33-nowcoder-bytedance.md) | 面经原文、Hot 100 原题和变题、Java 与大数据追问 |
| 34 | [面经重点题 Java 手撕](34-hot100-java-drills.md) | 手写双链表 LRU、K 组翻转、接雨水、建树和单词搜索变形 |

## 核心考点

| 章 | 主题 | 重点 |
| --- | --- | --- |
| 01 | [Java 语言、集合与工程编码](01-java.md) | 值传递、相等性、HashMap、ConcurrentHashMap、泛型和资源关闭 |
| 02 | [Java 并发、线程池与 JVM](02-concurrency.md) | 内存模型、锁、线程池、ThreadLocal、虚拟线程、GC 和 OOM |
| 03 | [数据结构、算法与现场手撕](03-algorithms.md) | 二分、双指针、前缀和、链表、堆、树、图、动态规划 |
| 04 | [操作系统、Linux 与网络](04-os-network.md) | 进程线程、虚拟内存、I/O、多路复用、TCP、HTTP、连接池 |
| 05 | [Spring、Spring Boot 与接口工程](05-spring.md) | IoC、AOP、自调用、事务传播、自动配置、MVC 和测试 |
| 06 | [MySQL 索引、SQL 与慢查询](06-mysql-index-sql.md) | B+ 树、联合索引、执行计划、游标分页、联表、窗口函数 |
| 07 | [MySQL 事务、MVCC、锁与恢复](07-mysql-transactions.md) | 快照读、锁定读、死锁、日志、读写一致性、条件更新 |
| 08 | [Redis、缓存与分布式协调](08-redis.md) | 数据结构、过期淘汰、缓存一致性、持久化、集群、锁与限流 |
| 09 | [业务抽象、模块拆分与系统设计](09-system-design.md) | API、状态机、幂等、消息、失败恢复、资源预算与灰度 |
| 10 | [HDFS、Hive 与数仓 SQL](10-hdfs-hive.md) | 文件与块、元数据、分区、维度建模、迟到与重算 |
| 11 | [Spark、YARN 与任务排查](11-spark-yarn.md) | Shuffle、连接、AQE、数据倾斜、应用调度与资源 |
| 12 | [项目深挖、学习能力与沟通](12-projects-behavior.md) | 真实职责、量化口径、事故、选型、需求澄清与协作 |

## 实战与模拟

| 章 | 主题 | 练习 |
| --- | --- | --- |
| 13 | [算法实战](13-algorithm-lab.md) | Java 代码、输入反例和题型变形 |
| 14 | [Java 并发与 JVM 实验](14-concurrency-lab.md) | 线程池饱和、池内饥饿、取消、上下文和诊断 |
| 15 | [SQL 手写实战](15-sql-lab.md) | 小表造数、十道 SQL 题和预期结果 |
| 16 | [MySQL 两会话实战](16-transaction-lab.md) | 快照、行锁、条件写、领取版本和 outbox |
| 17 | [Spring 和 Java 后端实战](17-spring-lab.md) | 接口、异常、回滚、关停、真实入口和验收 |
| 18 | [系统设计案例](18-design-cases.md) | 导入、配置、预约、同步、排行榜、通知 |
| 19 | [线上排障模拟](19-incident-drills.md) | 连接池、锁、缓存、内存、网络、重复任务与数据 |
| 20 | [大数据实战](20-data-lab.md) | 数据样本、事件去重、指标口径、倾斜和补数 |
| 21 | [模拟面试一](21-mock-backend.md) | Java 后端、事务、索引、幂等与业务设计 |
| 22 | [模拟面试二](22-mock-fundamentals.md) | 手撕、计算机基础、Java 并发和白板推演 |
| 23 | [缓存与协调实战](23-cache-lab.md) | 回填竞态、过期窗口、集群、限流和重放 |
| 24 | [网络与容量实战](24-network-capacity-lab.md) | 延迟预算、CPU、带宽、压测和过载恢复 |
| 25 | [Java 进阶追问](25-java-followups.md) | 类型、锁作用域、资源所有权、超时与测试 |
| 26 | [数据库进阶追问](26-database-followups.md) | 唯一键、迁移、归档、读库与备份恢复 |
| 27 | [综合演练](27-final-practice.md) | 需求变更、代码评审、验收与回退 |
| 28 | [闭卷混合题](28-rapid-reasoning.md) | 随题设变化调整答案和一周复习计划 |
| 29 | [补充追问](29-more-followups.md) | 有序索引、外部排序、复用运行结果和清理 |
