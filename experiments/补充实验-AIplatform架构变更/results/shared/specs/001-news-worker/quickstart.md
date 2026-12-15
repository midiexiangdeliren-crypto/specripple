# Quickstart: 行业资讯同步独立 Worker 验证

## 前置

- Python 3.12、uv（或已安装 backend dev 依赖组：pytest、pytest-asyncio、aiosqlite）
- 在 `backend/` 目录下运行 pytest（pyproject 已设 `pythonpath=["."]`、`testpaths=["tests"]`）

## 运行验收测试（测试先行，实现前应红）

```bash
cd backend
uv run pytest tests/test_industry_news_worker_acceptance.py -v
```

预期（实现前）：收集成功，`test_compose_defines_news_worker_service`、`test_api_lifespan_does_not_start_news_sync`、`test_worker_module_is_runnable_entrypoint`、`test_sync_lock_gates_external_fetch_before_overlap` 等在断言阶段失败；实现完成后全部通过。

## 全量回归（不得破坏既有测试）

```bash
cd backend
uv run pytest tests/test_industry_news_schedule.py tests/test_industry_news_sync.py tests/test_industry_news_translation.py tests/test_industry_news_sources.py tests/test_industry_news_worker_acceptance.py -v
```

## 本地冒烟（可选，真实进程形态、无外部服务验证）

```bash
cd backend
python -c "import importlib.util; print(bool(importlib.util.find_spec('app.news.worker')))"
```

预期：`True`（Worker 入口模块存在且可被进程导入）。
