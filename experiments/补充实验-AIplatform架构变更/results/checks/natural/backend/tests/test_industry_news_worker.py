"""001-news-worker 验收测试：同步锁先于外部抓取、独立进程入口、API 迁出。"""

from unittest.mock import AsyncMock

import pytest

from app.services import industry_news_sync as news_sync


class _FakeDialect:
    def __init__(self, name: str) -> None:
        self.name = name


class _FakeConnection:
    def __init__(self, lock_acquired: bool) -> None:
        self.lock_acquired = lock_acquired
        self.scalar = AsyncMock(
            side_effect=[self.lock_acquired, True]  # try_lock, unlock
        )
        self.execute = AsyncMock()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _FakeEngine:
    def __init__(self, dialect_name: str, lock_acquired: bool = True) -> None:
        self.dialect = _FakeDialect(dialect_name)
        self.connection = _FakeConnection(lock_acquired)

    def connect(self):
        return self.connection


class _FakeSession:
    def __init__(self, engine) -> None:
        self.bind = engine

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


@pytest.mark.asyncio
async def test_lock_unavailable_skips_sync_without_external_fetch(monkeypatch):
    """FR-4/FR-5：锁未获取时本轮直接返回，不发起任何外部抓取或翻译。"""
    engine = _FakeEngine('postgresql', lock_acquired=False)
    factory = AsyncMock(side_effect=lambda: _FakeSession(engine))
    run_sync = AsyncMock(return_value=3)
    monkeypatch.setattr(news_sync, '_run_sync', run_sync)

    result = await news_sync.sync_industry_news(factory, 'test-tenant')

    assert result == 0
    run_sync.assert_not_awaited()
    # try_lock 被执行过；没有后续抓取副作用
    engine.connection.scalar.assert_any_call(
        news_sync.text('SELECT pg_try_advisory_lock(:lock_key)'),
        {'lock_key': news_sync.ADVISORY_LOCK_KEY},
    )


@pytest.mark.asyncio
async def test_lock_acquired_runs_sync_and_releases_lock(monkeypatch):
    """FR-4：锁获取后执行一次完整同步，finally 中释放锁。"""
    engine = _FakeEngine('postgresql', lock_acquired=True)
    factory = AsyncMock(side_effect=lambda: _FakeSession(engine))
    run_sync = AsyncMock(return_value=5)
    monkeypatch.setattr(news_sync, '_run_sync', run_sync)

    result = await news_sync.sync_industry_news(factory, 'test-tenant')

    assert result == 5
    run_sync.assert_awaited_once_with(factory, 'test-tenant')
    engine.connection.execute.assert_awaited_once_with(
        news_sync.text('SELECT pg_advisory_unlock(:lock_key)'),
        {'lock_key': news_sync.ADVISORY_LOCK_KEY},
    )


@pytest.mark.asyncio
async def test_non_postgres_dialect_runs_sync_without_lock(monkeypatch):
    """FR-9：sqlite 等非 PG 测试库保持原有直接同步路径。"""
    engine = _FakeEngine('sqlite')
    factory = AsyncMock(side_effect=lambda: _FakeSession(engine))
    run_sync = AsyncMock(return_value=2)
    monkeypatch.setattr(news_sync, '_run_sync', run_sync)

    result = await news_sync.sync_industry_news(factory, 'test-tenant')

    assert result == 2
    run_sync.assert_awaited_once_with(factory, 'test-tenant')
    # 从未触碰 advisory lock
    engine.connection.scalar.assert_not_awaited()


def test_api_lifespan_no_longer_starts_news_sync():
    """FR-1：API 进程不再引用行业资讯同步循环。"""
    import inspect

    import app.main as main_module

    source = inspect.getsource(main_module)
    assert 'run_daily_industry_news_sync' not in source
    assert not hasattr(main_module, 'run_daily_industry_news_sync')


def test_news_worker_entry_uses_session_local_and_default_tenant(monkeypatch):
    """FR-2/FR-6：worker 入口以 SessionLocal 与平台租户配置启动同步循环。

    main() 内部使用 asyncio.run，必须在无事件循环的同步用例中调用。
    """
    import asyncio as aio

    from app.core.config import get_settings
    from app.db import session as db_session
    from app.news import worker as news_worker
    from app.services import industry_news_sync

    run_daily = AsyncMock(side_effect=aio.CancelledError())
    monkeypatch.setattr(industry_news_sync, 'run_daily_industry_news_sync', run_daily)
    tenant_id = get_settings().default_tenant_id

    with pytest.raises(aio.CancelledError):
        news_worker.main()

    assert run_daily.await_count == 1
    args = run_daily.await_args.args
    assert args[0] is db_session.SessionLocal
    assert args[1] == tenant_id


def test_worker_health_probe_accepts_news(monkeypatch):
    """FR-8：news 健康探针可用且不抛错。"""
    from app import worker_health

    monkeypatch.setattr('sys.argv', ['worker_health', 'news'])
    worker_health.main()
