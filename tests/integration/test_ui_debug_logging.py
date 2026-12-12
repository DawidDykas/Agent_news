"""The debug traces are actually emitted on the hot paths."""

import logging
import uuid
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Article, Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.main import app

MARKER = "https://debug-log.test"


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def polled_article(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Debug source",
        url=f"{MARKER}/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
    article = Article(
        source_id=source_id,
        title="Debug article",
        url=f"{MARKER}/article/{uuid.uuid4().hex[:8]}",
        fetched_at=datetime.now(UTC),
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


async def test_summary_poll_logs_its_state(client, polled_article, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="app.api.ui_routes")

    response = await client.get(f"/articles/{polled_article}/summary")

    assert response.status_code == 200
    assert f"Summary poll for article {polled_article}: pending" in caplog.text


async def test_alerts_page_logs_the_effective_filters(client, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="app.api.ui_routes")

    response = await client.get("/alerts?status=unresolved&severity=critical")

    assert response.status_code == 200
    assert "Rendered alerts page" in caplog.text
    assert "'unresolved'" in caplog.text
    assert "'critical'" in caplog.text
