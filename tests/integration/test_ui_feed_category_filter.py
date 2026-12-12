"""An explicit feed category must not be intersected with the preferences."""

import uuid
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import (
    Article,
    ArticleCategory,
    Category,
    Source,
    SourceStatus,
    SourceType,
    UserPreference,
)
from app.db.repositories.source import SourceRepository
from app.main import app

MARKER = "https://feed-filter.test"


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def filtered_feed(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Filter source",
        url=f"{MARKER}/feed/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
    preferred = Category(name=f"Pref {uuid.uuid4().hex[:8]}")
    selected = Category(name=f"Selected {uuid.uuid4().hex[:8]}")
    session.add_all([preferred, selected])
    session.flush()
    user_id = f"filter-{uuid.uuid4().hex[:8]}"
    session.add(UserPreference(user_id=user_id, category_id=preferred.id, weight=5))
    title = f"Selected article {uuid.uuid4().hex[:8]}"
    article = Article(
        source_id=source_id,
        title=title,
        url=f"{MARKER}/{uuid.uuid4().hex[:8]}",
        fetched_at=datetime.now(UTC),
    )
    session.add(article)
    session.flush()
    session.add(ArticleCategory(article_id=article.id, category_id=selected.id))
    session.commit()
    article_id = str(article.id)
    ids = {
        "user": user_id,
        "category": str(selected.id),
        "title": title,
        "categories": [str(preferred.id), str(selected.id)],
    }
    session.close()
    try:
        yield ids
    finally:
        session = sessionmaker(bind=db_engine)()
        session.execute(
            delete(ArticleCategory).where(ArticleCategory.article_id == article_id),
        )
        session.execute(delete(Article).where(Article.id == article_id))
        session.execute(delete(UserPreference).where(UserPreference.user_id == user_id))
        session.execute(delete(Source).where(Source.id == source_id))
        session.execute(delete(Category).where(Category.id.in_([preferred.id, selected.id])))
        session.commit()
        session.close()


async def test_selected_category_is_not_intersected_with_preferences(
    client, filtered_feed,
) -> None:
    response = await client.get(
        f"/feed/partial?category={filtered_feed['category']}",
        headers={"X-User-ID": filtered_feed["user"]},
    )

    assert response.status_code == 200
    assert filtered_feed["title"] in response.text
