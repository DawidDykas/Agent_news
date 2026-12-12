"""Integration tests for the asynchronous article processing flow."""

import uuid
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Article, Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.main import app
from app.ui.csrf import COOKIE_NAME
from app.workers.tasks import ai as ai_tasks

MARKER = "https://article-process.test"


async def _csrf_headers(client: AsyncClient) -> dict[str, str]:
    await client.get("/dashboard")
    return {"X-CSRF-Token": client.cookies[COOKIE_NAME]}


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def queued_article(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Process source",
        url=f"{MARKER}/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
    article = Article(
        source_id=source_id,
        title="Article to process",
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


async def test_process_enqueues_and_returns_a_polling_fragment(
    client, queued_article, monkeypatch,
) -> None:
    calls: list[tuple[str, bool]] = []

    class _Stub:
        @staticmethod
        def delay(article_id: str, force: bool = False) -> None:
            calls.append((article_id, force))

    monkeypatch.setattr(ai_tasks, "process_article", _Stub)

    response = await client.post(
        f"/articles/{queued_article}/process",
        headers=await _csrf_headers(client),
    )

    assert response.status_code == 200
    assert calls == [(queued_article, True)]
    assert f'hx-get="/articles/{queued_article}/summary"' in response.text
    assert "hx-trigger=\"load delay:2s\"" in response.text


async def test_summary_endpoint_keeps_polling_until_a_summary_exists(
    client, queued_article,
) -> None:
    response = await client.get(f"/articles/{queued_article}/summary")

    assert response.status_code == 200
    assert f'hx-get="/articles/{queued_article}/summary"' in response.text
