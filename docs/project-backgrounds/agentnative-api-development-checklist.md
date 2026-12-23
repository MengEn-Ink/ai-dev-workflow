# AgentNative API 开发前检查清单

本文件是 `ai-dev-workflow` 的项目背景参考；规则路径相对 `agentnative-api` 仓库根，具体以目标仓库当前版本为准。

适用范围：`agentnative-api` 后端开发；`agentnative-web` 等前端/管理端仓库只复用通用部分。小改/文案至少做 1、3、6、10；普通功能 10 项全过；跨仓/契约/安全/DB 另加高风险专项。

## 10 项快检

- [ ] **1. 五行契约**：目标、复用结论、设计位置、改动边界、验证与停止。
- [ ] **2. 契约与生成物**：thrift 只追加 optional，不改语义、不复用字段号；SQL 审计字段和字段顺序正确；`make kx`、`make db`、`make mocks` 同步，生成物不手改。
- [ ] **3. 复用**：现有模块/扩展点 → 标准库/框架 → 已有依赖 → 新实现；不造第二套 `utils`、`common`、`manager` 或 `helper`。
- [ ] **4. 根因**：有最小复现、日志或失败测试；修复在规则 owner；先补回归测试。不用调用方特判、布尔开关、吞异常或平行路径掩盖问题；系统边界校验、用户明确要求的灰度、外部实现 Adapter 除外。
- [ ] **5. 变化点**：抽象有当前证据；非平凡方案至少比较“直接改现有模块”和“在变化点建立抽象”两条路径；小改内部判断。
- [ ] **6. 分层与 DI**：新增代码零违例，修改存量不恶化，存量违例不当模板；Service 不横向 import；Repository 接口在 `domain/<ctx>/repository`；新服务走 `Providers`。
- [ ] **7. 异步与并发**：使用 `agentnative-common controller` + `an_work_queue`；handler 幂等；状态更新带前置条件；新增/修改的 goroutine 有 `defer recover`。
- [ ] **8. 安全**：凭据不进代码、日志、响应；携带平台/用户凭据的请求固定受信 host；Gitee 仅 `gitee.com`，其他平台按各自受信 host 规则；恶意 host/remote 有回归测试。
- [ ] **9. 边界**：可选 `Top` 用 `topAccountID(req.GetTop())` + `util.CurrentAccountID(ctx)` 兜底；外部列表按平台上限全量分页并补跨页回归（Gitee 示例：`per_page=100`、300 文件截断、`/branches/{branch}`）；错误码正确、500 脱敏。
- [ ] **10. 验证与交付**：真实入口走通；数据库行为用 MySQL 8 + `mysqltest`；生成物零 diff；功能/修复 MR 每个 MR 一个 `changelog.d` fragment，docs/chore 按仓库要求不强制；共享表/IDL 写对端核对与上线顺序。

## 高风险专项

- [ ] **连接器/OAuth**：平台统一 OAuth、固定 host、不接受 Connector/环境变量/repo origin 覆盖；优先官方 CLI；恶意输入测试。
- [ ] **DB 迁移/事务**：真实 MySQL 8、事务 context 传递、生成 DAL、回滚和兼容窗口。
- [ ] **跨仓共享表/IDL**：核对 manager/ops 的 SQL/DAL 和读写语义；MR 写上线顺序。
- [ ] **异步任务**：workqueue 重放、重复消费、终态覆盖、租约/并发、goroutine recover。

## 权威来源

`agentnative-api/AGENTS.md`（工程对象、契约、生成物、SQL、DI、异步、错误、changelog、MR）、`REVIEW.md`（评审反例和分级）、`docs/develop/coding-standards.md` 第 8 节（分层/DI/DAL/事务/cronjob/超大文件）、`.codebase/merge_request_templates/Engineering-Contract.md`（MR 描述结构）。本清单不重复这些文档的细节。
