# Phase 0 Research: durable-news

## Decision 1: 持久队列实现方式

- **Decision**: 使用 PostgreSQL 表 `aip_content.industry_news_jobs` 自研轻量队列（状态字段 + 租约令牌 + 租约到期时间 + 领取计数），不引入 Celery/RQ 等外部组件。
- **Rationale**: BRIEF 明确要求"进入 PostgreSQL 持久队列"，且项目已有多个租约式 claim 表（如 `0035_content_generation_consumer_claims.py`、`0042_embedding_claim_leases.py`），模式成熟；项目测试已全面使用本地替身，外部队列会破坏该约定。
- **Alternatives considered**: Celery + Redis（引入新依赖与真实服务，违反测试替身约束）；pg_cron（依赖数据库扩展，多租户去重逻辑不好放）。

## Decision 2: 租约与重试参数

- **Decision**: 租约 5 分钟；失败后 15 分钟可重试；同一任务最多 3 次领取；第三次租约到期进入终止失败（`failed_final` 语义，状态接口显示为 `failed`）。
- **Rationale**: 均为 BRIEF 硬性约定，直接采纳。
- **Alternatives considered**: 无。

## Decision 3: 业务日期去重口径

- **Decision**: 业务日期取 `now` 换算成 Asia/Shanghai（UTC+8）后的日历日期；唯一键为 `(tenant_id, business_date)`。
- **Rationale**: BRIEF 要求"按租户与北京时间的业务日期去重"；现有 `seconds_until_next_run` 已按北京时间 08:00 运行，口径一致。
- **Alternatives considered**: UTC 日期（与既有 08:00 北京时间调度口径不一致）。

## Decision 4: 测试替身策略

- **Decision**: 队列测试用内存 SQLite（`sqlite+aiosqlite:///:memory:`）+ `schema_translate_map={'aip_content': None}`，队列表结构直接以模型 `__table__.create` 建立；HTTP 测试用 `httpx.AsyncClient(transport=ASGITransport(app=app))` + `dependency_overrides` 注入租户；Worker 迁移/部署用读取 `docker-compose.yml` 与 `app/main.py` 源码的文件级断言。
- **Rationale**: 与 `backend/tests/test_industry_news_sync.py` 既有模式一致；不需要真实 PostgreSQL、RSS 或本机凭据。
- **Alternatives considered**: 起 PostgreSQL 容器（违反"不访问真实服务"约束）。

## Decision 5: 部署形态

- **Decision**: `docker-compose.yml` 新增 `industry-news-worker` 服务，复用 backend 镜像，入口为执行 `run_worker_cycle` 循环的命令；`app/main.py` 移除 `run_daily_industry_news_sync` 的启动任务。
- **Rationale**: BRIEF 要求迁出 API 进程；复用镜像免新增构建产物。
- **Alternatives considered**: 独立 Dockerfile（多余构建物，不必要）。
