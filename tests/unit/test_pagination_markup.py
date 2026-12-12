"""Static guard: pagination must not push HTMX fragment URLs.

``hx-push-url`` on a partial endpoint rewrites the address bar to
``/feed/partial?...``; reloading or going back then renders a bare fragment
without the layout.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "app" / "ui" / "templates"


def test_pagination_keeps_the_page_url() -> None:
    for name in (
        "partials/feed_pager.html",
        "articles.html",
        "partials/articles_table.html",
    ):
        markup = (TEMPLATES / name).read_text(encoding="utf-8")
        assert "hx-push-url" not in markup, name
