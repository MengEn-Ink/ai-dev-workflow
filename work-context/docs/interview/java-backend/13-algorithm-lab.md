# 第十三章　算法实战：代码、反例与变形

以下方法适合放进同一个 Java 类练习。除特别声明外，数组和集合引用非空，输入内容符合题意。先复述契约，再写解法，最后拿给出的反例验算。额外空间不计题目明确要求返回的结果，递归栈仍计入。

## 练习 1　数一数和恰好等于目标的连续区间

**题目。** 输入是可正可负的整数数组。求和等于给定整数的所有非空连续区间数量。数组可以为空，答案可能超过 int。

```java
static long countTargetSums(int[] values, long target) {
    java.util.Map<Long, Long> counts = new java.util.HashMap<>();
    counts.put(0L, 1L);
    long prefix = 0;
    long answer = 0;
    for (int value : values) {
        prefix += value;
        answer += counts.getOrDefault(prefix - target, 0L);
        counts.merge(prefix, 1L, Long::sum);
    }
    return answer;
}
```

口述时把循环变量理解成“刚扫描完的前缀”，只从更早的前缀取配对。目标值为 0，输入三个 0 时，查到的频次逐步为 1、2、3，最终为 6。初始化的那次零前缀解释了所有从第一个元素开始的合法区间。以上代码假设目标与前缀的差也处在 long 范围，实际输入约束若是任意 long，可另处理减法的溢出。

**加问。** 如果输入是从数据库持续流入，存不下所有不同前缀怎么办？精确答案需要保留过去计数或可查询的外部状态。限制求的区间最长为一段容量后，可以逐出前缀。改变需求后内存才有新的界限，不要用近似计数回答要求精确的问题。

## 练习 2　返回窗口最大值的位置

**题目。** 目标是每个固定长度窗口里最大值的最早索引。窗口合法且大于零。位置比数值多携带了过期和并列信息。

```java
static int[] windowMaxIndices(int[] values, int k) {
    var queue = new java.util.ArrayDeque<Integer>();
    int[] result = new int[values.length - k + 1];
    for (int i = 0; i < values.length; i++) {
        while (!queue.isEmpty() && queue.peekFirst() <= i - k) {
            queue.removeFirst();
        }
        while (!queue.isEmpty() && values[queue.peekLast()] < values[i]) {
            queue.removeLast();
        }
        queue.addLast(i);
        if (i >= k - 1) {
            result[i - k + 1] = queue.peekFirst();
        }
    }
    return result;
}
```

**反例。** 数组 4、4、1，窗口为 2，正确位置为 0、1。把第二个 while 的比较从小于改成小于等于后，第一个窗口会选位置 1，数值答案仍一样，但位置信息变了。题面若只要数值且元素多次相同，保留最近位置是允许的。讲清并列规则能避免现场为一个比较符来回纠结。

**追问。** 若每个窗口的大小会变，右端持续向前但左端可能退回，被删掉的旧元素无法恢复。可以根据是否事先知道每个范围，考虑稀疏表、线段树或其他范围查询方法。若左端只会前进，保持相同淘汰逻辑。

## 练习 3　按依赖顺序运行任务

**题目。** 任务用从 0 到 n-1 的整数表示，边由先决任务指向后续任务。找任意可行顺序，存在环返回空列表。没有任务时空列表也是合法结果，调用者需要区分时可另加布尔字段。

```java
static java.util.List<Integer> taskOrder(int n, int[][] edges) {
    var next = new java.util.ArrayList<java.util.List<Integer>>(n);
    for (int i = 0; i < n; i++) {
        next.add(new java.util.ArrayList<>());
    }
    int[] indegree = new int[n];
    for (int[] edge : edges) {
        next.get(edge[0]).add(edge[1]);
        indegree[edge[1]]++;
    }
    var ready = new java.util.ArrayDeque<Integer>();
    var order = new java.util.ArrayList<Integer>();
    for (int i = 0; i < n; i++) {
        if (indegree[i] == 0) ready.addLast(i);
    }
    while (!ready.isEmpty()) {
        int id = ready.removeFirst();
        order.add(id);
        for (int to : next.get(id)) {
            if (--indegree[to] == 0) ready.addLast(to);
        }
    }
    return order.size() == n ? order : java.util.List.of();
}
```

**验算。** 从 0 到 1、从 0 到 2、从 1 到 3 与从 2 到 3 形成菱形。0 首先就绪，1 与 2 可交换，3 要等两个输入都完成。如果再加 3 到 1，处理顺序可能只包含 0、2，数量不足即可判断不能全完成。若要求反馈实际环路径，后续还需在未完成子图做带颜色和父指针的搜索。

**后端追问。** 这个算法求的是静态可行次序。真实调度还要区分“已取出”“正在运行”“成功完成”。只有先决任务的成功结果正确持久化后，才解除后续任务依赖。失败与重试不能每次都把入度再减一次。若编排系统需要重放，可用边完成事件的幂等标识。

## 练习 4　实现一个容量确定的 LRU

**题目。** 查询缺失返回空，键值均非空，最近读写视为最近使用。容量可以为零。先用标准库构造参考实现，再复述手写数据结构。

```java
static final class Lru<K, V> {
    private final int capacity;
    private final java.util.LinkedHashMap<K, V> values =
        new java.util.LinkedHashMap<>(16, 0.75f, true);

    Lru(int capacity) {
        if (capacity < 0) throw new IllegalArgumentException("capacity");
        this.capacity = capacity;
    }

    V get(K key) {
        return values.get(key);
    }

    void put(K key, V value) {
        values.put(key, value);
        if (values.size() > capacity) {
            var iterator = values.keySet().iterator();
            iterator.next();
            iterator.remove();
        }
    }
}
```

标准库选访问顺序。用哈希加双向链表手写时，Map 保存键到节点，链表头是最新、尾是最旧。命中移到前面，插入后多出的从尾移除，同时删除 Map 映射。访问会修改链表，所以并发版不能把 get 看作普通共享只读；更成熟的缓存会对竞争、淘汰、过期、内存上限另做设计。

**反例。** 容量为 2。依次 put A、put B、get A、put C。正确淘汰 B。如果把访问顺序关掉，容易淘汰 A。更新现有键检验节点数不增加。容量为零时刚放进去就被逐出，空缓存读不到任何值。

## 练习 5　合并区间时如何保留业务语义

**题目。** 每个半开区间表示一段任务运行时间，统计至少一个任务正在运行的所有时间。允许将相邻区间合并，因为覆盖的时间集合没有变化。需要在原区间不被编辑的条件下返回合并列表。

```java
static java.util.List<long[]> mergeIntervals(long[][] intervals) {
    long[][] ordered = intervals.clone();
    java.util.Arrays.sort(ordered, java.util.Comparator.comparingLong(a -> a[0]));
    var result = new java.util.ArrayList<long[]>();
    for (long[] interval : ordered) {
        if (interval[0] == interval[1]) continue;
        if (result.isEmpty() || result.get(result.size() - 1)[1] < interval[0]) {
            result.add(interval.clone());
        } else {
            long[] last = result.get(result.size() - 1);
            last[1] = Math.max(last[1], interval[1]);
        }
    }
    return result;
}
```

**说明。** 排序只需复制外层数组，排序不写每个区间的起止。结果中的区间另外复制，因为会改变当前归并段的结束。如果题目希望区分“相邻的两次运行”，即使区间相接也需分开存，判断符要改。测试相等起点、包含关系、零长度和输入顺序反转。

**延伸。** 如果问最大同时运行任务数，做端点事件扫描。半开区间在同一时刻结束与开始，排序时结束要先处理，或者同时间的增减一起汇总后统计。若用闭区间，交叠规则不同。不能只拿合并区间的长度推并发度。

## 练习 6　分区查询结果中的第 K 大

**题目。** 一批记录来自多个分区，按耗时取第 k 大，重复值分别计数，且流只能读一遍。使用大小不超过 k 的小根堆，输入不足 k 时返回空。

```java
static java.util.OptionalLong kthLargest(java.util.PrimitiveIterator.OfLong input, int k) {
    if (k <= 0) throw new IllegalArgumentException("k");
    var best = new java.util.PriorityQueue<Long>();
    while (input.hasNext()) {
        long value = input.nextLong();
        if (best.size() < k) {
            best.add(value);
        } else if (value > best.peek()) {
            best.remove();
            best.add(value);
        }
    }
    return best.size() < k
        ? java.util.OptionalLong.empty()
        : java.util.OptionalLong.of(best.peek());
}
```

**验算。** k 为 3，依次读 1、7、7、10，最后保留两个 7 和一个 10，第三大为 7。若改为第 k 个不同值，应维护候选内的值集合，避免堆重复。流式候选之外的旧值后来再次读到也可重新按规则比较，不能据此把频率类 Top K 化简。

**多机追问。** 每个分区取局部前 k 大，再合并可求全局前 k 大，因为在分区内落到第 k 名之后的项已有至少 k 项不弱于它。并列若要确定业务身份，用统一稳定比较器。全局按词频取前 k 则不能照搬，各分区排名靠后的同一个词合计后可能登顶。

## 练习 7　找最近的一处可恢复检查点

**题目。** 给定网格，障碍不可通过，可以向上下左右移动，每步成本相同。给定起点与多个检查点，返回最近点距离。未找到返回 -1，起点本身可为检查点。

**解法。** 将坐标编码为 `row * width + col`，队列存位置，另记访问状态。从起点入队开始，按层扩展。每次取出已入队的位置后先检查是否是目标，再看邻居是否在界内、可通过、未访问。入队时标记，保证每格最多处理一次。空间时间上界均为网格面积。若面积超出整数范围，应换表示或限制输入，实际内存也必须算上。

**边界。** 一条中央走廊把网格隔开，右边检查点看起来曼哈顿距离更近却不可达，不能只比较坐标差。起点为目标时答案为零，合法无目标时遍历可达连通块后结束。若每格代价为正整数，使用 Dijkstra；如果只含零和一的边权，可考虑双端队列。

**变形。** 多源 BFS 可逆向从全部检查点一起扩散，求每格到最近点的距离。图若有方向，逆向搜索要遍历反向边。实际路由若频繁改变道路或障碍，需要重新算或选择动态维护方案，题目规模小可直接多跑一次。

## 练习 8　合并两个各自有序的回调流

**题目。** 两路回调分别按事件序号单调增加，允许重复序号。要求输出从小到大，序号相同时优先流 A，保留各流内部顺序。

**步骤。** 初始每路取一个候选，选较小候选输出，再从其原流取下一条。遇到序号相同时选择 A，直到 A 的同序号事件都输出。即使某路结束，剩余一路要继续读完。额外空间只需保存有限候选，时间线性。路数扩到 k 时把候选放入带来源排序规则的小根堆。

**生产追问。** 输入都来自持续无界的网络流，一路暂时没有新事件，无法知道未来序号是否小于另一边当前候选。可以等待该路推进到高水位，或放宽全局顺序并接受迟到处理。给出超时后的语义，是退回暂缺、发布部分结果还是延迟完整返回。

## 练习 9　一组任务的最早开始时间

**题目。** 某有向无环图中节点为任务，耗时非负，可无限并发，但要等全部前置完成。求每个任务最早完成时间。

**解法。** 按拓扑顺序处理。保存每个任务当前最早开始时间，初始为零。处理节点 u 时完成时间是最早开始加任务耗时，把每条边 u 到 v 的终点开始时间更新成现值和 u 完成时间的最大。所有前置已更新后 v 才会被出队，这个时刻得到的最大值就是其约束。复杂度 `O(V+E)`。

**反例。** A 耗时 8，B 耗时 3，两者都依赖于无前置的开始节点，C 同时依赖 A 和 B，耗时 2。C 最早结束为 10。把两个前置耗时相加会当作串行。如果任务不能并行无限执行，还需资源调度，其复杂度与目标另算。

**工程引申。** 关键路径可帮助定位任务完成时间高的阶段。实际慢可能来自排队和资源限制，静态计划只给理想下界。把实际开始结束时间与拓扑约束一同记录，才能区分依赖等待和资源排队。

## 练习 10　最少查询批次：二分答案

**题目。** 按输入顺序将一批行分成最多 d 个连续批次，行权重非负，要最小化最大批次权重。至少有一个元素，d 大于零。

**解法。** 最大单元素是下界，总重量是一个可行上界。给定容量 c，沿序尽量往当前批放，下一项超出才开启新批。这个贪心使用的批数最少，因为第一个批的可达最远位置已经最大，之后递归同理。容量越大所需批数不增，所以检查函数可以二分。总重量用 long。

**样本。** 权重 7、2、5、10、8，最多 2 批。容量 17 时，先放 7、2、5，第二批放 10 后无法再放 8，需要三批。容量 18 时，首批同样 14，第二批正好 18，答案 18。空批分配若无意义，可把“最多”解释为任意不超过给定数量的非空批。

**变更。** 允许打乱顺序后，此贪心已经不是该问题的判定函数。要求每批同样数量时，连续边界也会变化。不要在没确认顺序和批数的情况下只听“最小化最大值”就套二分。

## 练习 11　区分最长子序列和最长连续段

**题目。** 对整数列表找严格递增的最长子序列长度。若要求连续，扫描维护当前递增长度即可。对子序列，允许跳过元素，常用 `O(n log n)` 的尾值数组。

**推理。** 尾值数组第 i 个位置记录已处理前缀中长度为 i 加一的递增子序列能达到的最小尾值。对新值找到第一个大于等于它的位置，替换为新值，或追加在末尾。更小的尾值留给未来更多可扩展空间。数组每个位置代表各自长度的最优尾值，不保证合起来就是输入中的具体一条子序列。

**反例。** 3、5、6、2、4。尾值可能从 3、5、6 变到 2、5、6，再变到 2、4、6。后者的三个数在原输入中的相对顺序并不是该序列。只要长度仍为 3，若要输出序列则保存每个元素的前驱和尾索引。若题目允许非递减，二分找第一个严格大于新值的位置。

## 练习 12　练习怎么证明，不靠多跑几个样本

每题先拿一条循环或子问题不变量，写下进入、执行与退出。对哈希计数题，不变量是 Map 保存当前前缀之前的所有前缀频次。对拓扑排序，不变量是存储入度等于还未处理的前置边数。对单调队列，不变量包括候选均在窗口、值单调且被删项始终被更晚更大的候选支配。

在学习环境使用小规模穷举作为独立比较。子数组计数用双层循环直接求，区间合并用离散小值覆盖集合验证，最短路用小图的可达性和手推样本确认。随机用例增加覆盖，失败时保留种子和最小输入。题解和对照若共享同一个排序或过滤错误，比较通过也不能证明正确，因此独立性重要。
