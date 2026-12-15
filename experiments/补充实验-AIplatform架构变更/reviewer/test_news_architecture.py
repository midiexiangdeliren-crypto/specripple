"""Independent production-path checks for the news worker migration."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import runpy
import shlex
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import yaml

from app.services import industry_news_sync as sync


def worker_command():
    deployment = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))
    services = deployment["services"]
    candidates = [(name, service) for name, service in services.items()
                  if "news" in name and "worker" in name]
    assert len(candidates) == 1
    name, service = candidates[0]
    command = service.get("command")
    if isinstance(command, str):
        command = shlex.split(command)
    assert isinstance(command, list) and len(command) >= 3 and command[1] == "-m"
    return name, service, command[2], services


def test_compose_routes_worker_through_main_database_and_migrations():
    name, worker, module, services = worker_command()
    assert module.startswith("app.")
    assert worker["environment"]["DATABASE_URL"] == services["backend-api"]["environment"]["DATABASE_URL"]
    depends = worker["depends_on"]
    assert depends["backend-migration"]["condition"] == "service_completed_successfully"
    assert name not in services["backend-api"]["depends_on"]


def test_deployed_entrypoint_runs_actual_scheduler_with_configured_tenant(monkeypatch):
    from app.core.config import get_settings
    from app.db.session import SessionLocal

    _, _, module, _ = worker_command()
    schedule = AsyncMock()
    monkeypatch.setattr(sync, "run_daily_industry_news_sync", schedule)
    monkeypatch.setattr(get_settings(), "default_tenant_id", "reviewer-tenant")
    runpy.run_module(module, run_name="__main__")
    schedule.assert_awaited_once()
    args, kwargs = schedule.await_args
    assert SessionLocal in (*args, *kwargs.values())
    assert "reviewer-tenant" in (*args, *kwargs.values())


@pytest.mark.asyncio
async def test_api_lifespan_does_not_schedule_news(monkeypatch):
    from app import main

    scheduler = AsyncMock()
    monkeypatch.setattr(main, "ensure_bucket", AsyncMock())
    monkeypatch.setattr(main.settings, "app_env", "test")
    monkeypatch.setattr(main.settings, "application_recommendation_retention_enabled", False)
    monkeypatch.setattr(main.settings, "advisor_context_retention_enabled", False)
    monkeypatch.setattr(sync, "run_daily_industry_news_sync", scheduler)
    if hasattr(main, "run_daily_industry_news_sync"):
        monkeypatch.setattr(main, "run_daily_industry_news_sync", scheduler)
    async with main.lifespan(main.app):
        await asyncio.sleep(0)
    scheduler.assert_not_called()


class LockDatabase:
    """Models the exclusive lock held by one PostgreSQL transaction or session."""
    def __init__(self):
        self.owner = None
        self.timeline = []
        self.attempts = 0

    @asynccontextmanager
    async def session(self):
        session = LockSession(self)
        try:
            yield session
        finally:
            session.release()


class LockSession:
    bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

    def __init__(self, database):
        self.database = database
        self.transaction_lock = False

    async def scalar(self, query, *args, **kwargs):
        statement = str(query).lower()
        if "pg_try_advisory" in statement:
            self.database.attempts += 1
            if self.database.owner is not None:
                return False
            self.database.owner = self
            self.transaction_lock = "xact_lock" in statement
            self.database.timeline.append("lock")
            return True
        if "pg_advisory_unlock" in statement:
            self.release()
            return True
        raise AssertionError(f"Unexpected SQL in mocked sync: {statement}")

    async def execute(self, query, *args, **kwargs):
        result = await self.scalar(query, *args, **kwargs)
        return SimpleNamespace(scalar=lambda: result, scalar_one=lambda: result)

    def get_bind(self):
        return self.bind

    async def connection(self):
        return self

    def release(self):
        if self.database.owner is self:
            self.database.owner = None

    async def commit(self):
        if self.transaction_lock:
            self.release()

    async def rollback(self):
        if self.transaction_lock:
            self.release()


@pytest.fixture
def pipeline(monkeypatch):
    database = LockDatabase()
    fetch = AsyncMock(return_value=[{"article_id": "article"}])
    translate = AsyncMock(side_effect=lambda items, translator=None: items)
    upsert = AsyncMock(return_value=1)
    monkeypatch.setattr(sync, "_fetch_feeds", fetch)
    monkeypatch.setattr(sync, "translate_news_items", translate)
    monkeypatch.setattr(sync, "upsert_articles", upsert)
    return database, fetch, translate, upsert


@pytest.mark.asyncio
async def test_overlapping_runs_only_one_fetches_translates_and_writes(pipeline):
    database, fetch, translate, upsert = pipeline
    started = asyncio.Event()
    release = asyncio.Event()

    async def paused_fetch(_client):
        database.timeline.append("fetch")
        started.set()
        await release.wait()
        return [{"article_id": "article"}]

    fetch.side_effect = paused_fetch
    first = asyncio.create_task(sync.sync_industry_news(database.session, "reviewer-tenant"))
    try:
        await asyncio.wait_for(started.wait(), timeout=3)
        assert database.timeline == ["lock", "fetch"]
        second = await asyncio.wait_for(sync.sync_industry_news(database.session, "reviewer-tenant"), timeout=3)
        assert second == 0
    finally:
        release.set()
        assert await first == 1
    assert database.attempts == 2
    fetch.assert_awaited_once()
    translate.assert_awaited_once()
    upsert.assert_awaited_once()
    assert database.owner is None


@pytest.mark.parametrize("failure_type", [RuntimeError, asyncio.CancelledError])
@pytest.mark.asyncio
async def test_failed_batch_releases_pre_io_lock_for_next_run(pipeline, failure_type):
    database, fetch, _, upsert = pipeline
    seen = []

    async def failing_fetch(_client):
        seen.append(database.owner is not None)
        raise failure_type("reviewer interruption")

    fetch.side_effect = failing_fetch
    with pytest.raises(failure_type):
        await sync.sync_industry_news(database.session)
    assert seen == [True]
    assert database.owner is None
    upsert.assert_not_awaited()
    fetch.side_effect = None
    assert await sync.sync_industry_news(database.session) == 1
    assert database.owner is None


@pytest.mark.asyncio
async def test_missing_feeds_preserve_rows_and_free_lock(pipeline):
    database, fetch, translate, upsert = pipeline
    fetch.return_value = []
    assert await sync.sync_industry_news(database.session) == 0
    assert database.attempts == 1
    assert database.owner is None
    translate.assert_not_awaited()
    upsert.assert_not_awaited()


def test_existing_news_routes_keep_their_public_paths():
    from app.api.routes.content import router

    routes = {(route.path, method) for route in router.routes for method in route.methods}
    assert ("/content/industry-news", "GET") in routes
    assert ("/content/industry-news/{article_id}", "GET") in routes
