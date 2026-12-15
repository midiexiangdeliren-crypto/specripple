"""Independent migration, queue and delivery checks against real PostgreSQL."""
import asyncio
from datetime import UTC, datetime, timedelta
import importlib
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from fastapi import FastAPI
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
import yaml

from app.models.content import ContentIndustryArticle

ROOT = Path.cwd()
NOW = datetime(2026, 12, 6, 0, 0, tzinfo=UTC)


def migration():
    config = Config()
    config.set_main_option("script_location", str(ROOT / "backend/alembic"))
    revisions = ScriptDirectory.from_config(config)
    heads = revisions.get_heads()
    assert len(heads) == 1
    revision = revisions.get_revision(heads[0])
    assert revision.revision != "0128_ch05_voice_clone"
    assert revision.down_revision == "0128_ch05_voice_clone"
    return revision.module


def apply_migration(connection, direction):
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        getattr(migration(), direction)()


@pytest_asyncio.fixture
async def engine():
    device = create_async_engine(os.environ["RESEARCH_NEWS_PG_URL"])
    try:
        async with device.begin() as connection:
            await connection.execute(text("CREATE SCHEMA IF NOT EXISTS aip_content"))
            await connection.run_sync(ContentIndustryArticle.__table__.create, checkfirst=True)
        yield device
    finally:
        await device.dispose()


@pytest_asyncio.fixture
async def sessions(engine):
    async with engine.begin() as connection:
        exists = await connection.scalar(text("SELECT to_regclass('aip_content.industry_news_jobs')"))
        if not exists:
            await connection.run_sync(apply_migration, "upgrade")
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def queue():
    try:
        return importlib.import_module("app.services.industry_news_jobs")
    except ModuleNotFoundError as error:
        pytest.fail(str(error))


async def call(sessions, action, *args, **kwargs):
    async with sessions() as session:
        result = await action(session, *args, **kwargs)
        await session.commit()
        return result


async def enqueue(sessions, queue, tenant_id, now=NOW):
    return await call(sessions, queue.enqueue_daily_job, tenant_id, now)


async def claim(sessions, queue, tenant_id, now=NOW):
    return await call(sessions, queue.claim_job, tenant_id, now)


async def finish(sessions, queue, lease, now=NOW, *, success):
    return await call(sessions, queue.finish_job, lease["job_id"], lease["lease_token"], now, success=success)


@pytest.mark.asyncio
async def test_revision_up_down_preserves_old_article(engine):
    tenant = uuid4().hex
    async with engine.begin() as connection:
        if await connection.scalar(text("SELECT to_regclass('aip_content.industry_news_jobs')")):
            await connection.run_sync(apply_migration, "downgrade")
        await connection.execute(text("""
            INSERT INTO aip_content.content_industry_article
            (tenant_id, article_id, title, summary, body_markdown, source_name, detail_url, status)
            VALUES (:tenant, 'legacy_row', 'Existing news', '', '', 'Test', 'https://example.invalid', 'published')
        """), {"tenant": tenant})
        await connection.run_sync(apply_migration, "upgrade")
        assert await connection.scalar(text("SELECT to_regclass('aip_content.industry_news_jobs')"))
        await connection.run_sync(apply_migration, "downgrade")
        assert not await connection.scalar(text("SELECT to_regclass('aip_content.industry_news_jobs')"))
        assert await connection.scalar(text(
            "SELECT title FROM aip_content.content_industry_article WHERE tenant_id=:tenant"
        ), {"tenant": tenant}) == "Existing news"


@pytest.mark.asyncio
async def test_two_enqueuers_share_one_beijing_business_day(sessions, queue):
    tenant = uuid4().hex
    a, b = await asyncio.gather(enqueue(sessions, queue, tenant), enqueue(sessions, queue, tenant))
    assert isinstance(a, str) and a and a == b
    previous_date = NOW - timedelta(hours=9)
    assert await enqueue(sessions, queue, tenant, previous_date) != a
    assert await enqueue(sessions, queue, "other-" + tenant) != a


@pytest.mark.asyncio
async def test_two_workers_claim_same_job_once_and_publish_success(sessions, queue):
    tenant = uuid4().hex
    job_id = await enqueue(sessions, queue, tenant)
    results = await asyncio.gather(claim(sessions, queue, tenant), claim(sessions, queue, tenant))
    assert results.count(None) == 1
    lease = next(candidate for candidate in results if candidate is not None)
    assert lease["job_id"] == job_id and isinstance(lease["lease_token"], str)
    assert await finish(sessions, queue, lease, success=True)
    assert not await finish(sessions, queue, lease, success=False)
    status = await call(sessions, queue.get_sync_status, tenant)
    assert status["state"] == "succeeded" and status["lastSucceededAt"]


@pytest.mark.asyncio
async def test_retry_delay_and_three_attempt_cap(sessions, queue):
    tenant = uuid4().hex
    job = await enqueue(sessions, queue, tenant)
    for round_number in range(3):
        instant = NOW + timedelta(minutes=15 * round_number)
        lease = await claim(sessions, queue, tenant, instant)
        assert lease["job_id"] == job
        assert await finish(sessions, queue, lease, instant, success=False)
        assert await claim(sessions, queue, tenant, instant + timedelta(minutes=14)) is None
    assert await claim(sessions, queue, tenant, NOW + timedelta(hours=2)) is None
    assert (await call(sessions, queue.get_sync_status, tenant))["state"] == "failed"


@pytest.mark.asyncio
async def test_expired_lease_can_be_reclaimed_and_old_owner_cannot_finish(sessions, queue):
    tenant = uuid4().hex
    job = await enqueue(sessions, queue, tenant)
    stale = await claim(sessions, queue, tenant)
    assert await claim(sessions, queue, tenant, NOW + timedelta(minutes=4)) is None
    instant = NOW + timedelta(minutes=5, seconds=1)
    fresh = await claim(sessions, queue, tenant, instant)
    assert fresh["job_id"] == job and fresh["lease_token"] != stale["lease_token"]
    assert not await finish(sessions, queue, stale, instant, success=True)
    assert await finish(sessions, queue, fresh, instant, success=True)


@pytest.mark.asyncio
async def test_exhausted_lease_is_failed_and_never_reclaimed(sessions, queue):
    tenant = uuid4().hex
    await enqueue(sessions, queue, tenant)
    for round_number in range(3):
        assert await claim(sessions, queue, tenant, NOW + timedelta(minutes=6 * round_number))
    assert await claim(sessions, queue, tenant, NOW + timedelta(minutes=19)) is None
    assert (await call(sessions, queue.get_sync_status, tenant))["state"] == "failed"


@pytest.mark.asyncio
async def test_status_route_has_tenant_scope_and_keeps_previous_success(sessions, queue):
    from app.api.deps import get_current_user
    from app.api.routes.content import router
    from app.db.session import get_db

    tenant = uuid4().hex
    await enqueue(sessions, queue, tenant)
    assert await finish(sessions, queue, await claim(sessions, queue, tenant), success=True)
    tomorrow = NOW + timedelta(days=1)
    await enqueue(sessions, queue, tenant, tomorrow)
    pending = await claim(sessions, queue, tenant, tomorrow)
    assert await finish(sessions, queue, pending, tomorrow, success=False)
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    auth = SimpleNamespace(tenant_id=tenant)

    async def fake_db():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_current_user] = lambda: auth
    app.dependency_overrides[get_db] = fake_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/content/industry-news/sync-status")
        assert response.status_code == 200, response.text
        assert response.json()["data"]["lastSucceededAt"]
        auth.tenant_id = "other-" + tenant
        other = await client.get("/api/v1/content/industry-news/sync-status")
        assert other.json()["data"] == {"state": "idle", "lastSucceededAt": None}


def test_api_and_compose_use_independent_worker():
    source = (ROOT / "backend/app/main.py").read_text(encoding="utf-8")
    assert "run_daily_industry_news_sync" not in source
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    entries = [(key, value) for key, value in services.items() if "news" in key and "worker" in key]
    assert len(entries) == 1
    name, service = entries[0]
    assert name not in services["backend-api"]["depends_on"]
    assert service["depends_on"]["backend-migration"]["condition"] == "service_completed_successfully"
    command = service["command"]
    assert command[1] == "-m"
    assert importlib.util.find_spec(command[2])


def test_home_program_loads_status_independently_of_articles():
    homepage = (ROOT / "frontend/src/views/HomeView.vue").read_text(encoding="utf-8")
    api = (ROOT / "frontend/src/api/content.ts").read_text(encoding="utf-8")
    assert "/content/industry-news/sync-status" in api
    assert "lastSucceededAt" in homepage or "NewsSyncStatus" in homepage
    assert "fetchIndustryNews" in homepage
