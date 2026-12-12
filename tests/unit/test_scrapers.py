"""Parser tests for the RSS/Atom and HTML scrapers."""

import asyncio
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest

from app.scrapers import html_scraper, rss_scraper

RSS_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test feed</title>
    <item>
      <title>&lt;b&gt;Bold&lt;/b&gt; title</title>
      <link>https://example.com/a</link>
      <description>&lt;p&gt;Hello &lt;b&gt;world&lt;/b&gt;&lt;/p&gt;</description>
      <pubDate>Mon, 01 Dec 2025 10:00:00 GMT</pubDate>
    </item>
    <item>
      <title>Second</title>
      <link>https://example.com/b</link>
      <description>Body B</description>
    </item>
    <item>
      <title>No link</title>
      <description>skipped</description>
    </item>
  </channel>
</rss>
"""

HTML_PAGE = """<html>
<head>
  <title>Page title</title>
  <meta name="author" content="Jane Doe">
</head>
<body>
  <nav>menu</nav>
  <article>
    <h1>Article heading</h1>
    <p>First paragraph.</p>
    <time datetime="2025-06-01T12:30:00Z">June</time>
    <aside>ads</aside>
  </article>
</body>
</html>
"""


class FakeResponse:
    def __init__(self, text: str = "", status_code: int = 200, headers: dict | None = None) -> None:
        self.text = text
        self.status_code = status_code
        self.headers = headers or {}
        self.request = httpx.Request("GET", "https://feed.test/rss")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("boom", request=self.request, response=self)


def _patch_client(monkeypatch, response: FakeResponse) -> None:
    class FakeClient:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info) -> bool:
            return False

        async def get(self, url: str) -> FakeResponse:
            return response

    monkeypatch.setattr(rss_scraper.httpx, "AsyncClient", FakeClient)


class TestRSSScraper:
    def test_fetch_parses_entries_and_skips_missing_links(self, monkeypatch) -> None:
        _patch_client(monkeypatch, FakeResponse(RSS_FEED))

        articles = asyncio.run(rss_scraper.RSSScraper().fetch(uuid.uuid4(), "https://feed.test/rss"))

        assert [article.title for article in articles] == ["Bold title", "Second"]
        assert [article.url for article in articles] == [
            "https://example.com/a",
            "https://example.com/b",
        ]
        assert articles[0].content == "Hello world"
        assert articles[0].published_at == datetime(2025, 12, 1, 10, 0, tzinfo=UTC)
        assert articles[1].published_at is None
        assert articles[0].metadata == {"source_url": "https://feed.test/rss", "tags": []}

    def test_fetch_raises_on_http_error(self, monkeypatch) -> None:
        _patch_client(monkeypatch, FakeResponse(status_code=500))

        with pytest.raises(httpx.HTTPStatusError):
            asyncio.run(rss_scraper.RSSScraper().fetch(uuid.uuid4(), "https://feed.test/rss"))

    def test_validate_accepts_feed_content_type(self, monkeypatch) -> None:
        _patch_client(
            monkeypatch,
            FakeResponse(RSS_FEED, headers={"content-type": "application/rss+xml"}),
        )

        assert asyncio.run(rss_scraper.RSSScraper().validate("https://feed.test/rss")) is True

    def test_validate_detects_feed_without_content_type(self, monkeypatch) -> None:
        _patch_client(monkeypatch, FakeResponse(RSS_FEED, headers={"content-type": "text/html"}))

        assert asyncio.run(rss_scraper.RSSScraper().validate("https://feed.test/rss")) is True

    def test_validate_rejects_failed_response(self, monkeypatch) -> None:
        _patch_client(monkeypatch, FakeResponse(status_code=404))

        assert asyncio.run(rss_scraper.RSSScraper().validate("https://feed.test/rss")) is False

    def test_atom_scraper_reuses_the_rss_parser(self) -> None:
        assert issubclass(rss_scraper.AtomScraper, rss_scraper.RSSScraper)


def _result(html: str = "", markdown: str = "", metadata: dict | None = None):
    return SimpleNamespace(
        html=html,
        markdown=markdown,
        metadata=metadata or {},
        success=True,
        error_message=None,
    )


class TestHTMLScraper:
    def test_extracts_title_content_author_and_date(self) -> None:
        scraper = html_scraper.HTMLScraper()

        article = scraper._extract_article(_result(html=HTML_PAGE), "https://example.com/post")

        assert article.title == "Article heading"
        assert article.author == "Jane Doe"
        assert article.published_at == datetime(2025, 6, 1, 12, 30, tzinfo=UTC)
        assert "First paragraph." in article.content
        assert "ads" not in article.content
        assert article.metadata["word_count"] == len(article.content.split())

    def test_prefers_markdown_over_selectors(self) -> None:
        scraper = html_scraper.HTMLScraper()

        article = scraper._extract_article(
            _result(html="<article><p>ignored</p></article>", markdown="Markdown body"),
            "https://example.com/post",
        )

        assert article.content == "Markdown body"

    def test_custom_content_selector_wins(self) -> None:
        page = "<html><body><div class='lead'>Lead text</div><article>Body</article></body></html>"
        scraper = html_scraper.HTMLScraper()

        article = scraper._extract_article(
            _result(html=page),
            "https://example.com/post",
            {"content": ".lead"},
        )

        assert article.content == "Lead text"

    def test_title_uses_crawl_metadata_first(self) -> None:
        scraper = html_scraper.HTMLScraper()

        article = scraper._extract_article(
            _result(html=HTML_PAGE, metadata={"title": "Metadata title"}),
            "https://example.com/post",
        )

        assert article.title == "Metadata title"

    def test_returns_none_without_html_or_markdown(self) -> None:
        scraper = html_scraper.HTMLScraper()

        assert scraper._extract_article(_result(), "https://example.com/post") is None

    def test_falls_back_to_untitled_when_no_title_found(self) -> None:
        scraper = html_scraper.HTMLScraper()

        article = scraper._extract_article(
            _result(html="<html><body><p>text</p></body></html>"),
            "https://example.com/post",
        )

        assert article.title == "Untitled"
