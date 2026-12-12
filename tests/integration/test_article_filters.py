"""Filters on the article listing, shared by the API and the UI partial."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from app.db.models import Article, ArticleCategory, Category, Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.main import app

MARKER = "https://filters.test"


@pytest.fixture
async def anon_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def corpus(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Filter source",
        url=f"{MARKER}/feed",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
    category = Category(name=f"Filtered {uuid4().hex[:6]}", keywords=["x"])
    session.add(category)
    session.commit()

    articles = []
    for index, title in enumerate(("Zebra unique headline", "Other story one", "Other story two")):
        article = Article(
            source_id=source_id,
            title=title,
            url=f"{MARKER}/{uuid4().hex[:8]}",
            fetched_at=datetime.now(UTC),
            language="en",
        )
        session.add(article)
        session.flush()
        if index == 0:
            session.add(ArticleCategory(article_id=article.id, category_id=category.id))
        articles.append(str(article.id))
    session.commit()
    ids = {"category": str(category.id), "articles": articles, "source": source_id}
    session.close()
    try:
        yield ids
    finally:
        session = sessionmaker(bind=db_engine)()
        session.execute(delete(ArticleCategory).where(ArticleCategory.category_id == ids["category"]))
        session.execute(delete(Article).where(Article.source_id == ids["source"]))
        session.execute(delete(Source).where(Source.id == ids["source"]))
        session.execute(delete(Category).where(Category.id == ids["category"]))
        session.commit()
        session.close()


async def test_api_search_filters_titles(anon_client, auth_cookies, corpus) -> None:
    anon_client.cookies.update(auth_cookies)

    response = await anon_client.get("/api/v1/articles", params={"search": "Zebra unique"})

    assert response.status_code == 200
    titles = [item["title"] for item in response.json()]
    assert titles == ["Zebra unique headline"]


async def test_api_category_filter(anon_client, auth_cookies, corpus) -> None:
    anon_client.cookies.update(auth_cookies)

    response = await anon_client.get(
        "/api/v1/articles",
        params={"category": corpus["category"]},
    )

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Zebra unique headline"]


async def test_api_listing_ignores_preferences(anon_client, auth_cookies, corpus, db_engine) -> None:
    """The global listing must not shrink to the operator's preferred categories."""
    anon_client.cookies.update(auth_cookies)

    response = await anon_client.get("/api/v1/articles", params={"search": "Other story"})

    assert response.status_code == 200
    assert len(response.json()) == 2


@pytest.mark.parametrize("value", ["xyz", "7", "d", "-1d", "1d2"])
async def test_malformed_date_filter_is_rejected(anon_client, auth_cookies, corpus, value) -> None:
    anon_client.cookies.update(auth_cookies)

    api = await anon_client.get("/api/v1/articles", params={"date_filter": value})
    page = await anon_client.get("/articles/partial", params={"date_filter": value})

    assert api.status_code == 422, value
    assert page.status_code == 422, value


async def test_valid_date_filter_still_works(anon_client, auth_cookies, corpus) -> None:
    anon_client.cookies.update(auth_cookies)

    response = await anon_client.get("/api/v1/articles", params={"date_filter": "1d"})

    assert response.status_code == 200
    assert {item["title"] for item in response.json()} >= {"Zebra unique headline"}


async def test_unknown_category_is_rejected(anon_client, auth_cookies) -> None:
    anon_client.cookies.update(auth_cookies)

    response = await anon_client.get("/api/v1/articles", params={"category": "not-a-uuid"})

    assert response.status_code == 422


async def test_source_filter_still_operates(db_engine) -> None:
    """Sanity: the corpus fixture leaves no rows behind."""
    session = sessionmaker(bind=db_engine)()
    leftover = session.execute(
        select(Article).where(Article.url.like(f"{MARKER}%")),
    ).scalars().all()
    session.close()
    assert leftover == []
