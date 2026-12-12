"""Static guards for the HTMX filter controls.

htmx only serialises elements that carry a ``name`` attribute, so a filter
without one silently sends no parameter and the list never narrows.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "app" / "ui" / "templates"


def _opening_tag(markup: str, element_id: str) -> str:
    start = markup.index(f'id="{element_id}"')
    opening = markup.rindex("<", 0, start)
    closing = markup.index(">", start)
    return markup[opening:closing]


def test_feed_category_filter_is_serialised() -> None:
    markup = (TEMPLATES / "feed.html").read_text(encoding="utf-8")

    assert 'name="category"' in _opening_tag(markup, "feed-category-filter")


def test_article_filters_are_serialised() -> None:
    markup = (TEMPLATES / "articles.html").read_text(encoding="utf-8")

    assert 'name="search"' in _opening_tag(markup, "article-search")
    assert 'name="category"' in _opening_tag(markup, "article-category-filter")
    assert 'name="date_filter"' in _opening_tag(markup, "article-date-filter")
