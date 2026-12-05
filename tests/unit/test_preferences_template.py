"""Preferences page reactivity."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "app" / "ui" / "templates"


def test_empty_preferences_state_listens_for_updates() -> None:
    """Keep the refresh trigger available before the first preference exists."""
    for name in ("preferences.html", "partials/preferences_grid.html"):
        markup = (TEMPLATES / name).read_text(encoding="utf-8")
        assert markup.count('id="preferences-grid"') >= 2
        assert markup.count('hx-trigger="preferencesUpdated from:body"') >= 2
