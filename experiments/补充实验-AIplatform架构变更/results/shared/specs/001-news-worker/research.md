# Phase 0 Research: 行业资讯同步独立 Worker

## R1: Worker 入口形态

**Decision**: 新增 `backend/app/news/worker.py`，`async def main()` + `if __name__ == "__main__"` 守卫，`python -m app.news.worker` 运行。

**Rationale**: 与仓库既有 worker 模块（`app/evaluation/worker.py`、`app/knowledge/worker.py`、`app/artifact/worker.py`）形态一致，Compose 中均以 `python -m app.<pkg>.worker` 启动。调度循环复用 `run_daily_industry_news_sync`（其行为已有 `backend/tests/test_industry_news_schedule.py` 覆盖：启动即同步、900s 重试、08:00 调度、CancelledError 直通）。

**Alternatives considered**: 放在 `app/services/` 内（与现有同步代码同包）——被否，其他 worker 均为独立包；新建独立镜像——被否，无需新依赖。

## R2: 互斥前移方案

**Decision**: `sync_industry_news` 重排为：① 打开会话，PostgreSQL 时 `pg_try_advisory_xact_lock(ADVISORY_LOCK_KEY)` 抢锁；② 失败 → rollback、返回 0；③ 成功 → 同一会话内完成抓取（httpx）、翻译、`upsert_articles`、commit（xact lock 随提交释放）。

**Rationale**: 现状锁在 `_fetch_feeds` 与翻译之后才获取（`industry_news_sync.py:507-524`），重叠副本会重复抓取与翻译后才在写入前退让——正是 BRIEF 描述的缺陷。advisory xact lock 跨进程有效，锁键不变可与旧版并存互斥。SQLite 测试库 `dialect.name != "postgresql"` 时跳过互斥，保持现有降级。

**Alternatives considered**: Redis 锁——被否，引入新依赖与失效语义；保持锁位置仅靠 Worker 单副本——被否，BRIEF 明确要求重叠时"同一批同步只能有一个执行外部抓取和翻译"。

## R3: 部署形态

**Decision**: `docker-compose.yml` 新增：

```yaml
news-worker:
  <<: *backend-worker
  command: ["python", "-m", "app.news.worker"]
```

**Rationale**: 完全复用 `x-backend-worker` 锚（同镜像、同环境、同 secrets、migration 后启动、通用 healthcheck）。API 侧 `main.py` 移除 `run_daily_industry_news_sync` 导入与 `create_task`。

**Alternatives considered**: 专用 healthcheck key（如 `app.worker_health news`）——被否，属可选增强，验收不依赖。

## R4: 验收测试替身策略

**Decision**: 单文件 `backend/tests/test_industry_news_worker_acceptance.py`：
- 部署断言用文本读取 `docker-compose.yml` / `app/main.py`（不引入 PyYAML）；
- Worker 入口用例内 `importlib.import_module("app.news.worker")`（模块缺失时在断言期失败，收集期正常）；
- 重叠互斥用假会话工厂（`bind.dialect.name == "postgresql"`，`scalar` 返回锁结果）+ monkeypatch `_fetch_feeds`/`translate_news_items`，断言未获锁时抓取零次。

**Rationale**: 无网络、无真实服务、不动既有源码即可收集；pytest `asyncio_mode=auto` 下 async 用例无需装饰器。

**Alternatives considered**: aiosqlite 内存库跑完整同步——被否，SQLite 分支跳过互斥，无法验收"抢锁在抓取前"；真起 PostgreSQL——被否，需外部基础设施。
