# 第三十四章　字节面经重点题 Java 手撕

先在白板写结构和不变量，再补代码。以下片段可以放进同一个 Java 类，节点类型使用本章的简化定义。继续练扩展的题面和出处见 [牛客面经对照](33-nowcoder-bytedance.md)。

## LC 3　最长无重复子串

遍历至右端前，窗口内没有重复。已经离开窗口的旧位置不会让左端退回。以下以 Java UTF-16 代码单元计数，与题目常用输入一致。若字符合同为 Unicode 码点，需要改用码点序列和对应的长度。

![滑动窗口手推：abba 的左边界只前进](../../../site/assets/flowcharts/algorithm-sliding-window.png)

[可编辑源文件](../../../site/assets/flowcharts/algorithm-sliding-window.excalidraw)

```java
static int longestWithoutRepeat(String text) {
    var last = new java.util.HashMap<Character, Integer>();
    int left = 0;
    int best = 0;
    for (int right = 0; right < text.length(); right++) {
        char current = text.charAt(right);
        Integer previous = last.put(current, right);
        if (previous != null) {
            left = Math.max(left, previous + 1);
        }
        best = Math.max(best, right - left + 1);
    }
    return best;
}
```

验算 `abba` 得 2，`pwwkew` 得 3，空串得 0。追问如果要返回首次出现的最长区间，可以只在长度严格超过最佳值时保存起点。固定小字符集可用数组减少哈希与装箱开销。 [力扣 LC 3](https://leetcode.cn/problems/longest-substring-without-repeating-characters/)

## LC 146　手写双链表和哈希映射

入口处定义好最靠近 head 的真实节点最新，最靠近 tail 的节点最旧。两个哨兵简化摘链，不占容量。以下示例使用整数键值，未命中返回 -1。题面若允许实际值为 -1，API 应另给缺失表示。

![容量为 2 的 LRU：命中 A 后，写入 C 淘汰 B](../../../site/assets/flowcharts/algorithm-lru.png)

[可编辑源文件](../../../site/assets/flowcharts/algorithm-lru.excalidraw)

```java
static final class IntLru {
    static final class Entry {
        final int key;
        int value;
        Entry prev;
        Entry next;

        Entry(int key, int value) {
            this.key = key;
            this.value = value;
        }
    }

    private final int capacity;
    private final java.util.Map<Integer, Entry> byKey = new java.util.HashMap<>();
    private final Entry head = new Entry(0, 0);
    private final Entry tail = new Entry(0, 0);

    IntLru(int capacity) {
        if (capacity < 0) throw new IllegalArgumentException("capacity");
        this.capacity = capacity;
        head.next = tail;
        tail.prev = head;
    }

    int get(int key) {
        Entry entry = byKey.get(key);
        if (entry == null) return -1;
        unlink(entry);
        pushFront(entry);
        return entry.value;
    }

    void put(int key, int value) {
        Entry entry = byKey.get(key);
        if (entry != null) {
            entry.value = value;
            unlink(entry);
        } else {
            entry = new Entry(key, value);
            byKey.put(key, entry);
        }
        pushFront(entry);
        if (byKey.size() > capacity) {
            Entry oldest = tail.prev;
            unlink(oldest);
            byKey.remove(oldest.key);
        }
    }

    private void unlink(Entry entry) {
        entry.prev.next = entry.next;
        entry.next.prev = entry.prev;
    }

    private void pushFront(Entry entry) {
        entry.prev = head;
        entry.next = head.next;
        head.next.prev = entry;
        head.next = entry;
    }
}
```

容量 2 的顺序用 put A、put B、get A、put C，预期 B 被淘汰。重复更新 A 不增加容量。容量为 0 时每次新写立即淘汰。线程安全版需要把映射与链表视为同一组状态，get 也会改链表。 [力扣 LC 146](https://leetcode.cn/problems/lru-cache/)

## LC 25　链表每 K 个反转

假设 k 大于等于 1。小组反转前先验证能找到组尾，剩余节点数量不够时直接保留。让反转的初始后继指向下一组，就能在一轮反转中接好组后的部分。

![链表每两个一组反转，最后一个节点保留原位](../../../site/assets/flowcharts/algorithm-k-group-reversal.png)

[可编辑源文件](../../../site/assets/flowcharts/algorithm-k-group-reversal.excalidraw)

```java
static final class Link {
    final int value;
    Link next;

    Link(int value, Link next) {
        this.value = value;
        this.next = next;
    }
}

static Link reverseKGroup(Link head, int k) {
    Link sentinel = new Link(0, head);
    Link before = sentinel;
    while (true) {
        Link end = before;
        for (int i = 0; i < k && end != null; i++) {
            end = end.next;
        }
        if (end == null) return sentinel.next;
        Link first = before.next;
        Link after = end.next;
        Link previous = after;
        Link current = first;
        while (current != after) {
            Link next = current.next;
            current.next = previous;
            previous = current;
            current = next;
        }
        before.next = end;
        before = first;
    }
}
```

`1,2,3,4,5` 按三组应得到 `3,2,1,4,5`。k 等于 1 时保留原序。长度比 k 小时不能偷偷翻转尾巴。每个节点仅参与常数次探测和更新，总时间 `O(n)`，额外空间 `O(1)`。 [力扣 LC 25](https://leetcode.cn/problems/reverse-nodes-in-k-group/)

## LC 42　接雨水的双指针实现

从左右向中间缩。每轮先计入两侧当前高度。较低最高边对应的一侧有一条已知足够高的另一边，因此水面已经确定，可以立即结算。

```java
static int trappedWater(int[] heights) {
    int left = 0;
    int right = heights.length - 1;
    int leftMax = 0;
    int rightMax = 0;
    int volume = 0;
    while (left <= right) {
        leftMax = Math.max(leftMax, heights[left]);
        rightMax = Math.max(rightMax, heights[right]);
        if (leftMax <= rightMax) {
            volume += leftMax - heights[left++];
        } else {
            volume += rightMax - heights[right--];
        }
    }
    return volume;
}
```

`[4,2,0,3,2,5]` 得 9，单调递增柱得 0。峰值很大且总水量可能越过 int 的一般输入应改用 long。若面试官指定单调栈，说明相邻槽底结算的是两个边界之间的一层高度差。 [力扣 LC 42](https://leetcode.cn/problems/trapping-rain-water/)

## LC 105　由前序和中序重建树

题设值互不重复，两组遍历一致。递归同时传前序起点、中序起点及子树大小。定位根的中序位置就能得出左树大小。把下标写成具体参数，便于面试时核对左树和右树的范围。

```java
static final class Tree {
    final int value;
    Tree left;
    Tree right;

    Tree(int value) {
        this.value = value;
    }
}

static Tree treeFromTraversals(int[] preorder, int[] inorder) {
    var inPosition = new java.util.HashMap<Integer, Integer>();
    for (int i = 0; i < inorder.length; i++) {
        inPosition.put(inorder[i], i);
    }
    return buildSubtree(preorder, inPosition, 0, 0, preorder.length);
}

static Tree buildSubtree(
        int[] preorder, java.util.Map<Integer, Integer> inPosition,
        int preStart, int inStart, int length) {
    if (length == 0) return null;
    Tree root = new Tree(preorder[preStart]);
    int split = inPosition.get(root.value);
    int leftSize = split - inStart;
    root.left = buildSubtree(preorder, inPosition, preStart + 1, inStart, leftSize);
    root.right = buildSubtree(preorder, inPosition, preStart + 1 + leftSize,
        split + 1, length - 1 - leftSize);
    return root;
}
```

用前序 `[3,9,20,15,7]` 和中序 `[9,3,15,20,7]` 检查两层。左树为空时，右树前序应从根后第一个位置开始。树退化时递归深度可到 n，超深输入考虑迭代。 [力扣 LC 105](https://leetcode.cn/problems/construct-binary-tree-from-preorder-and-inorder-traversal/)

## LC 155　最小栈

每个元素存它压入时的栈整体最小值，重复最小值会随着各元素一起生存和弹出。以下沿用题目保证查询和弹出时栈非空的合同。

```java
static final class MinStack {
    private record Entry(int value, int minimum) {}

    private final java.util.ArrayDeque<Entry> entries = new java.util.ArrayDeque<>();

    void push(int value) {
        int minimum = entries.isEmpty() ? value : Math.min(value, getMin());
        entries.push(new Entry(value, minimum));
    }

    void pop() {
        entries.pop();
    }

    int top() {
        return entries.element().value();
    }

    int getMin() {
        return entries.element().minimum();
    }
}
```

依次放入 2、1、1，弹一个 1 后最小仍为 1。再次弹出后回到 2。算术差分压缩方法要注意溢出，现场用这一版更容易解释。 [力扣 LC 155](https://leetcode.cn/problems/min-stack/)

## LC 15　三数之和

先排序。固定 i 后只保留 i 后面的范围，左右端的移动由和的符号决定。使用 long 保存三个整数的和，支持比原题更广的取值。这里会重新排列输入，若要求保留输入先拷贝。

```java
static java.util.List<java.util.List<Integer>> zeroTriples(int[] values) {
    java.util.Arrays.sort(values);
    var result = new java.util.ArrayList<java.util.List<Integer>>();
    for (int i = 0; i + 2 < values.length && values[i] <= 0; i++) {
        if (i > 0 && values[i] == values[i - 1]) continue;
        int left = i + 1;
        int right = values.length - 1;
        while (left < right) {
            long sum = (long) values[i] + values[left] + values[right];
            if (sum < 0) {
                left++;
            } else if (sum > 0) {
                right--;
            } else {
                result.add(java.util.List.of(values[i], values[left], values[right]));
                int usedLeft = values[left];
                int usedRight = values[right];
                while (left < right && values[left] == usedLeft) left++;
                while (left < right && values[right] == usedRight) right--;
            }
        }
    }
    return result;
}
```

全零时只有一组。输入 `[-1,0,1,2,-1,-4]` 应得到两组。追问不同任务若数值相同但身份不同，必须先把去重口径改成题目要的结果，不能复用按值跳过的逻辑。 [力扣 LC 15](https://leetcode.cn/problems/3sum/)

## LC 79 变形　允许重复走格

这一版采用面经里的复用条件，一个格子能在同一条路径使用多次。状态收窄到格子和词下标。从词尾向前滚动，当前格字符匹配且相邻一格可完成下一层时就可行。假设棋盘非空且规则，采用四向邻接。

```java
static boolean wordWithReuse(char[][] board, String word) {
    if (word.isEmpty()) return true;
    int rows = board.length;
    int cols = board[0].length;
    boolean[][] next = new boolean[rows][cols];
    boolean[][] current = new boolean[rows][cols];
    for (int pos = word.length() - 1; pos >= 0; pos--) {
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                current[r][c] = board[r][c] == word.charAt(pos) &&
                    (pos == word.length() - 1 ||
                     (r > 0 && next[r - 1][c]) ||
                     (r + 1 < rows && next[r + 1][c]) ||
                     (c > 0 && next[r][c - 1]) ||
                     (c + 1 < cols && next[r][c + 1]));
            }
        }
        boolean[][] swap = next;
        next = current;
        current = swap;
    }
    for (boolean[] row : next) {
        for (boolean value : row) {
            if (value) return true;
        }
    }
    return false;
}
```

棋盘只有一行 AB 时，ABA 可以通过。AA 在四向邻接且没有自环时不通过。禁止复用的原题不能使用这个状态，应回到带路径标记的 DFS。 [力扣 LC 79](https://leetcode.cn/problems/word-search/) · [牛客变题来源](https://www.nowcoder.com/feed/main/detail/a3711bc9e3484103af2aaf130e3a6364)

## LC 207　课程表与两轮调度

第 13 章的 `taskOrder` 已给出拓扑排序代码。力扣先修关系的含义是后一个课程先修，因此输入 `[course, prerequisite]` 应加边 `prerequisite -> course`。如果只判断有无环，边全部反向仍保留环，所以单靠布尔返回可能没发现读反。把题目改成返回可运行顺序，再用 0 先于 1 的小例子验证才看得出方向错误。

![拓扑排序：用菱形依赖解释入度和队列](../../../site/assets/flowcharts/algorithm-topological-order.png)

[可编辑源文件](../../../site/assets/flowcharts/algorithm-topological-order.excalidraw)

再追问实际执行。静态拓扑顺序只证明可以执行，真实调度应在上游业务提交成功后才释放后继，消息重复也不可多减入度。使用一张菱形依赖图，两个前置只有一个成功时，汇合节点仍不能运行。 [算法实战](13-algorithm-lab.md) · [力扣 LC 207](https://leetcode.cn/problems/course-schedule/)
