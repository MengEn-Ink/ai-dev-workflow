# Agent 面试考点

按 [A 面四维](../agent-dev-evaluation-a-side.md)复习：先练项目与贡献，再练 Agent 工程、评测与 E2E，最后回查编程基本功。

## contribution | 两分钟介绍 DeliveryAI，怎样讲清自己的贡献？

**答题要点：** 先交代平台要解决什么，再讲自己负责的评测优化接口、工作流集成及参与的 E2E 建设。挑一个决策讲触发条件、替代方案和验证。协作接口、已实现能力、按环境验收的结果分开讲。

**项目演练：** [评测后端](review-resume.md#deliveryai-eval) · [E2E 门禁](review-resume.md#deliveryai-e2e)。

## workflow | 什么时候用 Agent，什么时候用固定 Workflow？

**答题要点：** 可预测、可审计的流程用固定步骤；信息不足、要根据工具回传调整路径时，把判断交给 Agent。常见组合是 Workflow 管状态、权限和证据，Agent 在授权节点内行动。举一个必须由人确认的步骤解释原因。

**继续读：** [编排与多 Agent](../../book/part-04-orchestration.md) · [个人 AI 工作流](review-resume.md#ai-workflow)。

## context | 上下文塞不下时，怎么保证 Agent 还能接着工作？

**答题要点：** 保留用户硬约束、当前状态和引用证据；历史过程做摘要，原始资料按需检索。恢复时回读任务标识、输入版本和最后已验证结果。压缩后用同一任务检查有无漏规则、重复动作和找不到来源。

**继续读：** [上下文、记忆与检索](../../book/part-02-context.md)。

## harness | 工具调用失败、超时或重复执行，Harness 怎么兜住？

**答题要点：** 在调用边界检查参数和权限，限定时间、步数与资源；超时后有副作用的写操作先确认结果，再按幂等键恢复。工具返回是数据，不能改写系统规则。能回放任务状态和工具证据，才能定位失败。

**继续读：** [运行时与 Harness](../../book/part-03-runtime.md) · [执行链路](../../architecture/deliveryai-architecture.md)。

## evaluation | 怎么证明优化后的 Agent 更好，而不是只挑了好看的样本？

**答题要点：** 冻结输入和固定回归集，用同一环境、指标和评分器比较基线与候选；把终态、关键副作用、成本和时延分开看。用人工标注样本校准 Judge，分桶检查退化，保留失败样本和对照证据。

**继续读：** [44 道评测问答](../evaluation-qa.md) · [DeliveryAI 评测后端](review-resume.md#deliveryai-eval)。

## e2e | 什么证据才能说明 Agent E2E 通过？BLOCKED 怎么判？

**答题要点：** 确认请求命中候选版本，验证业务终态、实际副作用以及异步结果稳定。环境或前置条件没满足记 BLOCKED；缺证据或旧证据不能算 PASS，也不能直接认定是产品缺陷。

**继续读：** [61 道 E2E 问答](../e2e-qa.md) · [DeliveryAI E2E 门禁](review-resume.md#deliveryai-e2e)。

## backend | 怎样避免两个请求同时启动同一个优化任务？

**答题要点：** 用条件更新做状态抢占，只允许符合前态的请求推进；需要请求级幂等时记录操作与幂等键。结合唯一约束、事务边界和回读结果，区分重复请求与真正的状态冲突。

**继续读：** [Java 高频：MySQL 与锁](review-java.md#mysql) · [DeliveryAI 状态与并发案例](review-resume.md#deliveryai-state)。
