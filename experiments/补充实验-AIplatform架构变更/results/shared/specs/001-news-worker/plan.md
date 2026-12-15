# Implementation Plan: 行业资讯同步独立 Worker

**Branch**: `001-news-worker` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-news-worker/spec.md`

## Summary

把行业资讯同步（RSS 抓取→翻译→幂等入库）从 FastAPI lifespan 迁出：新增独立 Worker 入口模块 `backend/app/news/worker.py`（`python -m app.news.worker`），在 `docker-compose.yml` 中以 `x-backend-worker` 模板新增 `news-worker` 服务；`backend/app/main.py` 不再启动同步任务。把 `sync_industry_news` 中 advisory lock 的获取从"入库前"前移到"外部抓取与翻译前"，使重叠副本在发起任何外部请求前即跳过本轮。调度行为（启动即同步、08:00 北京时间、15 分钟失败重试）与数据模型完全不变。

## Technical Context

**Language/Version**: Python 3.12（backend，见 `backend/.python-version`）

**Primary Dependencies**: FastAPI（API 侧）、SQLAlchemy 2 async + asyncpg、httpx（RSS 抓取）、asyncio（调度循环）

**Storage**: PostgreSQL（生产，advisory xact lock 互斥）；测试用 aiosqlite 内存库

**Testing**: pytest + pytest-asyncio（`asyncio_mode = "auto"`），替身（monkeypatch/AsyncMock），无网络

**Target Platform**: Docker Compose（Linux 容器），backend 镜像复用

**Performance Goals**: 不适用（行为迁移，无新性能要求）

**Constraints**: API 扩容不再带来同步任务；重叠同步外部抓取次数 = 1；无 schema 变更

**Scale/Scope**: 1 个新入口模块、1 处互斥前移、1 个 Compose 服务、1 处 lifespan 移除；验收测试 1 个新文件

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` 不存在，按仓库约定采用默认门禁：

- 数据一致性：同步仍一次性提交，互斥前移不引入部分写入 → PASS
- 幂等性：沿用既有 tenant/article_id upsert → PASS
- 最小改动：不改 schema、不改 API 路由、不动既有测试 → PASS
- 安全：RSS 抓取既有 SSRF 防护（`_fetch_response` host 校验）保持不变 → PASS

## Project Structure

### Documentation (this feature)

```text
specs/001-news-worker/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── tasks.md
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── main.py                      # 修改：移除 lifespan 中的 news 同步任务（T010）
│   ├── news/
│   │   ├── __init__.py              # 新增（T005）
│   │   └── worker.py                # 新增：Worker 入口，main() + __main__ 守卫（T006）
│   └── services/
│       └── industry_news_sync.py    # 修改：advisory lock 前移到抓取/翻译之前（T007）
└── tests/
    └── test_industry_news_worker_acceptance.py  # 新增：验收测试（测试先行，T004）

docker-compose.yml                  # 修改：新增 news-worker 服务（T008）
```

**Structure Decision**: 沿用现有 backend 单体布局；Worker 与既有 `app.evaluation.worker`、`app.knowledge.worker` 等模块形态一致（可执行模块 + Compose worker 服务），故放在 `backend/app/news/` 而非 services 内，与其他 worker 包平级。

## Key Design Decisions

1. **入口模块**：`backend/app/news/worker.py` 提供 `async def main()` 与 `if __name__ == "__main__": asyncio.run(main())`。`main()` 内部构造 `SessionLocal` 与 `settings.default_tenant_id` 并调用既有 `run_daily_industry_news_sync`，调度循环（启动即同步/08:00/重试）完全复用。
2. **互斥前移**：`sync_industry_news` 改为先开一个数据库会话尝试 `pg_try_advisory_xact_lock(ADVISORY_LOCK_KEY)`；拿到锁才创建 httpx client 抓取并翻译，随后在同一会话 upsert 提交（保持 xact lock 至提交生效）。拿不到锁直接返回 0。非 PostgreSQL 后端跳过互斥（现状降级不变）。锁键 `7_808_260_826` 不变，保证滚动发布期与旧版 API 内同步互斥。
3. **部署**：`docker-compose.yml` 新增 `news-worker`，`<<: *backend-worker`，`command: ["python", "-m", "app.news.worker"]`，健康检查沿用 worker 模板（通用 healthcheck 即可，无需专用 key）。
4. **API 侧**：`main.py` 删除 `run_daily_industry_news_sync` 导入与 `create_task`；资讯读取路由不变。
5. **测试替身策略**：验收测试通过 monkeypatch `_fetch_feeds` / `translate_news_items` 与假会话工厂（伪造 `bind.dialect.name == "postgresql"`、`pg_try_advisory_xact_lock` 结果）驱动生产函数，无网络；`app.news.worker` 尚不存在时在用例内部 `importlib.import_module`，收集期不报错、断言期失败。

## Complexity Tracking

无宪法违规，不适用。
