"""Integration tests for the dashboard counters."""

import asyncio
import os
import time
from datetime import UTC, datetime, timedelta

from app.api.ui_routes import get_dashboard_stats
from app.db.models import Article
from tests.integration.worker_test_support import article_url


def _articles_24h(session) -> int:
    return asyncio.run(get_dashboard_stats(session)).articles_24h


def test_dashboard_window_is_computed_in_utc(session, source) -> None:
    original_tz = os.environ.get("TZ")
    os.environ["TZ"] = "Europe/Warsaw"
    time.tzset()
    try:
        before = _articles_24h(session)
        session.add_all(
            [
                Article(
                    source_id=str(source.id),
                    title="Recent",
                    url=article_url(),
                    fetched_at=datetime.now(UTC) - timedelta(hours=23, minutes=30),
                ),
                Article(
                    source_id=str(source.id),
                    title="Stale",
                    url=article_url(),
                    fetched_at=datetime.now(UTC) - timedelta(hours=24, minutes=30),
                ),
            ],
        )
        session.commit()
        after = _articles_24h(session)
    finally:
        if original_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = original_tz
        time.tzset()

    assert after - before == 1
