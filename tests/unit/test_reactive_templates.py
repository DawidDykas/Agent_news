"""Static guards for HTMX page reactivity."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "app" / "ui" / "templates"


def test_categories_empty_state_listens_for_updates() -> None:
    """Keep the categories refresh trigger available before the first category."""
    for name in ("categories.html", "partials/categories_grid.html"):
        markup = (TEMPLATES / name).read_text(encoding="utf-8")
        assert markup.count('id="categories-grid"') >= 1
        assert markup.count('hx-trigger="categoriesUpdated from:body"') >= 1


def test_article_delete_uses_html_partial() -> None:
    """Delete rows through the UI endpoint that returns an empty swap body."""
    for name in ("articles.html", "partials/articles_table.html"):
        markup = (TEMPLATES / name).read_text(encoding="utf-8")
        assert 'hx-delete="/articles/partial?id=' in markup
        assert 'hx-delete="/api/v1/articles/' not in markup


def test_preference_weight_has_a_live_value() -> None:
    """Expose the numeric weight so the slider can update it without a reload."""
    for name in ("preferences.html", "partials/preferences_grid.html"):
        markup = (TEMPLATES / name).read_text(encoding="utf-8")
        assert 'data-weight-value' in markup
