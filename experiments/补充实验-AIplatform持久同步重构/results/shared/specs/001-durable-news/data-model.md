# Phase 1 Data Model: durable-news

## Entity: 行业资讯任务（industry_news_jobs）

Schema: `aip_content`；表名：`industry_news_jobs`。由新迁移建立，`downgrade` 删除该表（保留 `content_industry_article` 不动）。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | 字符串主键 | NOT NULL | 任务 ID（入队返回的字符串） |
| tenant_id | 字符串 | NOT NULL | 租户 |
| business_date | 日期 | NOT NULL | 北京时间业务日期 |
| state | 字符串枚举 | NOT NULL | `queued` / `running` / `succeeded` / `failed`（含终止失败） |
| attempt_count | 整数 | NOT NULL, 默认 0 | 已领取次数，最多 3 |
| lease_token | 字符串 | NULL | 当前租约令牌；无活跃租约时为 NULL |
| lease_expires_at | 时间戳（UTC） | NULL | 租约到期时间（5 分钟） |
| next_retry_at | 时间戳（UTC） | NULL | 失败后 15 分钟可重试的时间 |
| last_succeeded_at | 时间戳（UTC） | NULL | 最近一次成功结算时间 |
| created_at / updated_at | 时间戳（UTC） | NOT NULL | 审计字段 |

约束与规则：

- **唯一键**：`(tenant_id, business_date)` — 同租户同业务日期仅一个当日任务（FR-002）。
- **状态迁移**：
  - 入队 → `queued`（已有当日任务则复用，不新建）。
  - `queued`（或租约过期的 `running`）→ 领取 → `running`（新 `lease_token`、`lease_expires_at = now + 5min`、`attempt_count + 1`）。
  - `running` → 结算成功 → `succeeded`（`last_succeeded_at = now`）。
  - `running` → 结算失败 → `queued`（`next_retry_at = now + 15min`，`attempt_count < 3`）或终止失败（`attempt_count` 达 3 后租约到期）。
  - 结算时 `lease_token` 与当前租约不符或任务已结束 → 返回 False，不做任何状态变更（FR-007）。
- **领取互斥**：同一任务只有一个活跃租约；第二个副本领取同一任务返回 None。
- **重领条件**：`running` 且 `lease_expires_at <= now`，或 `queued` 且（`next_retry_at` 为 NULL 或 `<= now`）。

## Entity: 行业资讯文章（既有，不变）

`aip_content.content_industry_article` 保持现有结构；仍由现有 RSS 同步流程（`app.services.industry_news_sync.sync_industry_news` / `upsert_articles`）写入，只是调用方从 API 进程循环改为 Worker。

## 映射到 User Stories

- US1（P1）：industry_news_jobs 全部状态迁移与函数语义。
- US2（P1）：Worker 部署形态（compose 服务、main.py 移除内嵌循环）、`run_worker_cycle` 的"领取提交 → 同步 → 结算"顺序。
- US3（P2）：`get_sync_status` 的状态/`lastSucceededAt`/租户隔离；sync-status 路由与降级展示。
