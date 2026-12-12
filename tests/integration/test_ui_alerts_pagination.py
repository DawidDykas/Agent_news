"""Integration test for the paginated alerts table."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Alert, Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.main import app


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def many_alerts(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Paged alerts source",
        url=f"https://alerts-paging.test/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
    for index in range(25):
        session.add(
            Alert(
                alert_type="processing_error",
                severity="warning",
                message=f"Paged alert {index}",
                source_id=source_id,
                created_at=datetime.now(UTC) - timedelta(minutes=index),
            ),
        )
    session.commit()
    session.close()
    try:
        yield source_id
    finally:
        session = sessionmaker(bind=db_engine)()
        session.execute(delete(Alert).where(Alert.source_id == source_id))
        session.execute(delete(Source).where(Source.id == source_id))
        session.commit()
        session.close()


async def test_second_page_is_reachable(client, many_alerts) -> None:
    first = await client.get("/alerts/partial?limit=20&offset=0")
    second = await client.get("/alerts/partial?limit=20&offset=20")

    assert first.status_code == 200
    assert second.status_code == 200
    assert "offset=20" in first.text
    assert "offset=40" in second.text
    assert "offset=0" in second.text
    assert "Paged alert 24" in second.text
