# Quickstart Validation: durable-news

本地验证全部使用替身，不启动真实服务。

## 前置条件

- backend 测试环境可运行 pytest（调度器统一执行测试）。
- 无需 PostgreSQL、无需外网 RSS、无需本机凭据。

## 运行验收测试

```bash
cd backend
pytest tests/test_durable_news_acceptance.py -v
```

预期（功能实现后全部通过；实现前为测试阶段失败，收集不报错）：

1. `test_worker_service_defined_and_api_loop_removed` — compose 存在 `industry-news-worker` 服务，`app/main.py` 不再启动 `run_daily_industry_news_sync`。
2. `test_enqueue_daily_job_dedupes_by_tenant_and_business_date` — 同租户同业务日期重复入队返回同一任务 ID。
3. `test_claim_job_is_exclusive_and_returns_lease_token` — 领取返回 `job_id`+`lease_token`，第二副本领不到。
4. `test_finish_job_settles_success_and_rejects_stale_lease` — 成功结算 True；旧租约结算 False 且不覆盖新租约。
5. `test_failed_job_retries_then_reaches_terminal_failure` — 失败 15 分钟后可重领；第 3 次租约到期后终止失败。
6. `test_worker_cycle_claims_commits_then_syncs_and_finishes` — `run_worker_cycle` 先提交领取、再同步、按结果结算。
7. `test_sync_status_endpoint_states_and_tenant_isolation` — 状态接口 envelope、五种状态、租户隔离、`lastSucceededAt` 保留。
8. `test_news_routes_unaffected_when_status_query_fails` — 状态查询失败时资讯列表/详情照常返回。

## 参照

- 队列语义：`data-model.md`
- HTTP 契约：`contracts/sync-status.md`
