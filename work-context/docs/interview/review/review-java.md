# Java 高频面试

先用一句话说出机制，再用一个失败场景说明边界。做完必会题，可以去 [34 章后端讲义](../java-backend/README.md)或 [Java 面试全解析](../java-interview-column/README.md)补细节。

## collections | HashMap 查找为什么通常是 O(1)？并发写怎么办？

**答题要点：** 先按哈希定位桶，再用 equals 确认键；冲突时查桶内结构，命中复杂度取决于分布。扩容会迁移条目。并发使用 ConcurrentHashMap；读后判断再写是复合操作，还要考虑 computeIfAbsent 等原子接口。

**继续读：** [Java 基础与集合](../java-backend/01-java.md)。

## concurrency | 线程池队列满了会怎样？并行化如何避免把下游拖垮？

**答题要点：** ThreadPoolExecutor 先补核心线程，再尝试入队；队列满后尝试扩到最大线程数，仍不能接收才拒绝。用有界队列、调用超时和限流把并发控制在下游能承受的范围内。用队列等待、拒绝数和端到端延迟判断瓶颈。

**继续读：** [并发专题](../java-backend/02-concurrency.md) · [客服知识发布案例](review-resume.md#customer-service)。

## jvm | 接口突然变慢，怎么判断是不是 GC？

**答题要点：** 把请求延迟和 GC 暂停按时间对齐，区分停顿、CPU 争抢和分配速率过高。结合堆占用、对象晋升和线程状态缩小范围；如果 GC 时间无法解释延迟，再看线程池排队、锁和下游请求。

**继续读：** [JVM 面试题](../java-interview-column/36-jvm.md)。

## spring | 为什么调用了 @Transactional，异常后却没回滚？

**答题要点：** 先确认调用经过 Spring 事务代理。同类内部直接调用通常绕过代理；异常被吞掉，或异常类型不满足回滚规则，也可能不回滚。最后核对传播行为、数据源和写操作所在的事务边界。

**继续读：** [Spring 专题](../java-backend/05-spring.md)。

## mysql | 联合索引怎么选？两个事务为什么会死锁？

**答题要点：** 用真实查询里的等值、范围和排序来设计索引，用 EXPLAIN 和实际扫描行数验证。死锁是事务持锁后互等；读死锁记录找到冲突 SQL 和加锁顺序，统一顺序、缩短事务，必要时安全重试。

**继续读：** [索引与 SQL](../java-backend/06-mysql-index-sql.md) · [事务、MVCC 与锁](../java-backend/07-mysql-transactions.md) · [DeliveryAI 状态与并发案例](review-resume.md#deliveryai-state)。

## redis | 数据库更新后，如何避免缓存长时间读到旧值？

**答题要点：** 常用做法是数据库提交后删除缓存，并用 TTL 兜底；要说明删缓存失败和并发回填旧值的窗口。按业务容忍度选择重试、版本校验或关键读回源。先说缓存承诺多新的数据，再谈方案。

**继续读：** [Redis 与缓存](../java-backend/08-redis.md) · [客服知识发布案例](review-resume.md#customer-service)。

## messaging | MQ 已经重试了，为什么消费者还要做幂等？

**答题要点：** 确认丢失或消费者提交后崩溃，都可能触发重新投递。以业务事件 ID 去重，在业务写入所在事务里保证重复处理不会再产生副作用；成功后再确认。失败要区分可重试和需人工处理的记录。

**继续读：** [系统设计](../java-backend/09-system-design.md) · [智慧工厂巡检案例](review-resume.md#factory)。

## network | 调用下游超时时，为什么不能一律重试？

**答题要点：** 超时只说明没收到结果，服务端可能已经执行。先判断接口是否幂等、总时限还有多少、下游是否过载。必要时限制次数并退避；写操作可凭幂等键或查状态确认结果。

**继续读：** [操作系统与网络](../java-backend/04-os-network.md) · [客服多模型接入案例](review-resume.md#model-adapter)。

## algorithms | Hot 100 快练：最长无重复子串和 LRU 怎么手写？

**答题要点：** 滑动窗口始终保留无重复区间，左边界只能右移。LRU 用哈希表定位节点、双向链表维护最近访问顺序，命中时移到前端，容量满时淘汰末尾。说出复杂度，再测重复字符、空输入和容量为 1。

**动手练：** [Hot 100 Java 手撕](../java-backend/34-hot100-java-drills.md)。
