# Data Model: 行业资讯同步独立 Worker

**结论：无 schema 变更。** 本特性是运行时职责迁移，不新增、不修改任何表。

## 既有实体（沿用）

- **ContentIndustryArticle**（`backend/app/models/content.py`）
  - 唯一键：`(tenant_id, article_id)`，`article_id = "news_" + sha256(link)[:32]`
  - 幂等 upsert：已存中文译文不被英文原文覆盖（`upsert_articles` 既有逻辑）
  - 状态：`status = "published"`

## 行为概念（非持久化）

- **同步互斥权**：PostgreSQL advisory xact lock，键 `7808260826`（沿用），覆盖范围从"入库前"扩大到"外部抓取+翻译之前"；随事务提交/回滚释放。
