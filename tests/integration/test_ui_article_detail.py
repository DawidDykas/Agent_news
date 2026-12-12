"""Integration test for the article detail page rendering."""

import re
import uuid
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Article, Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.main import app

MICROSECONDS = re.compile(r"\d{2}:\d{2}:\d{2}\.\d+")


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def detail_article(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Detail source",
        url=f"https://detail-page.test/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
    article = Article(
        source_id=source_id,
        title="Detail article",
        url=f"https://detail-page.test/article/{uuid.uuid4().hex[:8]}",
        content="Body",
        fetched_at=datetime(2026, 12, 6, 12, 25, 44, 576697, tzinfo=UTC),
    )
    session.add(article)
    session.commit()
    article_id = str(article.id)
    session.close()
    try:
        yield article_id
    finally:
        session = sessionmaker(bind=db_engine)()
        session.execute(delete(Article).where(Article.source_id == source_id))
        session.execute(delete(Source).where(Source.id == source_id))
        session.commit()
        session.close()


async def test_header_timestamp_has_no_microseconds(client, detail_article) -> None:
    response = await client.get(f"/articles/{detail_article}")

    assert response.status_code == 200
    assert "2026-12-06 12:25" in response.text
    assert not MICROSECONDS.search(response.text)
