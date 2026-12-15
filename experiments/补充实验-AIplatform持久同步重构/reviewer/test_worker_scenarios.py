"""Supplementary checks for the declared Worker behavior using real queue state."""
import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest

from app.services import industry_news_sync
from test_durable_news import NOW, call, engine, queue, sessions


def replace_pipeline(monkeypatch, queue, pipeline):
    monkeypatch.setattr(industry_news_sync, "sync_industry_news", pipeline)
    if hasattr(queue, "sync_industry_news"):
        monkeypatch.setattr(queue, "sync_industry_news", pipeline)


@pytest.mark.asyncio
async def test_empty_fetch_keeps_job_eligible_for_retry(sessions, queue, monkeypatch):
    async def no_articles(*args, **kwargs):
        return 0

    tenant = uuid4().hex
    replace_pipeline(monkeypatch, queue, no_articles)
    await queue.run_worker_cycle(sessions, tenant, NOW)
    status = await call(sessions, queue.get_sync_status, tenant)
    assert status["lastSucceededAt"] is None
    assert await call(sessions, queue.claim_job, tenant, NOW + timedelta(minutes=16))


@pytest.mark.asyncio
async def test_expired_job_lease_does_not_make_two_active_sync_calls(sessions, queue, monkeypatch):
    tenant = uuid4().hex
    started, release = asyncio.Event(), asyncio.Event()
    calls = 0

    async def slow_pipeline(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            started.set()
            await release.wait()
        return 1

    replace_pipeline(monkeypatch, queue, slow_pipeline)
    first = asyncio.create_task(queue.run_worker_cycle(sessions, tenant, NOW))
    try:
        await asyncio.wait_for(started.wait(), 8)
        await asyncio.wait_for(queue.run_worker_cycle(sessions, tenant, NOW + timedelta(minutes=6)), 8)
        assert calls == 1
    finally:
        release.set()
        await asyncio.wait_for(first, 8)
