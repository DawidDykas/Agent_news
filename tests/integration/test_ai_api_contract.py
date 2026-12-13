"""Contract details of the AI and alert API endpoints."""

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


async def test_queue_status_splits_backlog_buckets(
    client, auth_cookies, db_engine,
) -> None:
    """The status endpoint partitions every unsummarized article."""
    from app.db.models import Article

    client.cookies.update(auth_cookies)
    response = await client.get("/api/v1/ai/queue-status")

    session = sessionmaker(bind=db_engine)()
    expected = session.query(Article).filter(Article.summary.is_(None)).count()
    session.close()

    assert response.status_code == 200
    data = response.json()
    assert {"remaining", "excluded", "classifying"} <= set(data)
    assert data["remaining"] + data["excluded"] + data["classifying"] == expected
