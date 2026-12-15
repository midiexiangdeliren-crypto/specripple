"""Give the PostgreSQL identity column its SQLite equivalent in test DDL only."""
from sqlalchemy import Integer

from app.models.content import ContentIndustryArticle


def pytest_configure(config):
    article_id = ContentIndustryArticle.__table__.c.id
    article_id.type = article_id.type.with_variant(Integer(), "sqlite")
