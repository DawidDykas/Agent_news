"""Scraper defaults stored in the ``app_settings`` table.

The settings page persists these values; workers and the source form read them
back, falling back to the environment-backed settings when nothing is stored.
"""

import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import AppSetting

logger = logging.getLogger(__name__)

FETCH_INTERVAL_KEY = "scraper.default_fetch_interval_minutes"
USER_AGENT_KEY = "scraper.user_agent"


@dataclass(frozen=True)
class ScraperDefaults:
    """Effective scraper defaults."""

    fetch_interval_minutes: int
    user_agent: str


def get_scraper_defaults(db: Session) -> ScraperDefaults:
    """Return stored scraper defaults with environment fallbacks.

    :param db: Session used to read ``app_settings``.
    :returns: Effective defaults.
    :rtype: ScraperDefaults
    """
    fallback = get_settings().scraper
    stored = {
        row.key: row.value
        for row in db.execute(
            select(AppSetting).where(AppSetting.key.in_([FETCH_INTERVAL_KEY, USER_AGENT_KEY])),
        ).scalars()
    }

    try:
        interval = int(stored.get(FETCH_INTERVAL_KEY, fallback.default_fetch_interval_minutes))
    except (TypeError, ValueError):
        logger.warning(
            "Stored %s=%r is not an integer; falling back to %s",
            FETCH_INTERVAL_KEY,
            stored.get(FETCH_INTERVAL_KEY),
            fallback.default_fetch_interval_minutes,
        )
        interval = fallback.default_fetch_interval_minutes

    return ScraperDefaults(
        fetch_interval_minutes=interval,
        user_agent=stored.get(USER_AGENT_KEY) or fallback.user_agent,
    )
