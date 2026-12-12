"""Alert creation must not pile up duplicates for one recurring failure."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import sessionmaker

from app.db.models import Alert, Source, SourceStatus, SourceType
from app.db.repositories.alert import AlertRepository
from app.db.repositories.source import SourceRepository


@pytest.fixture
def alert_source(db_engine):
    session = sessionmaker(bind=db_engine)()
    source = SourceRepository(session).create(
        name="Dedupe source",
        url=f"https://alert-dedupe.test/{uuid.uuid4().hex[:8]}",
        source_type=SourceType.RSS,
        status=SourceStatus.ACTIVE,
        # keep the deployed beat from fetching fake hosts during a test run
        last_fetched_at=datetime.now(UTC),
    )
    source_id = str(source.id)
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


def _create(repo: AlertRepository, source_id: str):
    return repo.create_alert(
        alert_type="processing_error",
        severity="warning",
        message="AI processing failed: OpenAI API key not configured",
        source_id=source_id,
    )


def test_identical_unresolved_alerts_collapse(db_engine, alert_source) -> None:
    session = sessionmaker(bind=db_engine)()
    repo = AlertRepository(session)

    first = _create(repo, alert_source)
    second = _create(repo, alert_source)
    session.commit()

    total = session.execute(
        select(func.count(Alert.id)).where(Alert.source_id == alert_source),
    ).scalar_one()
    assert total == 1
    assert first.id == second.id
    session.close()


def test_resolved_alert_allows_a_new_row(db_engine, alert_source) -> None:
    session = sessionmaker(bind=db_engine)()
    repo = AlertRepository(session)

    first = _create(repo, alert_source)
    session.commit()
    first.is_resolved = True
    first.resolved_at = datetime.now(UTC)
    session.commit()

    second = _create(repo, alert_source)
    session.commit()

    total = session.execute(
        select(func.count(Alert.id)).where(Alert.source_id == alert_source),
    ).scalar_one()
    assert total == 2
    assert first.id != second.id
    session.close()
