"""Unit tests for report summary language freshness."""

from types import SimpleNamespace

from app.workers.tasks.ai import _summaries_need_language_refresh


def test_matching_language_does_not_refresh() -> None:
    summaries = [SimpleNamespace(language="en"), SimpleNamespace(language="en")]
    assert _summaries_need_language_refresh(summaries, "en") is False


def test_other_or_missing_language_requires_refresh() -> None:
    assert _summaries_need_language_refresh([SimpleNamespace(language="pl")], "en") is True
    assert _summaries_need_language_refresh([SimpleNamespace(language=None)], "en") is True
    assert _summaries_need_language_refresh([], "en") is True
