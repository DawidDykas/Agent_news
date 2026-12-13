"""Integration tests for the article preference tabs."""

import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.db.models import Article, ArticleCategory, Category, UserPreference
from app.main import app
from tests.integration.worker_test_support import article_url, now


@pytest.fixture
async def client(auth_cookies) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        async_client.cookies.update(auth_cookies)
        yield async_client


async def test_articles_preference_tabs_filter_rows(
    client, auth_cookies, session, source,
) -> None:
    marker = uuid.uuid4().hex[:8]
    preferred = Category(name=f"tab-preferred-{marker}")
    other = Category(name=f"tab-other-{marker}")
    session.add_all([preferred, other])
    session.flush()
    session.add(UserPreference(
        user_id=f"tab-user-{marker}",
        category_id=str(preferred.id),
        weight=5,
    ))
    preferred_article = Article(
        source_id=str(source.id),
        title=f"Preferred tab article {marker}",
        url=article_url(),
        fetched_at=now(),
        ai_classified_at=now(),
    )
    other_article = Article(
        source_id=str(source.id),
        title=f"Excluded tab article {marker}",
        url=article_url(),
        fetched_at=now(),
        ai_classified_at=now(),
    )
    session.add_all([preferred_article, other_article])
    session.flush()
    session.add_all([
        ArticleCategory(
            article_id=str(preferred_article.id),
            category_id=str(preferred.id),
            assigned_by="test",
        ),
        ArticleCategory(
            article_id=str(other_article.id),
            category_id=str(other.id),
            assigned_by="test",
        ),
    ])
    session.commit()
    article_ids = [str(preferred_article.id), str(other_article.id)]
    preferred_title = preferred_article.title
    other_title = other_article.title
    client.cookies.update(auth_cookies)

    try:
        preferred_response = await client.get(
            "/articles/partial?preference=preferred&limit=100",
        )
        assert preferred_response.status_code == 200
        assert preferred_title in preferred_response.text
        assert other_title not in preferred_response.text

        excluded_response = await client.get(
            "/articles/partial?preference=excluded&limit=100",
        )
        assert excluded_response.status_code == 200
        assert other_title in excluded_response.text
        assert preferred_title not in excluded_response.text

        all_response = await client.get("/articles/partial?limit=100")
        assert preferred_title in all_response.text
        assert other_title in all_response.text

        page_response = await client.get("/articles?preference=preferred")
        assert page_response.status_code == 200
        assert 'data-preference-tab="preferred"' in page_response.text

        invalid_response = await client.get("/articles/partial?preference=unknown")
        assert invalid_response.status_code == 422
    finally:
        session.execute(delete(ArticleCategory).where(ArticleCategory.article_id.in_(article_ids)))
        session.execute(delete(Article).where(Article.id.in_(article_ids)))
        session.execute(delete(UserPreference).where(UserPreference.user_id == f"tab-user-{marker}"))
        session.execute(delete(Category).where(Category.id.in_([str(preferred.id), str(other.id)])))
        session.commit()
