"""Integration tests for the feed pager inside the HTMX partial."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Article, Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.main import app

MARKER = "https://feed-pager.test"


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def paged_articles(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Pager source",
        url=f"{MARKER}/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    now = datetime.now(UTC)
    for index in range(25):
        session.add(
            Article(
                source_id=str(source.id),
                title=f"Pager article {index}",
                url=f"{MARKER}/article/{uuid.uuid4().hex[:8]}",
                fetched_at=now,
                published_at=now - timedelta(minutes=index),
            ),
        )
    session.commit()
    try:
        yield source
    finally:
        session.execute(delete(Source).where(Source.id == source.id))
        session.commit()
        session.close()


async def test_partial_renders_the_pager_for_the_requested_page(
    client, paged_articles,
) -> None:
    headers = {"X-User-ID": f"pager-{uuid.uuid4().hex[:8]}"}

    first = await client.get("/feed/partial?limit=20&offset=0", headers=headers)
    second = await client.get("/feed/partial?limit=20&offset=20", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert "Pokazano 1 - 20" in first.text
    assert "offset=20" in first.text
    assert "Pokazano 21 - 40" in second.text
    assert "offset=40" in second.text
    assert "offset=0" in second.text
