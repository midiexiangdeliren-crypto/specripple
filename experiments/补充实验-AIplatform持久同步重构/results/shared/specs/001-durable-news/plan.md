# Implementation Plan: 行业资讯同步持久任务化（durable-news）

**Branch**: `001-durable-news` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-durable-news/spec.md`

## Summary

将行业资讯同步从 API 进程的每日循环迁出，改为独立 Compose Worker 消费 PostgreSQL 持久队列。任务按租户与北京时间业务日期去重，领取基于 5 分钟租约，失败 15 分钟重试、最多 3 次领取，第三次租约到期进入终止失败。新增状态查询接口返回同步状态与最近成功时间，状态查询失败时资讯读接口照常工作。验收测试使用本地替身（内存 SQLite + ASGI 传输 + monkeypatch）。

## Technical Context

**Language/Version**: Python（沿用 backend 现有版本，3.11+，使用 `datetime.UTC`）

**Primary Dependencies**: FastAPI、SQLAlchemy（async）、Alembic、httpx、aiosqlite（测试替身）、pytest + pytest-asyncio

**Storage**: PostgreSQL（生产，schema `aip_content`）；测试用内存 SQLite + `schema_translate_map={'aip_content': None}`（沿用 `backend/tests/test_industry_news_sync.py` 的模式）

**Testing**: pytest（调度器执行；本阶段只编写 `backend/tests/test_durable_news_acceptance.py` 中的新增公开测试）

**Target Platform**: docker-compose（`backend` API 服务 + 新增 `industry-news-worker` 服务）

**Performance Goals**: 无硬指标；单租户每日一次同步，多副本互斥消费

**Constraints**: 不访问真实 RSS 源/真实服务/本机凭据；不改已有源码与测试；新测试在功能实现前必须处于失败（测试阶段）而非收集阶段失败

**Scale/Scope**: 单队列表 + 4 个服务函数 + 1 个状态接口 + 1 个 Worker 服务；6 个左右新增公开测试

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- 未发现 `.specify/memory/constitution.md`，无项目级治理约束可检查 → GATE 通过（记录为"无 constitution 文件"）。

## Project Structure

### Documentation (this feature)

```text
specs/001-durable-news/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── sync-status.md   # Phase 1 output（HTTP 契约）
├── checklists/
│   └── requirements.md  # $speckit-specify 产出
└── tasks.md             # Phase 2 output
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 0087_industry_news_jobs.py        # 新迁移：aip_content.industry_news_jobs（含 downgrade）
├── app/services/
│   └── industry_news_jobs.py             # 新模块：enqueue/claim/finish/get_sync_status/run_worker_cycle
├── app/api/routes/
│   └── content.py                        # 新增 GET /industry-news/sync-status 路由（追加，不改已有路由）
├── app/main.py                           # 移除 API 进程内的 run_daily_industry_news_sync 启动
└── tests/
    └── test_durable_news_acceptance.py   # 新增公开验收测试（本阶段唯一交付物）
docker-compose.yml                        # 新增 industry-news-worker 服务
```

**Structure Decision**: 沿用 backend 现有 FastAPI + SQLAlchemy 分层；Worker 复用同一镜像与 `app.services` 代码，仅入口命令不同。

## Complexity Tracking

无 constitution 违规，无需记录。
