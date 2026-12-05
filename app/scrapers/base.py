"""Scraper protocol, registry and shared article payload."""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID


@dataclass
class ScrapedArticle:
    """Article data returned by a scraper.

    :param title: Article title.
    :param url: Canonical article URL.
    :param content: Extracted plain-text or Markdown body.
    :param author: Optional author name.
    :param published_at: Optional publication timestamp.
    :param metadata: Optional scraper-specific metadata.
    """

    title: str
    url: str
    content: str | None = None
    author: str | None = None
    published_at: Any = None
    metadata: dict | None = None


class Scraper(Protocol):
    """Protocol implemented by source-type scrapers."""

    @abstractmethod
    async def fetch(self, source_id: UUID, url: str, **kwargs) -> list[ScrapedArticle]:
        """Fetch articles from a source URL.

        :param source_id: Source identifier.
        :param url: Source or article URL.
        :param kwargs: Scraper-specific options.
        :returns: Extracted articles.
        :rtype: list[ScrapedArticle]
        """
        ...

    @abstractmethod
    async def validate(self, url: str, **kwargs) -> bool:
        """Check whether a URL can be handled by this scraper.

        :param url: URL to validate.
        :param kwargs: Scraper-specific options.
        :returns: ``True`` when the URL is usable.
        :rtype: bool
        """
        ...


class ScraperRegistry:
    """Registry mapping source types to scraper classes."""

    _scrapers: dict[str, type[Scraper]] = {}

    @classmethod
    def register(cls, source_type: str):
        """Register a scraper class for a source type.

        :param source_type: Source-type value such as ``rss`` or ``html``.
        :returns: Class decorator.
        :rtype: Callable[[type[Scraper]], type[Scraper]]
        """
        def decorator(scraper_cls: type[Scraper]):
            """Register the decorated scraper class.

            :param scraper_cls: Scraper class to register.
            :returns: The unchanged scraper class.
            :rtype: type[Scraper]
            """
            cls._scrapers[source_type] = scraper_cls
            return scraper_cls

        return decorator

    @classmethod
    def get(cls, source_type: str) -> type[Scraper] | None:
        """Return the scraper class for a source type.

        :param source_type: Source-type value.
        :returns: Scraper class or ``None``.
        :rtype: type[Scraper] | None
        """
        return cls._scrapers.get(source_type)

    @classmethod
    def create(cls, source_type: str, **kwargs) -> Scraper | None:
        """Instantiate a scraper for a source type.

        :param source_type: Source-type value.
        :param kwargs: Constructor arguments.
        :returns: Scraper instance or ``None``.
        :rtype: Scraper | None
        """
        scraper_cls = cls.get(source_type)
        if scraper_cls:
            return scraper_cls(**kwargs)
        return None

    @classmethod
    def list_registered(cls) -> list[str]:
        """Return the registered source types.

        :returns: Registered source-type values.
        :rtype: list[str]
        """
        return list(cls._scrapers.keys())
