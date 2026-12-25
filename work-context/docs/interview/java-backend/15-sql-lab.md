# 第十五章　SQL 手写实战：一份数据做十道题

这些 SQL 针对 MySQL 8.0+。在自有临时数据库中执行。先看表的粒度，每条任务一行，一个账号只能通过租户与账号 ID 的组合唯一确定。练习为了易读用整数代号。日期字段样本按上海业务日理解，生产使用 TIMESTAMP 或实际 UTC 时间时需相应转换区间。

## 样本表和输入

```sql
CREATE TABLE lab_user (
    tenant_id INT NOT NULL,
    user_id INT NOT NULL,
    display_name VARCHAR(60) NOT NULL,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE lab_task (
    id INT PRIMARY KEY,
    tenant_id INT NOT NULL,
    user_id INT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at DATETIME NOT NULL,
    finished_at DATETIME NULL,
    bytes_out BIGINT NULL,
    KEY task_list (tenant_id, created_at, id),
    KEY task_owner (tenant_id, user_id, status)
);

INSERT INTO lab_user VALUES
    (1, 10, 'A'), (1, 11, 'B'), (1, 12, 'C'), (2, 10, 'D');

INSERT INTO lab_task VALUES
    (101, 1, 10, 'SUCCEEDED', '2025-01-01 09:00:00', '2025-01-01 09:01:00', 120),
    (102, 1, 10, 'FAILED',    '2025-01-01 09:00:00', '2025-01-01 09:03:00', NULL),
    (103, 1, 11, 'SUCCEEDED', '2025-01-02 10:00:00', '2025-01-02 10:01:00', 500),
    (104, 1, 10, 'SUCCEEDED', '2025-01-02 11:00:00', '2025-01-03 00:01:00', 300),
    (105, 1, 11, 'QUEUED',    '2025-01-03 08:00:00', NULL, NULL),
    (106, 1, 11, 'SUCCEEDED', '2025-01-03 08:00:00', '2025-01-03 08:03:00', 650),
    (201, 2, 10, 'SUCCEEDED', '2025-01-02 10:00:00', '2025-01-02 10:02:00', 700);
```

先算几个锚点：租户 1 有六条任务、四条成功、三名账号；租户 2 有一条成功。任务 101 与 102、105 与 106 各自创建时间相同。104 创建和完成在不同日。完全未提交任务的账号是 C。后面多个问题都用这些有意保留的边界。

## 1　所有账号的成功次数，含零

```sql
SELECT u.user_id, u.display_name, COUNT(t.id) AS done
FROM lab_user AS u
LEFT JOIN lab_task AS t
  ON t.tenant_id = u.tenant_id AND t.user_id = u.user_id
 AND t.status = 'SUCCEEDED'
WHERE u.tenant_id = 1
GROUP BY u.user_id, u.display_name
ORDER BY u.user_id;
```

预期 A 为 2、B 为 2、C 为 0。把条件移到 WHERE 后 C 消失，意味着不再满足题面。把 `COUNT(t.id)` 换成 `COUNT(*)` 后，C 虽保留却计成 1。若去掉连接里的租户条件，D 的任务会算给 A。这个样本同时验证三处不同错误，能够直接用于接口测试降低数据串租风险。

**追问。** 如果要带成功数据体量，SUM 在没有有效值时会返回 NULL。产品要求零时可 COALESCE 到 0。如果 NULL 表示产物信息未收集而非零字节，先保留缺失语义或另给缺失条数。数据库结果要能区分无任务、无成功与当前成功但大小未知。

## 2　每个租户最近两条任务

```sql
WITH ranked AS (
    SELECT id, tenant_id, created_at,
           ROW_NUMBER() OVER (
             PARTITION BY tenant_id ORDER BY created_at DESC, id DESC
           ) AS rank_in_tenant
    FROM lab_task
)
SELECT tenant_id, id, rank_in_tenant
FROM ranked
WHERE rank_in_tenant <= 2
ORDER BY tenant_id, rank_in_tenant;
```

租户 1 得到 106、105，租户 2 得到 201。把“至多两条”改为“最新两个不同时间点的全部任务”时，应考虑 DENSE_RANK，让时间相同的两条共享排序位置。窗口的 ORDER BY 若把 ID 也算进名次，会破坏这一要求。最终输出仍可以按 ID 决定显示顺序。

**工程追问。** 只有一个租户时直接用有索引的 order by 和 limit。几万个租户都要 top 2 时，总扫描和窗口排序成本需要评估。可在读量大且可接受更新延迟的场景维护每组汇总，或批量计算。用同一输出规格比较成本，确保不同实现的并列规则相同。

## 3　同时间戳的游标分页

第一页对租户 1 按时间与 ID 倒序取三条，得到 106、105、104，末游标为一月二日十一点和 104。下一页条件如下。

```sql
SELECT id, created_at
FROM lab_task
WHERE tenant_id = 1
  AND (created_at < '2025-01-02 11:00:00'
       OR (created_at = '2025-01-02 11:00:00' AND id < 104))
ORDER BY created_at DESC, id DESC
LIMIT 3;
```

预期 103、102、101。把第一页长度改为 1，末条是 106。此时如果用时间严格小于，一月三日八点的 105 会漏掉，复合游标能保留它。调用方传入旧的过滤条件或另一个租户的游标时，应按协议拒绝或验证后重启分页。测试需记录分页结果之间交集为空、并集在固定输入上等于完整列表。

**追加设计。** 并发插入新任务，高于首游标的行通常不会出现在随后页。排序字段若允许改变，某行可跨越边界导致漏读或重复。导出用稳定高水位或固定快照，列表可以对这种变化提供较弱承诺。

## 4　找出没有任何任务的账号

```sql
SELECT u.user_id
FROM lab_user AS u
WHERE u.tenant_id = 1
  AND NOT EXISTS (
    SELECT 1
    FROM lab_task AS t
    WHERE t.tenant_id = u.tenant_id AND t.user_id = u.user_id
  )
ORDER BY u.user_id;
```

预期只有 12。如果改为没有成功，增加子查询状态条件。在构造样本时可补一位只有失败任务的用户，观察问题的两种定义给出不同结果。LEFT JOIN 后检查任务主键 NULL 也能表达无匹配，但要保持连接语义。若检查的是业务允许为空的属性，匹配了却为空的情况会被误判为无任务。

**追问。** 两种查询都可能被优化成相近路径。给出你能从当前计划观测到的事实即可。不要说“子查询总是逐行慢”，相关子查询有多种优化可能。数据边界越清楚，越容易解释选哪个写法维护起来顺手。

## 5　同一批提交任务的成功率

问题要求按任务创建业务日计数，不按完成日。样本约定待处理任务也在分母。分子是截至读取时间已经成功的同一批任务。

```sql
SELECT DATE(created_at) AS created_day,
       COUNT(*) AS submitted,
       SUM(CASE WHEN status = 'SUCCEEDED' THEN 1 ELSE 0 END) AS succeeded,
       SUM(CASE WHEN status = 'SUCCEEDED' THEN 1 ELSE 0 END) / COUNT(*) AS rate
FROM lab_task
WHERE tenant_id = 1
  AND created_at >= '2025-01-01'
  AND created_at <  '2025-01-04'
GROUP BY DATE(created_at)
ORDER BY created_day;
```

三天依次是 1/2、2/2、1/2。任务 104 完成在第三天，但分子归到第二天，因为它在这一天提交。分区或保留时长根据创建时间限定，SELECT 中的日期归并和 WHERE 的范围作用不同。有些报表会排除仍进行中的任务，那是另一种指标，分母与名称都需要改。

**追问。** 想还原“昨日零点看见的成功率”，仅看任务表当前状态不足。要有带时间的状态事件、快照，或者确定完成标准能由 finished_at 判断且状态无事后修正。回答数据回溯时同时讲现值和当时值。

## 6　生成包含空日期的每日完成量

真实服务可用日历表，教学用递归 CTE 生成一月一日到四日。先按完成日聚合，保证每个结果日最多一行，再连接日历填零。

```sql
WITH RECURSIVE days AS (
    SELECT CAST('2025-01-01' AS DATE) AS day_value
    UNION ALL
    SELECT day_value + INTERVAL 1 DAY
    FROM days
    WHERE day_value < '2025-01-04'
), daily AS (
    SELECT DATE(finished_at) AS day_value, COUNT(*) AS done
    FROM lab_task
    WHERE tenant_id = 1 AND status = 'SUCCEEDED'
      AND finished_at >= '2025-01-01' AND finished_at < '2025-01-05'
    GROUP BY DATE(finished_at)
)
SELECT d.day_value, COALESCE(a.done, 0) AS done
FROM days AS d
LEFT JOIN daily AS a ON a.day_value = d.day_value
ORDER BY d.day_value;
```

预期 1、1、2、0。对多个租户各输出一排日期时，可以先得到合法租户集合，和日历形成需要的组合，再连汇总表。租户数乘日期数决定基础行数，不要无界展开。若展示按当地日期，需解释历史时区以及夏令时的相邻日界线。

## 7　按日累计和滑动平均

可将上一题最后 SELECT 的零填充结果放进一层 CTE，在其上对 `day_value` 使用按行的未界前驱到当前行的窗口 SUM。四天累计为 1、2、4、4。若要三日滑动平均，使用两行前到当前行的窗口。先有完整日历，三行才能对应最近三个日历日。

**样例。** 第四天三日窗口取二号的一、三号的二、四号的零，平均为一。省掉四号空行，结果会完全不显示四号；保留时间轴但用平均忽略 NULL，又会把 1 和 2 的平均算成 1.5。零与缺失需要由报告约定区分。

**追问。** 第一天只有一条有效历史，要除以一还是三？如果产品要完整三天才展示，增加窗口计数门槛。若缺日视零并希望固定三天，可从更早的日历开始计算，再在最后筛所需日期。窗口计算顺序会影响能看到的前史。

## 8　找跨日完成的任务以及耗时

```sql
SELECT id, TIMESTAMPDIFF(SECOND, created_at, finished_at) AS elapsed_seconds
FROM lab_task
WHERE tenant_id = 1 AND status = 'SUCCEEDED'
  AND finished_at >= DATE(created_at) + INTERVAL 1 DAY
ORDER BY id;
```

期望得到任务 104，创建于二号十一点，三号零点一分完成，耗时 46860 秒。这里跨日属于比较两列关系，普通的单列范围不一定能优化到理想路径。若高频查询可考虑在写入时保存明确业务日或派生索引，但确认口径真的稳定。延迟说明用秒、毫秒还是业务分钟。

**追问。** 报警是“超过 24 小时”还是“隔了一个自然日”？104 已跨日但未满 24 小时。夏令时或别的时区还能构造更多差别。先让用户用例决定题目，SQL 再表达精确口径。

## 9　用 explain 说清一次范围查询

运行 `EXPLAIN` 查看租户 1 的日期列表查询。这个样本表只有七行，优化器可能选择全表扫描，即便 `task_list` 可用。先解释小表模型，再用接近实际数据规模的生成样本比较排序、扫描和覆盖。不要给此样本硬背固定 type。

**读法。** 如果索引用 `task_list`，tenant_id 定位前缀，created_at 划出时间区间，id 在相同时间下确定顺序。选择 status 时可能回表。若只读 id 与时间，可能由索引给足列。跟踪实际方案是否有额外排序、每个阶段行数和回表逻辑。

**反例。** 把租户过滤去掉，索引按租户先分段，不再天然提供全局时间顺序。加简单 LIMIT 并不能让不合适的前缀自动变成全局索引。为全局运营查询单独评估时间索引，明确频次是否值得写成本。

## 10　识别一个重复 JOIN 的根因

假设新增 `lab_login` 表，每行是一个账号的一次登录，A 有两条、B 三条、C 一条。直接把用户、任务和登录三表连接后统计成功次数，A 的两条成功与两条登录配对变四，B 的两条成功与三条登录配对变六。

**改法。** 分别按租户、账号聚合任务和登录统计，再与账号表连接。业务需要判断活跃账号时用 EXISTS 判断是否至少一次登录，保留用户粒度。COUNT DISTINCT 也可能在单指标上修正确认过的重复，但连接后先乘大仍有性能负担，其他如 SUM 文件字节还会错。

**验收。** 两个指标先各自单表算，再比较汇总输出。增加一名没有登录但有任务的账号，确认当规则要求全部账号时仍保留。可以用只有一边连接的对照确定哪些结果属于合法一对多。面试收尾先报每个表粒度，再说变更为什么保住统计口径。
