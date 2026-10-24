from abc import abstractmethod
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID


@dataclass
class ScrapedArticle:
    title: str
    url: str
    content: str | None = None
    author: str | None = None
    published_at: Any = None
    metadata: dict | None = None


class Scraper(Protocol):
    @abstractmethod
    async def fetch(self, source_id: UUID, url: str, **kwargs) -> list[ScrapedArticle]: ...

    @abstractmethod
    async def validate(self, url: str, **kwargs) -> bool: ...


class ScraperRegistry:
    _scrapers: dict[str, type[Scraper]] = {}

    @classmethod
    def register(cls, source_type: str):
        def decorator(scraper_cls: type[Scraper]):
            cls._scrapers[source_type] = scraper_cls
            return scraper_cls

        return decorator

    @classmethod
    def get(cls, source_type: str) -> type[Scraper] | None:
        return cls._scrapers.get(source_type)

    @classmethod
    def create(cls, source_type: str, **kwargs) -> Scraper | None:
        scraper_cls = cls.get(source_type)
        if scraper_cls:
            return scraper_cls(**kwargs)
        return None

    @classmethod
    def list_registered(cls) -> list[str]:
        return list(cls._scrapers.keys())
