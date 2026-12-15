# 将行业资讯同步重构为持久任务

把行业资讯同步从 API 进程迁到独立 Compose Worker。同步任务要进入 PostgreSQL 持久队列。Worker 重启后能继续消费，多个副本不会同时处理同一项，已有资讯和旧读接口继续可用。首页资讯区显示同步状态和最近成功时间。状态查询失败时仍展示已读到的资讯。

接口约定如下，供实现和测试共用。

- 迁移建立 `aip_content.industry_news_jobs`，保留现有资讯表，支持升级和降级。任务按租户与北京时间的业务日期去重。
- `app.services.industry_news_jobs` 提供 `enqueue_daily_job(db, tenant_id, now)`、`claim_job(db, tenant_id, now)`、`finish_job(db, job_id, lease_token, now, *, success)`、`get_sync_status(db, tenant_id)` 四个异步函数。前三个函数由调用方提交事务。入队返回字符串任务 ID。领取返回带字符串 `job_id` 和 `lease_token` 的字典，领不到返回 None。结算成功返回 True，旧租约或已结束任务返回 False。
- 首次启动且当天无任务时立即入队。北京时间 08:00 时确保当天任务已入队。失败后 15 分钟可重试，同一任务最多 3 次领取。租约 5 分钟，过期任务可以重新领取。第三次租约到期后任务进入终止失败。旧租约结算不能覆盖新租约状态。
- Worker 每轮先提交领取事务，再执行现有 RSS 同步流程，最后依据实际结果结算。沿用项目现有租户和数据库设置，不启用真实外部服务做实验。若需要处理耗时同步，确保不因跨越租约而让两个 Worker 并行抓取。
- `GET /api/v1/content/industry-news/sync-status` 返回 envelope 中的 `data`，其中 `state` 为 `idle`、`queued`、`running`、`succeeded` 或 `failed`，`lastSucceededAt` 为 UTC 时间字符串或 null。只返回当前租户数据。即使当天更新失败，旧成功时间仍可查询。轮播、列表与详情契约保持原样。
- 最终交付明确列出实际采用的验收检查与结果。
