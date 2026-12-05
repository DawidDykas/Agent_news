"""RSS and Atom feed parsing."""

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import feedparser
import httpx
from bs4 import BeautifulSoup

from app.scrapers.base import ScrapedArticle, Scraper, ScraperRegistry

logger = logging.getLogger(__name__)


@ScraperRegistry.register("rss")
class RSSScraper(Scraper):
    """Fetch and parse RSS or Atom feeds.

    :param timeout: Fetch timeout in seconds.
    :param user_agent: HTTP user agent.
    """

    def __init__(self, timeout: int = 30, user_agent: str = "AgentNews/1.0") -> None:
        """Store the fetch configuration."""
        self.timeout = timeout
        self.user_agent = user_agent

    async def fetch(self, source_id: UUID, url: str, **kwargs) -> list[ScrapedArticle]:
        """Fetch a feed and parse its entries.

        :param source_id: Source identifier.
        :param url: Feed URL.
        :param kwargs: Unused scraper options.
        :returns: Parsed articles.
        :rtype: list[ScrapedArticle]
        :raises httpx.HTTPStatusError: If the feed request fails with an HTTP error.
        """
        articles = []

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
                headers={"User-Agent": self.user_agent},
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                content = response.text

            feed = feedparser.parse(content)

            if feed.bozo and feed.bozo_exception:
                logger.warning(f"RSS parse warning for {url}: {feed.bozo_exception}")

            for entry in feed.entries:
                article = self._parse_entry(entry, url)
                if article:
                    articles.append(article)

            logger.info(f"Fetched {len(articles)} articles from RSS: {url}")

        except httpx.HTTPStatusError as e:
            logger.exception(f"HTTP error fetching RSS {url}: {e}")
            raise
        except Exception as e:
            logger.exception(f"Error fetching RSS {url}: {e}")
            raise

        return articles

    async def validate(self, url: str, **kwargs) -> bool:
        """Check whether a URL serves an RSS or Atom feed.

        :param url: URL to validate.
        :param kwargs: Unused scraper options.
        :returns: ``True`` when the response looks like a feed.
        :rtype: bool
        """
        try:
            async with httpx.AsyncClient(
                timeout=10,
                follow_redirects=True,
                headers={"User-Agent": self.user_agent},
            ) as client:
                response = await client.get(url)
                response.raise_for_status()

                content_type = response.headers.get("content-type", "").lower()
                is_rss = any(t in content_type for t in ["xml", "rss", "atom", "rdf"])

                if not is_rss:
                    feed = feedparser.parse(response.text)
                    is_rss = len(feed.entries) > 0

                return is_rss
        except Exception:
            return False

    def _parse_entry(self, entry: Any, source_url: str) -> ScrapedArticle | None:
        """Convert a feed entry into a scraped article.

        :param entry: feedparser entry.
        :param source_url: Feed URL used for metadata.
        :returns: Parsed article or ``None`` when title or link is missing.
        :rtype: ScrapedArticle | None
        """
        title = getattr(entry, "title", None)
        link = getattr(entry, "link", None)

        if not title or not link:
            return None

        title = self._clean_text(title)

        content = None
        if hasattr(entry, "content"):
            content = entry.content[0].value if entry.content else None
        elif hasattr(entry, "summary"):
            content = entry.summary
        elif hasattr(entry, "description"):
            content = entry.description
        content = self._clean_text(content) if content else None

        author = getattr(entry, "author", None)

        published_at = None
        for date_field in ("published_parsed", "updated_parsed", "created_parsed"):
            if hasattr(entry, date_field) and getattr(entry, date_field):
                try:
                    published_at = datetime(*getattr(entry, date_field)[:6], tzinfo=UTC)
                    break
                except Exception:
                    pass

        metadata = {
            "source_url": source_url,
            "tags": (
                [tag.term for tag in getattr(entry, "tags", [])] if hasattr(entry, "tags") else []
            ),
        }

        return ScrapedArticle(
            title=title,
            url=link,
            content=content,
            author=author,
            published_at=published_at,
            metadata=metadata,
        )

    @staticmethod
    def _clean_text(value: str) -> str:
        """Strip HTML tags from a feed value.

        :param value: Raw feed text.
        :returns: Plain text.
        :rtype: str
        """
        return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)


@ScraperRegistry.register("atom")
class AtomScraper(RSSScraper):
    """Atom feeds use the same parser as RSS."""

    pass
