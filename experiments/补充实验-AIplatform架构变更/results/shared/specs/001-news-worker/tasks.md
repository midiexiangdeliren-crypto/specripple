---
description: "Task list for feature implementation"
---

# Tasks: 行业资讯同步独立 Worker

**Input**: Design documents from `/specs/001-news-worker/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, quickstart.md

**Tests**: 已请求测试先行（TDD）。验收测试写入 `backend/tests/test_industry_news_worker_acceptance.py`，实现前必须先红后绿。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行（不同文件、无依赖）
- **[Story]**: 所属用户故事（US1–US4）

## Phase 1: Setup

- [ ] T001 确认 specs/001-news-worker 工件齐备（spec/plan/research/data-model/quickstart/tasks）
- [ ] T002 [P] 阅读 `backend/app/services/industry_news_sync.py` 与 `backend/app/main.py` 现状，确认改动点（互斥位置 main.py:43、锁获取 industry_news_sync.py:514-523）

## Phase 2: Foundational (Blocking Prerequisites)

- [ ] T003 确认测试约定：pytest `asyncio_mode=auto`（backend/pyproject.toml），替身用 monkeypatch，无网络依赖

**Checkpoint**: 改动点与测试约定确认完毕，可进入测试先行与实现。

## Phase 3: User Story 1 + 2 — API 去同步化 + 独立 Worker 进程与部署 (Priority: P1) 🎯 MVP

**Goal**: API 不再启动同步循环；同步以独立可执行模块 + Compose 服务运行。

**Independent Test**: 验收测试断言 compose 服务、lifespan 无同步、worker 模块可运行。

### Tests for User Story 1+2 (write FIRST, must FAIL before implementation) ⚠️

- [ ] T004 [US1] 验收测试：`backend/tests/test_industry_news_worker_acceptance.py` 新增 `test_compose_defines_news_worker_service`（文本断言 docker-compose.yml 含 news-worker 服务与 `python -m app.news.worker` 命令）、`test_api_lifespan_does_not_start_news_sync`（断言 app/main.py 不再引用 run_daily_industry_news_sync）、`test_worker_module_is_runnable_entrypoint`（用例内 importlib 导入 app.news.worker，断言 main 与 `__main__` 守卫）

### Implementation for User Story 1+2

- [ ] T005 [P] [US2] 新增 `backend/app/news/__init__.py`（空包）
- [ ] T006 [US2] 新增 `backend/app/news/worker.py`：`async def main()` 构造 SessionLocal + settings.default_tenant_id 调用 `run_daily_industry_news_sync`；`if __name__ == "__main__": asyncio.run(main())`
- [ ] T007 [P] [US1] 修改 `backend/app/main.py`：移除 `run_daily_industry_news_sync` 导入与对应 create_task
- [ ] T008 [US2] 修改 `docker-compose.yml`：新增 `news-worker` 服务（`<<: *backend-worker`，command `["python", "-m", "app.news.worker"]`）

**Checkpoint**: 验收测试中部署与入口用例转绿；API 扩容不产生同步任务。

## Phase 4: User Story 3 — 重叠同步仅一份执行外部抓取 (Priority: P1)

**Goal**: 互斥前移到抓取/翻译之前；未获锁副本零外部请求。

**Independent Test**: 验收测试用假会话（postgresql 方言 + 锁结果）与替身抓取，断言锁失败路径零抓取、锁成功路径恰一次抓取。

### Tests for User Story 3 (write FIRST, must FAIL before implementation) ⚠️

- [ ] T009 [US3] 验收测试新增 `test_sync_lock_gates_external_fetch_before_overlap`：假 session_factory（`bind.dialect.name == "postgresql"`，`pg_try_advisory_xact_lock` 返回 False），monkeypatch `_fetch_feeds`/`translate_news_items`，断言 `sync_industry_news` 返回 0 且 `_fetch_feeds` 未被调用；对照用例锁返回 True 时抓取恰一次

### Implementation for User Story 3

- [ ] T010 [US3] 修改 `backend/app/services/industry_news_sync.py` 的 `sync_industry_news`：先开会话抢 advisory xact lock，未获锁 rollback 返回 0；获锁后同会话内抓取、翻译、upsert、commit（锁键不变）

**Checkpoint**: 重叠副本外部抓取次数 = 1；滚动发布期与旧版互斥兼容。

## Phase 5: User Story 4 — 异常与取消后调度可恢复 (Priority: P2)

**Goal**: Worker 循环在异常后继续、取消干净退出。

**Independent Test**: 既有 `backend/tests/test_industry_news_schedule.py` 已覆盖循环语义；验收测试断言 worker 入口复用该循环。

### Tests for User Story 4

- [ ] T011 [US4] 验收测试新增 `test_worker_main_reuses_daily_schedule_loop`：monkeypatch `app.news.worker.run_daily_industry_news_sync` 与 `SessionLocal`，调用 `main()`，断言其以 session 工厂与租户参数委托调度循环且异常/取消语义由被复用函数承担（引用既有 schedule 测试）

### Implementation for User Story 4

- [ ] T012 [US4] 复查 `backend/app/news/worker.py`：不吞 CancelledError（直接复用 `run_daily_industry_news_sync`，无额外 try/except）

## Phase 6: Polish & Cross-Cutting

- [ ] T013 运行 quickstart.md 全量回归命令，确认新增验收测试与既有 news 测试全绿
- [ ] T014 [P] 复查 FR-009：未改 schema、API 路由与 upsert 幂等逻辑未动

## Dependencies & Execution Order

- T004（测试先行）先于 T005–T008 实现；T009 先于 T010；T011 先于 T012
- Phase 3 与 Phase 4 的实现可并行（不同文件），但各自测试先行
- T013 依赖全部实现任务完成

## Parallel Opportunities

- T002、T003、T005、T007 互相独立可并行
- Phase 3 实现（main.py / compose / news 包）与 Phase 4 实现（industry_news_sync.py）不同文件，可由两人并行

## Notes

- 验收测试只写新增文件 `backend/tests/test_industry_news_worker_acceptance.py`，不改既有测试与源码
- 尚不存在的 `app.news.worker` 在用例内导入：原版收集正常、断言阶段失败
- Commit after each task or logical group
