"""HTML article extraction backed by crawl4ai and BeautifulSoup."""

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, CacheMode, CrawlerRunConfig

from app.scrapers.base import ScrapedArticle, Scraper, ScraperRegistry

logger = logging.getLogger(__name__)


@ScraperRegistry.register("html")
class HTMLScraper(Scraper):
    """Crawl a single HTML page and extract article fields.

    :param timeout: Fetch timeout in seconds.
    :param user_agent: HTTP user agent.
    :param wait_for: CSS selector awaited before extraction.
    :param css_selector: Optional content selector.
    :param exclude_selectors: Selectors removed from the extracted content.
    """

    def __init__(
        self,
        timeout: int = 30,
        user_agent: str = "AgentNews/1.0",
        wait_for: str = "body",
        css_selector: str | None = None,
        exclude_selectors: list[str] | None = None,
    ) -> None:
        """Store the extraction configuration."""
        self.timeout = timeout
        self.user_agent = user_agent
        self.wait_for = wait_for
        self.css_selector = css_selector
        self.exclude_selectors = exclude_selectors or [
            "nav",
            "header",
            "footer",
            "aside",
            ".ad",
            ".ads",
            ".sidebar",
            ".comments",
            ".related",
            ".social",
            "script",
            "style",
            "noscript",
            "iframe",
        ]

    async def fetch(self, source_id: UUID, url: str, **kwargs) -> list[ScrapedArticle]:
        """Fetch and extract an article from an HTML page.

        :param source_id: Source identifier.
        :param url: Page URL.
        :param kwargs: Optional ``selectors`` mapping.
        :returns: Extracted articles, usually one.
        :rtype: list[ScrapedArticle]
        :raises Exception: If the crawl fails.
        """
        articles = []

        try:
            config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                wait_for=self.wait_for,
                css_selector=self.css_selector,
                excluded_tags=self.exclude_selectors,
                remove_overlay_elements=True,
                word_count_threshold=50,
            )

            async with AsyncWebCrawler(verbose=False) as crawler:
                result = await crawler.arun(url=url, config=config)

                if not result.success:
                    logger.error(f"Crawl failed for {url}: {result.error_message}")
                    raise Exception(f"Crawl failed: {result.error_message}")

                article = self._extract_article(result, url, kwargs.get("selectors"))
                if article:
                    articles.append(article)

            logger.info(f"Fetched article from HTML: {url}")

        except Exception as e:
            logger.exception(f"Error fetching HTML {url}: {e}")
            raise

        return articles

    async def validate(self, url: str, **kwargs) -> bool:
        """Check whether a URL can be crawled.

        :param url: URL to validate.
        :param kwargs: Unused scraper options.
        :returns: ``True`` when the crawl succeeds.
        :rtype: bool
        """
        try:
            config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                wait_for="body",
            )
            async with AsyncWebCrawler(verbose=False) as crawler:
                result = await crawler.arun(url=url, config=config)
                return result.success
        except Exception:
            return False

    def _extract_article(
        self,
        result: Any,
        url: str,
        custom_selectors: dict | None = None,
    ) -> ScrapedArticle | None:
        """Build a scraped article from a crawl result.

        :param result: crawl4ai result object.
        :param url: Source URL.
        :param custom_selectors: Optional selector overrides.
        :returns: Extracted article or ``None`` when there is no content.
        :rtype: ScrapedArticle | None
        """
        if not result.markdown and not result.html:
            return None

        soup = BeautifulSoup(result.html or "", "html.parser")

        title = self._extract_title(soup, result)
        content = self._extract_content(result, soup, custom_selectors)
        author = self._extract_author(soup)
        published_at = self._extract_published_at(soup)

        metadata = {
            "source_url": url,
            "word_count": len(content.split()) if content else 0,
            "extracted_at": datetime.now(UTC).isoformat(),
        }

        return ScrapedArticle(
            title=title or "Untitled",
            url=url,
            content=content,
            author=author,
            published_at=published_at,
            metadata=metadata,
        )

    def _extract_title(self, soup: BeautifulSoup, result: Any) -> str | None:
        """Extract the article title from metadata or common selectors.

        :param soup: Parsed HTML document.
        :param result: crawl4ai result object.
        :returns: Title or ``None``.
        :rtype: str | None
        """
        if result.metadata and "title" in result.metadata:
            return result.metadata["title"]

        for selector in [
            "h1",
            "article h1",
            ".post-title",
            ".entry-title",
            ".article-title",
            "title",
        ]:
            elem = soup.select_one(selector)
            if elem and elem.get_text(strip=True):
                return elem.get_text(strip=True)

        return None

    def _extract_content(
        self,
        result: Any,
        soup: BeautifulSoup,
        custom_selectors: dict | None,
    ) -> str | None:
        """Extract the article body, preferring custom selectors and Markdown.

        :param result: crawl4ai result object.
        :param soup: Parsed HTML document.
        :param custom_selectors: Optional selector overrides.
        :returns: Extracted text or ``None``.
        :rtype: str | None
        """
        if custom_selectors and "content" in custom_selectors:
            elem = soup.select_one(custom_selectors["content"])
            if elem:
                return elem.get_text(separator="\n", strip=True)

        if result.markdown:
            return result.markdown

        for selector in [
            "article",
            ".post-content",
            ".entry-content",
            ".article-body",
            "main",
            ".content",
        ]:
            elem = soup.select_one(selector)
            if elem:
                for excl in self.exclude_selectors:
                    for unwanted in elem.select(excl):
                        unwanted.decompose()
                return elem.get_text(separator="\n", strip=True)

        return soup.get_text(separator="\n", strip=True) if soup else None

    def _extract_author(self, soup: BeautifulSoup) -> str | None:
        """Extract the author from markup or metadata.

        :param soup: Parsed HTML document.
        :returns: Author name or ``None``.
        :rtype: str | None
        """
        for selector in [
            '[rel="author"]',
            ".author",
            ".byline",
            ".post-author",
            '[itemprop="author"]',
            ".entry-author",
        ]:
            elem = soup.select_one(selector)
            if elem:
                return elem.get_text(strip=True)

        meta = soup.find("meta", attrs={"name": "author"}) or soup.find(
            "meta", attrs={"property": "article:author"},
        )
        if meta:
            return meta.get("content", "").strip()

        return None

    def _extract_published_at(self, soup: BeautifulSoup) -> datetime | None:
        """Extract the publication timestamp from markup.

        :param soup: Parsed HTML document.
        :returns: Parsed timestamp or ``None``.
        :rtype: datetime | None
        """
        for selector in [
            "time[datetime]",
            ".published",
            ".post-date",
            ".entry-date",
            '[itemprop="datePublished"]',
            '[property="article:published_time"]',
        ]:
            elem = soup.select_one(selector)
            if elem:
                dt = elem.get("datetime") or elem.get("content") or elem.get_text(strip=True)
                if dt:
                    try:
                        return datetime.fromisoformat(dt.replace("Z", "+00:00"))
                    except Exception:
                        pass

        return None
