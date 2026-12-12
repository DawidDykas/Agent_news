"""Shared fixtures for worker-pipeline integration tests."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.auth.passwords import hash_password
from app.auth.session import get_codec
from app.db.models import Category, Source, SourceStatus, SourceType, UserPreference
from app.db.models.user import User
from app.db.repositories.source import SourceRepository
from app.db.repositories.user import UserRepository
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


TEST_ADMIN_USERNAME = "pytest-admin"


@pytest.fixture(scope="session")
def admin_user_id(db_engine):
    """Create one operator account for the whole suite."""
    factory = sessionmaker(bind=db_engine)
    session = factory()
    repo = UserRepository(session)
    user = repo.get_by_username(TEST_ADMIN_USERNAME)
    if user is None:
        user = repo.create_user(
            username=TEST_ADMIN_USERNAME,
            password_hash=hash_password("pytest-password-123"),
        )
    session.commit()
    identifier = str(user.id)
    session.close()
    try:
        yield identifier
    finally:
        session = factory()
        session.execute(delete(User).where(User.id == identifier))
        session.commit()
        session.close()


@pytest.fixture
def auth_cookies(admin_user_id):
    """Return a valid session cookie for the suite account."""
    codec = get_codec()
    return {codec.cookie_name: codec.dumps(admin_user_id)}
