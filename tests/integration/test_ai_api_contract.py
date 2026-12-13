"""Contract details of the AI and alert API endpoints."""

import uuid
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db.models import AppSetting
from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


async def test_resolve_accepts_an_empty_body(client, auth_cookies, db_engine) -> None:
    from app.db.models import Alert, AlertSeverity, AlertType

    session = sessionmaker(bind=db_engine)()
    alert = Alert(
        alert_type=AlertType.PROCESSING_ERROR,
        severity=AlertSeverity.WARNING,
        message="resolve-contract",
    )
    session.add(alert)
    session.commit()
    alert_id = str(alert.id)
    session.close()
    client.cookies.update(auth_cookies)

    try:
        response = await client.post(f"/api/v1/alerts/{alert_id}/resolve")

        assert response.status_code == 200
        assert response.json()["is_resolved"] is True
    finally:
        from sqlalchemy import delete

        session = sessionmaker(bind=db_engine)()
        session.execute(delete(Alert).where(Alert.id == alert_id))
        session.commit()
        session.close()


async def test_providers_reports_the_stored_default(client, auth_cookies, db_engine) -> None:
    session = sessionmaker(bind=db_engine)()
    previous = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(
                AppSetting.key.in_(("ai.default_provider", "ai.default_model")),
            ),
        ).scalars()
    }
    session.close()
    client.cookies.update(auth_cookies)

    try:
        response = await client.get("/api/v1/ai/providers")

        assert response.status_code == 200
        default = response.json()["default"]
        assert default["provider"] == previous.get("ai.default_provider", "openai")
        assert default["model"] == previous.get("ai.default_model", "gpt-4o")
    finally:
        session = sessionmaker(bind=db_engine)()
        for key, value in previous.items():
            row = session.get(AppSetting, key)
            if row:
                row.value = value
        session.commit()
        session.close()


def test_queue_status_only_counts_eligible_categories(
    db_engine, admin_user_id, source,
) -> None:
    """Articles outside every preference are not reported as queued work."""
    from app.db.models import Article, ArticleCategory, Category, UserPreference
    from app.services.article_queue import count_articles_awaiting_summary

    session = sessionmaker(bind=db_engine)()
    baseline = count_articles_awaiting_summary(session)
    marker = uuid.uuid4().hex[:8]
    preferred = Category(name=f"queue-preferred-{marker}")
    other = Category(name=f"queue-other-{marker}")
    session.add_all([preferred, other])
    session.flush()
    session.add(UserPreference(
        user_id=admin_user_id, category_id=str(preferred.id), weight=5,
    ))
    articles = [
        Article(
            source_id=str(source.id),
            title=f"Preferred {marker}",
            url=f"https://example.test/{marker}/preferred",
            content="body",
            fetched_at=datetime.now(UTC),
        ),
        Article(
            source_id=str(source.id),
            title=f"Other {marker}",
            url=f"https://example.test/{marker}/other",
            content="body",
            fetched_at=datetime.now(UTC),
        ),
    ]
    session.add_all(articles)
    session.flush()
    session.add_all([
        ArticleCategory(
            article_id=str(articles[0].id), category_id=str(preferred.id), assigned_by="test",
        ),
        ArticleCategory(
            article_id=str(articles[1].id), category_id=str(other.id), assigned_by="test",
        ),
    ])
    session.flush()
    try:
        assert count_articles_awaiting_summary(session) == baseline + 1
    finally:
        session.rollback()
        session.close()
