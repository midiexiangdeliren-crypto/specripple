"""验收测试：行业资讯同步迁到独立 Worker（specs/001-news-worker）。

测试优先（speckit-implement）：实现完成前这些用例应收集成功但在断言阶段失败。
全部使用替身与文本读取，不发起网络请求、不依赖真实服务，不修改既有源码。

覆盖的生产入口：
- docker-compose.yml 的 news-worker 服务（部署职责）
- backend/app/main.py lifespan（API 不再启动同步）
- backend/app/news/worker.py（独立进程入口）
- backend/app/services/industry_news_sync.py 的 sync_industry_news（重叠同步互斥前移）
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"
MAIN_PY = REPO_ROOT / "backend" / "app" / "main.py"

from app.core.config import get_settings
from app.services import industry_news_sync as news_sync

WORKER_MODULE = "app.news.worker"


def _import_worker_module():
    """用例内导入尚不存在的新模块：收集期不报错，断言期失败。"""
    return importlib.import_module(WORKER_MODULE)


# ---------------------------------------------------------------------------
# US1/US2：部署与进程职责
# ---------------------------------------------------------------------------


def test_compose_defines_news_worker_service():
    """docker-compose.yml 定义独立 news-worker 服务，命令为 python -m app.news.worker。"""
    text = COMPOSE_FILE.read_text(encoding="utf-8")
    assert "news-worker:" in text, "docker-compose.yml 缺少独立的 news-worker 服务"
    assert (
        'python", "-m", "app.news.worker' in text
        or "python -m app.news.worker" in text
    ), "news-worker 服务必须以 python -m app.news.worker 作为生产入口"


def test_api_lifespan_does_not_start_news_sync():
    """API lifespan 不再启动行业资讯同步循环（扩容 API 不产生同步任务）。"""
    source = MAIN_PY.read_text(encoding="utf-8")
    assert (
        "run_daily_industry_news_sync" not in source
    ), "backend/app/main.py 仍引用 run_daily_industry_news_sync，同步未迁出 API"
    # API 应用本身仍可正常构建（读取资讯的行为不变）。
    import app.main as app_main

    assert app_main.app is not None


def test_worker_module_is_runnable_entrypoint():
    """Worker 提供独立可执行入口：main() 协程 + __main__ 守卫。"""
    module = _import_worker_module()
    assert importlib.util.find_spec(WORKER_MODULE) is not None
    main = getattr(module, "main", None)
    assert main is not None, "app.news.worker 缺少 main() 入口"
    assert asyncio.iscoroutinefunction(main), "main() 必须是协程函数"
    worker_source = Path(module.__file__).read_text(encoding="utf-8")
    assert '__name__ == "__main__"' in worker_source, "Worker 模块缺少 __main__ 守卫"
    assert "asyncio.run(" in worker_source, "Worker 模块应通过 asyncio.run(main()) 启动"


# ---------------------------------------------------------------------------
# US3：重叠同步互斥前移（拿不到互斥权就零外部请求）
# ---------------------------------------------------------------------------


class _FakeSession:
    """替身数据库会话：可配置 advisory lock 结果，记录 upsert 交互。"""

    def __init__(self, lock_acquired: bool) -> None:
        self.lock_acquired = lock_acquired
        self.added: list[object] = []
        self.committed = False
        self._scalar_calls = 0

    @property
    def bind(self) -> SimpleNamespace:
        return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

    async def scalar(self, stmt, params=None):
        # 第一次 scalar 视为 advisory lock 查询；后续（upsert 的 select）返回 None。
        self._scalar_calls += 1
        if self._scalar_calls == 1:
            return self.lock_acquired
        return None

    def add(self, obj) -> None:
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    @asynccontextmanager
    async def _ctx(self):
        yield self

    def __call__(self):  # 充当 session_factory
        return self._ctx()


def _article() -> dict:
    from datetime import UTC, datetime

    return {
        "article_id": "news_test_overlap",
        "title": "Overlap gate case",
        "summary": "summary",
        "body_markdown": "body",
        "_body_fetched": True,
        "source_name": "Test",
        "detail_url": "https://example.com/a",
        "published_at": datetime(2026, 12, 6, tzinfo=UTC),
    }


async def test_sync_lock_gates_external_fetch_before_overlap(monkeypatch):
    """未获互斥权的副本在发起任何外部抓取之前跳过本轮：零抓取、零翻译。"""
    fetch_feeds = AsyncMock(return_value=[])
    translate = AsyncMock(side_effect=lambda items, translator: items)
    monkeypatch.setattr(news_sync, "_fetch_feeds", fetch_feeds)
    monkeypatch.setattr(news_sync, "translate_news_items", translate)

    lost = _FakeSession(lock_acquired=False)
    changed = await news_sync.sync_industry_news(lost, "test-tenant")

    assert changed == 0, "未获互斥权的副本不应入库"
    # 互斥必须覆盖外部抓取：拿不到锁就不能发起抓取与翻译。
    fetch_feeds.assert_not_awaited()
    translate.assert_not_awaited()


async def test_sync_winner_performs_fetch_exactly_once(monkeypatch):
    """获互斥权的副本恰执行一次外部抓取并完成幂等入库。"""
    fetch_feeds = AsyncMock(return_value=[_article()])
    translate = AsyncMock(side_effect=lambda items, translator: items)
    monkeypatch.setattr(news_sync, "_fetch_feeds", fetch_feeds)
    monkeypatch.setattr(news_sync, "translate_news_items", translate)

    won = _FakeSession(lock_acquired=True)
    changed = await news_sync.sync_industry_news(won, "test-tenant")

    assert changed == 1
    fetch_feeds.assert_awaited_once()
    translate.assert_awaited_once()
    assert won.committed, "获锁副本应完成一次性提交"
    assert len(won.added) == 1


# ---------------------------------------------------------------------------
# US4：Worker 入口复用调度循环（异常/取消语义由既有循环承担）
# ---------------------------------------------------------------------------


async def test_worker_main_reuses_daily_schedule_loop(monkeypatch):
    """worker.main() 以会话工厂与平台租户参数委托 run_daily_industry_news_sync。"""
    module = _import_worker_module()
    delegate = AsyncMock(side_effect=asyncio.CancelledError())
    sentinel_factory = object()
    monkeypatch.setattr(module, "run_daily_industry_news_sync", delegate)
    monkeypatch.setattr(module, "SessionLocal", sentinel_factory)

    with __import__("pytest").raises(asyncio.CancelledError):
        await module.main()

    delegate.assert_awaited_once()
    args = delegate.await_args.args
    assert args[0] is sentinel_factory, "main() 必须把数据库会话工厂传给调度循环"
    assert args[1] == get_settings().default_tenant_id, "main() 必须沿用平台租户配置"
