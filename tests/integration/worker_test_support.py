"""Shared helpers for worker-pipeline integration tests."""

import uuid
from datetime import UTC, datetime

MARKER = "https://worker-test.local"


def article_url() -> str:
    """Return a unique article URL that the cleanup fixture recognises."""
    return f"{MARKER}/article/{uuid.uuid4().hex[:8]}"


def now() -> datetime:
    """Return the current timezone-aware timestamp."""
    return datetime.now(UTC)
