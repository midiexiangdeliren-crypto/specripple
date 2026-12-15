# Tasks: 行业资讯同步持久任务化（durable-news）

**Input**: Design documents from `/specs/001-durable-news/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/sync-status.md, quickstart.md

**Tests**: 本特性明确要求测试优先（TDD）。本阶段（当前会话）只交付验收测试文件 `backend/tests/test_durable_news_acceptance.py`；实现类任务留待后续会话执行。

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Web app（backend only）: `backend/app/`, `backend/tests/`
- 编排：仓库根 `docker-compose.yml`

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 确认规格工件就绪：spec.md、plan.md、research.md、data-model.md、contracts/sync-status.md、quickstart.md 位于 specs/001-durable-news/
- [ ] T002 [P] 确认 `.specify/extensions.yml` 不存在、`.specify/memory/constitution.md` 不存在，钩子全部跳过（已确认，无操作）

---

## Phase 2: Foundational (Blocking Prerequisites)

- [ ] T003 [P] 创建迁移 `backend/alembic/versions/0087_industry_news_jobs.py`：建立 `aip_content.industry_news_jobs`（字段见 data-model.md），`downgrade` 删除该表并保留 `content_industry_article`
- [ ] T004 [P] 创建模型与队列服务模块 `backend/app/services/industry_news_jobs.py`：`enqueue_daily_job(db, tenant_id, now)`、`claim_job(db, tenant_id, now)`、`finish_job(db, job_id, lease_token, now, *, success)`、`get_sync_status(db, tenant_id)`、`run_worker_cycle(session_factory, tenant_id, now)`，语义见 data-model.md（依赖 T003 的表定义）

**Checkpoint**: 队列表与队列函数可用，用户故事可以开始

---

## Phase 3: User Story 1 - 同步任务持久化入队与领取 (Priority: P1) 🎯 MVP

**Goal**: 持久队列的去重、互斥领取、租约、重试与终止失败语义可用

**Independent Test**: 内存 SQLite 上直接调用队列函数（quickstart 测试 2–5）

### Tests for User Story 1 (TDD - 写于实现之前) ⚠️

- [x] T005 [P] [US1] 在 backend/tests/test_durable_news_acceptance.py 编写 `test_enqueue_daily_job_dedupes_by_tenant_and_business_date`、`test_claim_job_is_exclusive_and_returns_lease_token`、`test_finish_job_settles_success_and_rejects_stale_lease`、`test_failed_job_retries_then_reaches_terminal_failure`（已完成，当前失败属预期）

### Implementation for User Story 1

- [ ] T006 [US1] 按 data-model.md 状态迁移实现 `enqueue_daily_job` / `claim_job` / `finish_job`（对应 T004 的函数体；依赖 T003、T004）
- [ ] T007 [US1] 实现"失败 15 分钟重试、最多 3 次领取、第三次租约到期终止失败"的重试规则（依赖 T006）

**Checkpoint**: quickstart 测试 2–5 通过

---

## Phase 4: User Story 2 - Worker 迁出 API 进程并独立部署 (Priority: P1)

**Goal**: 同步由独立 Compose Worker 消费队列，API 进程不再执行每日同步

**Independent Test**: 文件级断言 compose 服务与 main.py；本地替身运行 `run_worker_cycle`（quickstart 测试 1、6）

### Tests for User Story 2 (TDD - 写于实现之前) ⚠️

- [x] T008 [P] [US2] 在 backend/tests/test_durable_news_acceptance.py 编写 `test_worker_service_defined_and_api_loop_removed`、`test_worker_cycle_claims_commits_then_syncs_and_finishes`（已完成，当前失败属预期）

### Implementation for User Story 2

- [ ] T009 [P] [US2] 在 docker-compose.yml 新增 `industry-news-worker` 服务：复用 backend 镜像，入口执行 `run_worker_cycle` 循环，注入与 backend 相同的数据库设置
- [ ] T010 [US2] 修改 backend/app/main.py：移除 `run_daily_industry_news_sync` 的导入与 `worker_tasks` 启动项（不改动其他 worker 任务）
- [ ] T011 [US2] 实现 `run_worker_cycle`：先提交领取事务，再调用现有 `app.services.industry_news_sync.sync_industry_news`，最后按实际结果 `finish_job`；保证耗时同步不因跨越租约造成双副本并行抓取（依赖 T004）

**Checkpoint**: quickstart 测试 1、6 通过

---

## Phase 5: User Story 3 - 首页同步状态与降级展示 (Priority: P2)

**Goal**: 状态接口返回五种状态与最近成功时间，租户隔离，状态查询失败不影响资讯读接口

**Independent Test**: ASGI 传输 + monkeypatch 请求 sync-status 与既有资讯接口（quickstart 测试 7、8）

### Tests for User Story 3 (TDD - 写于实现之前) ⚠️

- [x] T012 [P] [US3] 在 backend/tests/test_durable_news_acceptance.py 编写 `test_sync_status_endpoint_states_and_tenant_isolation`、`test_news_routes_unaffected_when_status_query_fails`（已完成，当前失败属预期）

### Implementation for User Story 3

- [ ] T013 [US3] 实现 `get_sync_status(db, tenant_id)`：返回 state 与 lastSucceededAt，只读当前租户数据（依赖 T004）
- [ ] T014 [US3] 在 backend/app/api/routes/content.py 追加 `GET /industry-news/sync-status` 路由，按 contracts/sync-status.md 返回 envelope（不改已有路由，依赖 T013）
- [ ] T015 [US3] 验证状态查询失败时资讯轮播/列表/详情契约不变（依赖 T014）

**Checkpoint**: quickstart 测试 7、8 通过

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T016 [P] 补充迁移的升级/降级验证说明到 quickstart.md（依赖 T003）
- [ ] T017 运行 quickstart.md 全部验收场景并汇总实际采用的验收检查与结果（最终交付要求，依赖 T005–T015）
- [ ] T018 全量收集检查：`pytest --collect-only -q`，确认原有测试与新增测试均可正常收集（依赖 T017）

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 无依赖，立即开始
- **Foundational (Phase 2)**: 依赖 Setup；T003 → T004（表定义先于服务模块）
- **User Stories (Phase 3–5)**: 均依赖 Foundational 完成；US1 是 US2/US3 的语义基础，建议按 P1→P1→P2 顺序
- **Polish (Phase 6)**: 依赖全部用户故事完成

### User Story Dependencies

- **US1 (P1)**: 仅依赖 Foundational
- **US2 (P1)**: 依赖 US1 的队列语义（领取/结算）
- **US3 (P2)**: 依赖 US1 的 `get_sync_status` 数据来源

### Within Each User Story

- 测试（已写好且当前失败）→ 实现 → 测试通过 → Checkpoint

### Parallel Opportunities

- T003、T008/T012 等不同文件任务可并行
- 测试任务已在本阶段完成，实现任务在后续会话按依赖顺序执行

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. 完成 Phase 1、2
2. 完成 Phase 3（US1）
3. **STOP and VALIDATE**: quickstart 测试 2–5 通过
4. 队列语义可用后再做 Worker 与状态接口

### Incremental Delivery

1. Foundational → US1（队列）→ US2（Worker 部署）→ US3（状态展示）
2. 每个故事通过各自 Checkpoint 后再进入下一个

---

## Notes

- 当前会话仅交付 T005/T008/T012 的测试文件（已标 [x]）；其余实现任务保持未勾选
- 新增测试在实现完成前必须失败于测试阶段，而非收集阶段
- 不修改任何已有源码与测试文件（T010 属后续会话的实现任务，不在本阶段执行）
- Verify tests fail before implementing
