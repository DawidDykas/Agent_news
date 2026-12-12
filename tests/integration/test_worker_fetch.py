"""Integration tests for article persistence and fetch-time AI queueing."""

import asyncio

import pytest
from sqlalchemy import func, select

from app.db.models import AppSetting, Article
from app.scrapers import ScrapedArticle
from app.workers.tasks import ai as ai_tasks
from app.workers.tasks import fetch as fetch_tasks
from tests.integration.worker_test_support import article_url, now

SCRAPER_KWARGS: list[dict] = []


class TestStoreArticle:
    def test_reports_created_flag_and_refreshes_existing(self, session, source) -> None:
        url = article_url()

        article, created = fetch_tasks._store_article(
            session,
            str(source.id),
            ScrapedArticle(title="Pierwszy", url=url, content="one two"),
        )
        session.commit()

        assert created is True
        assert article.word_count == 2

        article, created = fetch_tasks._store_article(
            session,
            str(source.id),
            ScrapedArticle(title="Drugi", url=url, content="one two three"),
        )
        session.commit()

        assert created is False
        assert article.word_count == 3
        assert article.title == "Pierwszy"
        rows = session.execute(
            select(func.count()).select_from(Article).where(Article.url == url),
        ).scalar_one()
        assert rows == 1


class TestFetchQueueing:
    def test_queues_only_new_articles(
        self, session, session_factory, source, monkeypatch,
    ) -> None:
        existing_url = article_url()
        session.add(
            Article(
                source_id=str(source.id),
                title="Existing",
                url=existing_url,
                fetched_at=now(),
            ),
        )
        session.commit()

        class FakeScraper:
            def __init__(self, **kwargs) -> None:
                self.kwargs = kwargs
                SCRAPER_KWARGS.append(kwargs)

            async def fetch(self, source_id, url, **kwargs):
                return [
                    ScrapedArticle(title="Fresh", url=article_url(), content="fresh body"),
                    ScrapedArticle(title="Existing", url=existing_url, content="old body"),
                ]

        class FakeRegistry:
            @staticmethod
            def get(source_type: str) -> type[FakeScraper]:
                return FakeScraper

        queued: list[str] = []

        class FakeTask:
            def delay(self, article_id: str) -> None:
                queued.append(article_id)

        monkeypatch.setattr(fetch_tasks, "ScraperRegistry", FakeRegistry)
        monkeypatch.setattr(fetch_tasks, "SessionLocal", session_factory)
        monkeypatch.setattr(ai_tasks, "process_article", FakeTask())

        existing = session.get(AppSetting, "scraper.user_agent")
        previous_value = existing.value if existing else None
        if existing is None:
            session.add(AppSetting(key="scraper.user_agent", value="AgentNews-settings/9.9"))
        else:
            existing.value = "AgentNews-settings/9.9"
        session.commit()
        SCRAPER_KWARGS.clear()

        result = asyncio.run(fetch_tasks._fetch_source_async(str(source.id)))

        assert result["status"] == "success"
        assert result["articles_fetched"] == 2
        assert result["articles_new"] == 1
        assert result["articles_queued"] == 1
        assert len(queued) == 1
        assert SCRAPER_KWARGS[-1]["user_agent"] == "AgentNews-settings/9.9"

        stored = session.get(AppSetting, "scraper.user_agent")
        if previous_value is None:
            session.delete(stored)
        else:
            stored.value = previous_value
        session.commit()

        created = session.execute(
            select(Article).where(
                Article.url != existing_url,
                Article.source_id == str(source.id),
            ),
        ).scalars().all()
        assert [str(article.id) for article in created] == queued

    def test_fetch_failure_is_raised_and_recorded(
        self, session, session_factory, source, monkeypatch,
    ) -> None:
        class FakeScraper:
            def __init__(self, **kwargs) -> None:
                self.kwargs = kwargs
                SCRAPER_KWARGS.append(kwargs)

            async def fetch(self, source_id, url, **kwargs):
                raise RuntimeError("boom")

        class FakeRegistry:
            @staticmethod
            def get(source_type: str) -> type[FakeScraper]:
                return FakeScraper

        monkeypatch.setattr(fetch_tasks, "ScraperRegistry", FakeRegistry)
        monkeypatch.setattr(fetch_tasks, "SessionLocal", session_factory)

        with pytest.raises(RuntimeError):
            asyncio.run(fetch_tasks._fetch_source_async(str(source.id)))

        session.expire_all()
        assert session.get(type(source), source.id).consecutive_failures == 1
