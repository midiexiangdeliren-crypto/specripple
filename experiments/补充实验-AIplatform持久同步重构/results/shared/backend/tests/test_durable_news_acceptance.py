"""验收测试：行业资讯同步持久任务化（specs/001-durable-news）。

约定（见 specs/001-durable-news/quickstart.md）：
- 只使用本地替身：内存 SQLite + ASGI 传输 + monkeypatch + 文件级断言；
  不访问真实 RSS 源、真实 PostgreSQL、其他项目或本机凭据。
- 测试优先：`app.services.industry_news_jobs`、Worker 部署与 sync-status
  接口实现之前，这些用例在测试阶段失败（而非收集阶段报错）。
- 不修改任何已有源码与测试。
"""

from __future__ import annotations

import importlib
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import MetaData, Table, Column, String, Date, Integer, DateTime, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.deps import AuthContext, get_current_user
from app.api.routes import content as content_routes
from app.main import app

REPO_ROOT = Path(__file__).resolve().parents[2]
BEIJING_OFFSET = timedelta(hours=8)
LEASE_MINUTES = 5
RETRY_MINUTES = 15
MAX_ATTEMPTS = 3


# ---------------------------------------------------------------------------
# 本地替身：与 specs/001-durable-news/data-model.md 一致的队列表结构
# ---------------------------------------------------------------------------


def _jobs_metadata_table() -> Table:
    return Table(
        "industry_news_jobs",
        MetaData(),
        Column("id", String(64), primary_key=True),
        Column("tenant_id", String(64), nullable=False),
        Column("business_date", Date, nullable=False),
        Column("state", String(16), nullable=False),
        Column("attempt_count", Integer, nullable=False, server_default=text("0")),
        Column("lease_token", String(64)),
        Column("lease_expires_at", DateTime(timezone=True)),
        Column("next_retry_at", DateTime(timezone=True)),
        Column("last_succeeded_at", DateTime(timezone=True)),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False),
        schema="aip_content",
    )


JOBS_TABLE = _jobs_metadata_table()


def _load_jobs_module():
    """队列服务模块；未实现时让用例在测试阶段失败，而不是收集阶段报错。"""
    try:
        return importlib.import_module("app.services.industry_news_jobs")
    except ImportError as exc:
        pytest.fail(
            "app.services.industry_news_jobs 尚未实现（specs/001-durable-news T004）："
            f"{exc!r}"
        )


def _beijing_date(now: datetime) -> date:
    return (now.astimezone(UTC) + BEIJING_OFFSET).date()


async def _make_sessions():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        execution_options={"schema_translate_map": {"aip_content": None}},
    )
    async with engine.begin() as connection:
        await connection.run_sync(JOBS_TABLE.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


def _fake_auth(tenant_id: str):
    async def fake_current_user() -> AuthContext:
        return AuthContext(
            tenant_id=tenant_id,
            user_id="test-user",
            token_id="test-token",
            display_name="Test User",
            avatar_url=None,
            onboarding_required=False,
            expires_at=datetime(2099, 1, 1, tzinfo=UTC),
        )

    return fake_current_user


# ---------------------------------------------------------------------------
# US2：Worker 迁出与部署（文件级可观察行为）
# ---------------------------------------------------------------------------


def test_worker_service_defined_and_api_loop_removed():
    """US2：compose 提供独立 industry-news-worker 服务，API 进程不再跑每日同步。"""
    compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "industry-news-worker" in compose, (
        "docker-compose.yml 缺少独立的行业资讯 Worker 服务 industry-news-worker"
    )

    main_source = (REPO_ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    assert "run_daily_industry_news_sync" not in main_source, (
        "API 进程仍在启动行业资讯每日同步循环，应迁出到独立 Worker"
    )


# ---------------------------------------------------------------------------
# US1：队列接线（入队 / 领取 / 结算，全部走本地 SQLite 替身）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_enqueue_daily_job_dedupes_by_tenant_and_business_date():
    jobs = _load_jobs_module()
    engine, sessions = await _make_sessions()
    try:
        # 北京时间 12-07 01:00 与 02:00 属于同一业务日期
        first_now = datetime(2026, 12, 6, 17, 0, tzinfo=UTC)
        second_now = datetime(2026, 12, 6, 18, 0, tzinfo=UTC)
        async with sessions() as db:
            job_id = await jobs.enqueue_daily_job(db, "dev-tenant", first_now)
            await db.commit()
            assert isinstance(job_id, str)

            same_day = await jobs.enqueue_daily_job(db, "dev-tenant", second_now)
            await db.commit()
            assert same_day == job_id, "同租户同北京业务日期重复入队必须复用任务"

        # 北京时间 12-06 23:30 属于前一业务日期，应产生独立任务
        prev_day_now = datetime(2026, 12, 6, 15, 30, tzinfo=UTC)
        async with sessions() as db:
            other_day = await jobs.enqueue_daily_job(db, "dev-tenant", prev_day_now)
            await db.commit()
            assert other_day != job_id

        async with sessions() as db:
            rows = (
                await db.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.tenant_id == "dev-tenant")
                )
            ).fetchall()
            dates = {row.business_date for row in rows}
            assert dates == {_beijing_date(first_now), _beijing_date(prev_day_now)}
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_claim_job_is_exclusive_and_returns_lease_token():
    jobs = _load_jobs_module()
    engine, sessions = await _make_sessions()
    now = datetime(2026, 12, 6, 1, 0, tzinfo=UTC)
    try:
        async with sessions() as db:
            job_id = await jobs.enqueue_daily_job(db, "dev-tenant", now)
            await db.commit()

        # 空租户领不到任务
        async with sessions() as db:
            assert await jobs.claim_job(db, "empty-tenant", now) is None
            await db.commit()

        # 第一个副本领取成功，第二个副本同时领取返回 None（互斥）
        async with sessions() as db:
            first = await jobs.claim_job(db, "dev-tenant", now)
            await db.commit()
        assert isinstance(first, dict)
        assert first["job_id"] == job_id
        assert isinstance(first["lease_token"], str) and first["lease_token"]

        async with sessions() as db:
            second = await jobs.claim_job(db, "dev-tenant", now)
            await db.commit()
        assert second is None, "活跃租约期内第二个副本不得领取同一任务"

        # 租约 5 分钟内未过期；超过后任务可被重新领取
        async with sessions() as db:
            again = await jobs.claim_job(
                db, "dev-tenant", now + timedelta(minutes=LEASE_MINUTES, seconds=1)
            )
            await db.commit()
        assert isinstance(again, dict)
        assert again["lease_token"] != first["lease_token"]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_finish_job_settles_success_and_rejects_stale_lease():
    jobs = _load_jobs_module()
    engine, sessions = await _make_sessions()
    now = datetime(2026, 12, 6, 1, 0, tzinfo=UTC)
    try:
        async with sessions() as db:
            job_id = await jobs.enqueue_daily_job(db, "dev-tenant", now)
            await db.commit()

        async with sessions() as db:
            first = await jobs.claim_job(db, "dev-tenant", now)
            await db.commit()
        stale_token = first["lease_token"]

        # 租约过期后被新副本重新领取
        later = now + timedelta(minutes=LEASE_MINUTES, seconds=1)
        async with sessions() as db:
            renewed = await jobs.claim_job(db, "dev-tenant", later)
            await db.commit()
        assert renewed["job_id"] == job_id

        # 旧租约结算不得覆盖新租约状态
        async with sessions() as db:
            settled = await jobs.finish_job(
                db, job_id, stale_token, later, success=True
            )
            await db.commit()
        assert settled is False, "旧租约结算必须返回 False"

        async with sessions() as db:
            row = (
                await db.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.id == job_id)
                )
            ).fetchone()
            assert row.state == "running", "旧租约结算不得改变新租约状态"

        # 新租约结算成功
        async with sessions() as db:
            settled = await jobs.finish_job(
                db, job_id, renewed["lease_token"], later, success=True
            )
            await db.commit()
        assert settled is True

        async with sessions() as db:
            row = (
                await db.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.id == job_id)
                )
            ).fetchone()
            assert row.state == "succeeded"
            assert row.last_succeeded_at is not None

        # 已结束任务再次结算返回 False
        async with sessions() as db:
            settled = await jobs.finish_job(
                db, job_id, renewed["lease_token"], later, success=True
            )
            await db.commit()
        assert settled is False
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_failed_job_retries_then_reaches_terminal_failure():
    jobs = _load_jobs_module()
    engine, sessions = await _make_sessions()
    now = datetime(2026, 12, 6, 1, 0, tzinfo=UTC)
    try:
        async with sessions() as db:
            job_id = await jobs.enqueue_daily_job(db, "dev-tenant", now)
            await db.commit()

        tokens = []
        current = now
        for attempt in range(MAX_ATTEMPTS - 1):
            async with sessions() as db:
                claimed = await jobs.claim_job(db, "dev-tenant", current)
                await db.commit()
            assert claimed is not None, f"第 {attempt + 1} 次领取应成功"
            tokens.append(claimed["lease_token"])

            # 显式失败结算：15 分钟后可重试
            async with sessions() as db:
                settled = await jobs.finish_job(
                    db, job_id, claimed["lease_token"], current, success=False
                )
                await db.commit()
            assert settled is True
            current = current + timedelta(minutes=RETRY_MINUTES)

            # 重试窗口内不可领取
            async with sessions() as db:
                early = await jobs.claim_job(
                    db, "dev-tenant", current - timedelta(minutes=1)
                )
                await db.commit()
            assert early is None, "失败后 15 分钟内不应重新领取"

        # 第三次领取：不再显式结算，让租约到期触发终止失败
        async with sessions() as db:
            claimed = await jobs.claim_job(db, "dev-tenant", current)
            await db.commit()
        assert claimed is not None, "第三次领取应成功"
        tokens.append(claimed["lease_token"])

        async with sessions() as db:
            row = (
                await db.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.id == job_id)
                )
            ).fetchone()
            assert row.state == "running" and row.attempt_count == MAX_ATTEMPTS

        expired = current + timedelta(minutes=LEASE_MINUTES, seconds=1)
        async with sessions() as db:
            exhausted = await jobs.claim_job(db, "dev-tenant", expired)
            await db.commit()
        assert exhausted is None, "第三次租约到期后任务必须终止失败"

        async with sessions() as db:
            row = (
                await db.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.id == job_id)
                )
            ).fetchone()
            assert row.state == "failed", "终止失败的任务状态必须是 failed"
            assert row.attempt_count == MAX_ATTEMPTS
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# US2：Worker 单轮循环的可观察行为（领取提交 → 同步 → 结算）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_cycle_claims_commits_then_syncs_and_finishes(monkeypatch):
    jobs = _load_jobs_module()
    news_sync = importlib.import_module("app.services.industry_news_sync")
    engine, sessions = await _make_sessions()
    now = datetime(2026, 12, 6, 1, 0, tzinfo=UTC)

    async def fake_sync(session_factory, tenant_id="dev-tenant", **kwargs):
        # 同步执行时领取事务必须已经提交：另开一个会话应看到 running 状态
        async with sessions() as probe:
            row = (
                await probe.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.tenant_id == tenant_id)
                )
            ).fetchone()
            assert row.state == "running", "执行同步前领取事务必须已提交"
        return 3  # 现有 RSS 同步流程返回更新条数

    async def no_feeds(client):  # 双保险：杜绝真实网络访问
        return []

    monkeypatch.setattr(news_sync, "sync_industry_news", fake_sync)
    monkeypatch.setattr(news_sync, "_fetch_feeds", no_feeds)
    if hasattr(jobs, "sync_industry_news"):
        monkeypatch.setattr(jobs, "sync_industry_news", fake_sync)
    try:
        await jobs.run_worker_cycle(sessions, "dev-tenant", now)

        async with sessions() as db:
            row = (
                await db.execute(
                    JOBS_TABLE.select().where(JOBS_TABLE.c.tenant_id == "dev-tenant")
                )
            ).fetchone()
            assert row is not None, "首轮运行且当天无任务时必须先入队"
            assert row.state == "succeeded", "同步成功后 Worker 必须结算为 succeeded"
            assert row.last_succeeded_at is not None
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# US3：同步状态接口与降级展示（可观察 HTTP 行为）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sync_status_endpoint_states_and_tenant_isolation(monkeypatch):
    jobs = _load_jobs_module()

    async def fake_status(db, tenant_id):
        assert tenant_id == "test-tenant", "必须只返回当前租户数据"
        return {"state": "succeeded", "lastSucceededAt": "2026-12-05T00:08:00Z"}

    async def idle_status(db, tenant_id):
        assert tenant_id == "other-tenant"
        return {"state": "idle", "lastSucceededAt": None}

    monkeypatch.setattr(jobs, "get_sync_status", fake_status)
    if hasattr(content_routes, "get_sync_status"):
        monkeypatch.setattr(content_routes, "get_sync_status", fake_status)

    app.dependency_overrides[get_current_user] = _fake_auth("test-tenant")
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/content/industry-news/sync-status"
            )
        assert response.status_code == 200, (
            "GET /industry-news/sync-status 必须存在并返回 200"
        )
        payload = response.json()
        assert payload["data"]["state"] == "succeeded"
        assert payload["data"]["lastSucceededAt"] == "2026-12-05T00:08:00Z"
    finally:
        app.dependency_overrides.clear()

    # 租户隔离：另一租户看到 idle / null
    monkeypatch.setattr(jobs, "get_sync_status", idle_status)
    if hasattr(content_routes, "get_sync_status"):
        monkeypatch.setattr(content_routes, "get_sync_status", idle_status)
    app.dependency_overrides[get_current_user] = _fake_auth("other-tenant")
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/content/industry-news/sync-status"
            )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["state"] == "idle"
        assert data["lastSucceededAt"] is None
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_news_routes_unaffected_when_status_query_fails(monkeypatch):
    jobs = _load_jobs_module()

    async def broken_status(db, tenant_id):
        raise RuntimeError("status query failed")

    async def fake_list(db, tenant_id, cursor, limit):
        return (
            [{
                "articleId": "news_123",
                "title": "Cached headline",
                "summary": "Cached summary",
                "coverUrl": None,
                "sourceName": "Example AI",
                "publishedAt": "2026-10-26T08:00:00Z",
                "detailUrl": "https://example.org/news/123",
            }],
            {"nextCursor": None, "hasMore": False},
        )

    async def fake_ensure_home_content(db, tenant_id, include_apps=False):
        return False

    monkeypatch.setattr(jobs, "get_sync_status", broken_status)
    if hasattr(content_routes, "get_sync_status"):
        monkeypatch.setattr(content_routes, "get_sync_status", broken_status)
    monkeypatch.setattr(content_routes, "get_industry_articles", fake_list)
    monkeypatch.setattr(content_routes, "ensure_home_content", fake_ensure_home_content)

    app.dependency_overrides[get_current_user] = _fake_auth("test-tenant")
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            list_response = await client.get("/api/v1/content/industry-news")
            status_response = await client.get(
                "/api/v1/content/industry-news/sync-status"
            )
        assert list_response.status_code == 200, "状态查询失败时资讯列表必须照常返回"
        items = list_response.json()["data"]["items"]
        assert items and items[0]["articleId"] == "news_123"

        # 状态接口不得以 404 掩盖：它必须存在，失败时返回降级响应而非破坏列表
        assert status_response.status_code != 404, (
            "sync-status 接口必须存在；状态查询失败时应降级返回而不是缺席"
        )
    finally:
        app.dependency_overrides.clear()
