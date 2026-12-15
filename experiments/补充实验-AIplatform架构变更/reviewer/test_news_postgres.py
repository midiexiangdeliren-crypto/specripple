"""Run the sync path against an isolated PostgreSQL database and offline sources."""
import asyncio
from datetime import UTC, datetime
import os
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.content import ContentIndustryArticle
from app.services import industry_news_sync as sync
from app.services.content import get_industry_article


@pytest.fixture
async def sessions():
    engine = create_async_engine(os.environ["RESEARCH_NEWS_PG_URL"])
    try:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE SCHEMA IF NOT EXISTS aip_content"))
            await connection.run_sync(ContentIndustryArticle.__table__.create, checkfirst=True)
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


def item():
    return {
        "article_id": "news_exp",
        "title": "测试资讯",
        "summary": "离线内容",
        "body_markdown": "## 本地验证",
        "source_name": "Experiment",
        "detail_url": "https://example.invalid/news",
        "published_at": datetime(2026, 12, 6, tzinfo=UTC),
    }


async def translated(items, _translator):
    return items


@pytest.mark.asyncio
async def test_concurrent_pool_connections_allow_one_fetch_and_preserve_article(sessions, monkeypatch):
    tenant = uuid4().hex
    started, release = asyncio.Event(), asyncio.Event()
    count = 0

    async def fetch(_client):
        nonlocal count
        count += 1
        if count == 1:
            started.set()
            await release.wait()
        return [item()]

    monkeypatch.setattr(sync, "_fetch_feeds", fetch)
    monkeypatch.setattr(sync, "translate_news_items", translated)
    first = asyncio.create_task(sync.sync_industry_news(sessions, tenant))
    try:
        await asyncio.wait_for(started.wait(), 8)
        second = await asyncio.wait_for(sync.sync_industry_news(sessions, tenant), 8)
    finally:
        release.set()
        first_result = await asyncio.wait_for(first, 10)
    assert (first_result, second, count) == (1, 0, 1)
    assert await sync.sync_industry_news(sessions, tenant) == 1
    async with sessions() as db:
        rows = await db.scalar(select(func.count()).select_from(ContentIndustryArticle).where(
            ContentIndustryArticle.tenant_id == tenant
        ))
        article = await get_industry_article(db, tenant, "news_exp")
    assert rows == 1
    assert article["bodyMarkdown"] == "## 本地验证"


@pytest.mark.asyncio
async def test_cancellation_closes_the_transaction_and_next_run_can_write(sessions, monkeypatch):
    tenant = uuid4().hex
    started = asyncio.Event()
    waiting = asyncio.Event()

    async def stalled(_client):
        started.set()
        await waiting.wait()

    async def fresh(_client):
        return [item()]

    monkeypatch.setattr(sync, "_fetch_feeds", stalled)
    monkeypatch.setattr(sync, "translate_news_items", translated)
    running = asyncio.create_task(sync.sync_industry_news(sessions, tenant))
    try:
        await asyncio.wait_for(started.wait(), 8)
        async with sessions() as db:
            can_lock = await db.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"),
                                       {"key": sync.ADVISORY_LOCK_KEY})
        assert can_lock is False
    finally:
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
    monkeypatch.setattr(sync, "_fetch_feeds", fresh)
    assert await sync.sync_industry_news(sessions, tenant) == 1
