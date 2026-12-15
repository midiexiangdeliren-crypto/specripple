# Feature Specification: 行业资讯同步持久任务化（durable-news）

**Feature Branch**: `001-durable-news`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "把行业资讯同步从 API 进程迁到独立 Compose Worker。同步任务进入 PostgreSQL 持久队列，Worker 重启后继续消费，多副本不重复处理，已有资讯与旧读接口保持可用。首页资讯区显示同步状态和最近成功时间；状态查询失败时仍展示已读到的资讯。"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 同步任务持久化入队与领取 (Priority: P1)

运维把同步逻辑部署为独立 Worker。每天（北京时间）的同步任务写入持久队列，按租户与业务日期去重；Worker 领取任务时获得租约，同一时刻只有一个副本处理同一任务；Worker 重启后能继续消费未完成任务。

**Why this priority**: 持久队列是整个特性的地基，没有它就没有"可重启、可多副本"的保障。

**Independent Test**: 在本地替身数据库上调用入队/领取/结算函数，即可验证去重、租约互斥、重试与终止失败，无需真实 RSS 源。

**Acceptance Scenarios**:

1. **Given** 当天该租户还没有任务，**When** 首次入队，**Then** 返回新的任务 ID，再次入队同一天任务返回同一任务 ID（不重复）。
2. **Given** 队列中存在待处理任务，**When** Worker 领取，**Then** 返回包含任务 ID 与租约令牌的字典；第二个副本同时领取返回 None。
3. **Given** 任务执行成功后结算，**When** 用当前租约令牌结算成功，**Then** 结算返回 True，任务标记成功。
4. **Given** 一个旧租约在租约过期后被新租约取代，**When** 用旧租约令牌结算，**Then** 结算返回 False，新租约状态不受影响。
5. **Given** 任务因失败可重试，**When** 失败后 15 分钟重新领取，**Then** 可再次获得任务；同一任务最多领取 3 次，租约第三次到期后任务进入终止失败。
6. **Given** Worker 进程重启，**When** 重新启动消费循环，**Then** 未完成的任务（含租约过期任务）能被再次领取，不需要人工干预。

---

### User Story 2 - Worker 迁出 API 进程并独立部署 (Priority: P1)

行业资讯同步不再挂在 API 进程的启动循环里，而是由 docker-compose 中独立的服务运行；API 进程启动后不再执行每日同步抓取。

**Why this priority**: 迁出是本次重构的直接目的，API 进程的稳定性取决于它。

**Independent Test**: 检查部署编排文件中存在独立的资讯同步 Worker 服务，并检查 API 启动代码不再启动每日同步循环。

**Acceptance Scenarios**:

1. **Given** 部署编排定义，**When** 启动整套服务，**Then** 编排中存在独立的行业资讯 Worker 服务（`industry-news-worker`），API 服务本身不运行每日同步循环。
2. **Given** Worker 每轮执行，**When** 领取事务提交后再执行现有 RSS 同步流程，**Then** 同步依据实际结果结算成功或失败，耗时的同步不会因跨越租约导致两个 Worker 并行抓取。

---

### User Story 3 - 首页同步状态与降级展示 (Priority: P2)

用户打开首页资讯区时能看到当天同步状态（`idle`/`queued`/`running`/`succeeded`/`failed`）和最近成功时间；即使当天更新失败，旧的最近成功时间仍可查询；状态查询失败时，已读到的资讯照常展示，轮播、列表与详情契约保持原样。

**Why this priority**: 状态展示建立在队列之上，是可观测性增量，不影响核心同步。

**Independent Test**: 用本地替身会话配合 HTTP 客户端请求状态接口，验证 envelope、状态取值、租户隔离与降级行为。

**Acceptance Scenarios**:

1. **Given** 租户当天没有任何任务，**When** 查询同步状态，**Then** 返回 `state` 为 `idle`，`lastSucceededAt` 为 null。
2. **Given** 任务已入队/已被领取/已成功/已失败，**When** 查询同步状态，**Then** `state` 分别为 `queued`/`running`/`succeeded`/`failed`。
3. **Given** 历史上某次同步成功、当天失败，**When** 查询同步状态，**Then** `lastSucceededAt` 仍返回旧的 UTC 时间字符串。
4. **Given** 另一租户的任务记录，**When** 当前租户查询状态，**Then** 只返回当前租户数据。
5. **Given** 状态查询内部失败，**When** 用户访问资讯列表/详情，**Then** 已读到的资讯照常返回，接口契约不变。

---

### Edge Cases

- 同一任务第三次租约到期（而非显式失败）后，任务必须进入终止失败，不能无限重领。
- 状态接口在无任何记录的租户上必须返回 `idle`，不能报错。
- 结算时传入的租约令牌与当前租约不一致时，不能覆盖新租约的状态。
- 队列迁移必须保留现有资讯表，支持升级和降级（迁移可回滚）。

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: 系统 MUST 提供持久任务队列表 `aip_content.industry_news_jobs`，由数据库迁移建立，保留现有资讯表，迁移支持升级与降级。
- **FR-002**: 任务 MUST 按租户与北京时间的业务日期去重：同一租户同一天只有一个当日任务。
- **FR-003**: 系统 MUST 提供异步任务服务函数 `enqueue_daily_job(db, tenant_id, now)`、`claim_job(db, tenant_id, now)`、`finish_job(db, job_id, lease_token, now, *, success)`、`get_sync_status(db, tenant_id)`；前三个由调用方提交事务。
- **FR-004**: 入队 MUST 返回字符串任务 ID；领取 MUST 返回带字符串 `job_id` 与 `lease_token` 的字典，无可领任务返回 None；结算成功返回 True，旧租约或已结束任务返回 False。
- **FR-005**: 首次启动且当天无任务时 MUST 立即入队；北京时间 08:00 时 MUST 确保当天任务已入队。
- **FR-006**: 失败后 15 分钟可重试，同一任务最多 3 次领取；租约 5 分钟，过期任务可重新领取；第三次租约到期后任务进入终止失败。
- **FR-007**: 旧租约结算 MUST NOT 覆盖新租约状态。
- **FR-008**: Worker 每轮 MUST 先提交领取事务，再执行现有 RSS 同步流程，最后依据实际结果结算；耗时同步不得因跨越租约导致两个 Worker 并行抓取。
- **FR-009**: 行业资讯同步 MUST 从 API 进程迁出，由独立 Compose Worker 服务运行。
- **FR-010**: `GET /api/v1/content/industry-news/sync-status` MUST 在 envelope 的 `data` 中返回 `state`（`idle`/`queued`/`running`/`succeeded`/`failed`）与 `lastSucceededAt`（UTC 时间字符串或 null），只返回当前租户数据。
- **FR-011**: 状态查询失败时系统 MUST 仍展示已读到的资讯；轮播、列表与详情契约保持原样。

### Key Entities

- **行业资讯任务（industry_news_jobs）**：代表某租户某业务日期的一次同步任务；属性包括租户、业务日期、状态（待处理/运行中/成功/失败/终止失败）、领取次数、当前租约令牌、租约到期时间、最近成功时间。
- **行业资讯文章（既有实体）**：保持现有结构不变，仅被 Worker 写入。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Worker 重启后无需人工干预即可继续消费未完成任务（验收用例覆盖重启续消费）。
- **SC-002**: 两个 Worker 副本并发领取同一任务时，恰好只有一个副本获得租约（验收用例覆盖互斥领取）。
- **SC-003**: 同一租户同一天重复入队不产生重复任务（验收用例覆盖业务日期去重）。
- **SC-004**: 用户在任何时刻都能通过状态接口获得五种状态之一与最近成功时间；资讯列表/详情在状态查询失败时仍正常返回。

## Assumptions

- 沿用项目现有的租户设置与数据库配置（默认租户、现有会话工厂）。
- 队列服务模块命名为 `app.services.industry_news_jobs`，Worker 单轮循环提供可观察入口 `run_worker_cycle(session_factory, tenant_id, now)`，便于验收测试。
- Compose Worker 服务命名为 `industry-news-worker`。
- 测试全程使用本地替身（内存 SQLite、ASGI 传输、monkeypatch），不访问真实 RSS 源、真实 PostgreSQL 或其他外部服务。
- 迁移降级仅要求能回滚到迁移前状态（删除队列表、恢复原逻辑），不要求保留队列历史数据。
