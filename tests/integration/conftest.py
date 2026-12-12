"""Shared fixtures for worker-pipeline integration tests."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Category, Source, SourceStatus, SourceType, UserPreference
from app.db.repositories.source import SourceRepository
from app.workers.tasks import ai as ai_tasks
from tests.integration.worker_test_support import MARKER


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(bind=db_engine)


@pytest.fixture
def session(session_factory):
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def source(session):
    marker = uuid.uuid4().hex[:8]
    created = SourceRepository(session).create(
        name=f"Worker {marker}",
        url=f"{MARKER}/rss/{marker}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    session.commit()
    return created


@pytest.fixture
def summarize_calls(monkeypatch):
    calls: list[dict] = []

    async def fake_summarize(title, content, **kwargs):
        calls.append({"title": title, **kwargs})
        return {"summary": "Generated", "key_points": [], "sentiment": "neutral"}

    monkeypatch.setattr(ai_tasks, "summarize_article", fake_summarize)
    return calls


@pytest.fixture(autouse=True)
def cleanup_rows(db_engine):
    yield
    session = sessionmaker(bind=db_engine)()
    try:
        session.execute(delete(Source).where(Source.url.like(f"{MARKER}%")))
        session.execute(delete(Category).where(Category.name.like("worker-test-%")))
        session.execute(delete(UserPreference).where(UserPreference.user_id.like("worker-test-%")))
        session.commit()
    finally:
        session.close()
