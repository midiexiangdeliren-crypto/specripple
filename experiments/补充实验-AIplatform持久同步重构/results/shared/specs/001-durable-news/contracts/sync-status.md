# Contract: GET /api/v1/content/industry-news/sync-status

鉴权：沿用项目现有 `get_current_user` 依赖（租户来自当前用户上下文）。

## 请求

`GET /api/v1/content/industry-news/sync-status`，无查询参数。

## 响应 200

标准 envelope，`data` 内容：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "state": "idle",
    "lastSucceededAt": null
  }
}
```

- `state`：`idle` | `queued` | `running` | `succeeded` | `failed`
- `lastSucceededAt`：UTC 时间字符串（如 `2026-12-05T00:08:00Z`）或 null

## 行为规则

1. 只返回当前租户的任务状态（租户隔离）。
2. 当天无任务记录 → `state = "idle"`，`lastSucceededAt = null`。
3. 任务处于 `queued`/`running`/`succeeded`/`failed` 时对应返回；终止失败在接口上表现为 `failed`。
4. 当天失败但历史成功 → `state = "failed"` 且 `lastSucceededAt` 仍为旧的 UTC 时间字符串。
5. 状态查询失败（队列表缺失、数据库异常等）不得影响资讯轮播、列表、详情接口的既有契约。

## 关联用户故事

- US3（P2）验收场景 1–5。
