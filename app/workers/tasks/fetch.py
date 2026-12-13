"""Source-fetch tasks and article persistence helpers."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Article, SourceStatus
from app.db.repositories.alert import AlertRepository
from app.db.repositories.source import SourceRepository
from app.db.session import SessionLocal
from app.scrapers import ScrapedArticle, ScraperRegistry
from app.services.article_dedup import find_duplicate_article
from app.services.scraper_settings import get_scraper_defaults
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.fetch.fetch_source",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_kwargs={"max_retries": 3},
)
def fetch_source(self, source_id: str, force: bool = False) -> dict[str, Any]:
    """Celery task fetching one source with retries.

    :param source_id: Source identifier.
    :param force: Ignore status and failure thresholds.
    :returns: Fetch result payload.
    :rtype: dict
    """
    return asyncio.run(_fetch_source_async(source_id, force=force))


async def _fetch_source_async(source_id: str, force: bool = False) -> dict[str, Any]:
    """Fetch a source, persist new articles, queue their AI processing and update health.

    :param source_id: Source identifier.
    :param force: Ignore status and failure thresholds.
    :returns: Fetch result payload.
    :rtype: dict
    :raises ValueError: If the source or its scraper is missing.
    """
    settings = get_settings()
    db = SessionLocal()

    try:
        source_repo = SourceRepository(db)
        alert_repo = AlertRepository(db)

        source = source_repo.get(source_id)
        if not source:
            raise ValueError(f"Source {source_id} not found")

        if not force and source.status != SourceStatus.ACTIVE:
            return {"status": "skipped", "reason": "source not active"}

        if not force and source.consecutive_failures >= source.max_failures_before_alert:
            source.status = SourceStatus.ERROR
            db.flush()
            return {"status": "skipped", "reason": "max failures reached"}

        scraper_cls = ScraperRegistry.get(source.source_type.value)
        if not scraper_cls:
            raise ValueError(f"No scraper for source type: {source.source_type.value}")

        scraper = scraper_cls(
            timeout=settings.scraper.request_timeout,
            user_agent=get_scraper_defaults(db).user_agent,
        )

        if source.selectors and source.source_type.value == "html":
            scraper.css_selector = source.selectors.get("content")
            if "exclude" in source.selectors:
                scraper.exclude_selectors = source.selectors["exclude"]

        articles = await scraper.fetch(source_id, source.url)

        new_article_ids: list[str] = []

        for scraped in articles:
            article, created = _store_article(db, source_id, scraped)
            if created:
                new_article_ids.append(str(article.id))

        source_repo.record_success(source_id)
        source_repo.update_last_fetched(source_id)
        db.commit()

        if new_article_ids:
            from app.workers.tasks.ai import process_unprocessed_articles

            try:
                process_unprocessed_articles.delay()
            except Exception:  # noqa: BLE001
                logger.warning(
                    "Could not queue batched AI processing for %s new articles from %s",
                    len(new_article_ids),
                    source.name,
                    exc_info=True,
                )

        logger.info(
            "Fetched %s articles from %s, new: %s",
            len(articles),
            source.name,
            len(new_article_ids),
        )

        return {
            "status": "success",
            "source_id": source_id,
            "articles_fetched": len(articles),
            "articles_new": len(new_article_ids),
            "articles_queued": len(new_article_ids),
        }

    except Exception as e:
        db.rollback()
        logger.exception(f"Fetch failed for source {source_id}")

        source_repo = SourceRepository(db)
        source_repo.increment_failure(source_id, str(e))

        alert_repo = AlertRepository(db)
        alert_repo.create_alert(
            alert_type="fetch_failed",
            severity=(
                "warning" if source_repo.get(source_id).consecutive_failures < 3 else "critical"
            ),
            message=f"Fetch failed: {str(e)}",
            source_id=source_id,
        )
        db.commit()

        raise

    finally:
        db.close()


def _store_article(
    db: Session, source_id: str, scraped: ScrapedArticle,
) -> tuple[Article, bool]:
    """Insert a new article or refresh an existing one by URL.

    :param db: Active session.
    :param source_id: Source identifier.
    :param scraped: Scraped article payload.
    :returns: Tuple ``(article, created)`` where ``created`` is ``True`` for new rows.
    :rtype: tuple[Article, bool]
    """
    existing = db.execute(
        select(Article).where(Article.url == scraped.url),
    ).scalar_one_or_none()

    if existing:
        existing.content = scraped.content or existing.content
        existing.author = scraped.author or existing.author
        existing.published_at = scraped.published_at or existing.published_at
        existing.article_meta = scraped.metadata or existing.article_meta
        existing.fetched_at = datetime.now(UTC)
        existing.word_count = (
            len(scraped.content.split()) if scraped.content else existing.word_count
        )
        return existing, False

    duplicate, similarity = find_duplicate_article(db, scraped.title)
    if duplicate is not None:
        logger.info(
            "Skipping duplicate title %.0f%% similar to article %s: %s",
            similarity * 100,
            duplicate.id,
            scraped.title,
        )
        return duplicate, False

    article = Article(
        source_id=source_id,
        title=scraped.title,
        url=scraped.url,
        content=scraped.content,
        author=scraped.author,
        published_at=scraped.published_at,
        fetched_at=datetime.now(UTC),
        language=scraped.metadata.get("language", "pl") if scraped.metadata else "pl",
        word_count=len(scraped.content.split()) if scraped.content else 0,
        raw_html=scraped.metadata.get("raw_html") if scraped.metadata else None,
        article_meta=scraped.metadata,
    )
    db.add(article)
    db.flush()
    return article, True


@celery_app.task(name="app.workers.tasks.fetch.fetch_due_sources")
def fetch_due_sources() -> dict[str, Any]:
    """Queue fetches for sources whose interval has elapsed.

    :returns: Dispatch result payload.
    :rtype: dict
    """
    db = SessionLocal()
    try:
        source_repo = SourceRepository(db)
        due_sources = source_repo.get_due_sources(limit=50)

        if not due_sources:
            return {"status": "completed", "sources_checked": 0, "sources_triggered": 0}

        triggered = 0
        for source in due_sources:
            fetch_source.delay(str(source.id))
            triggered += 1

        return {
            "status": "completed",
            "sources_checked": len(due_sources),
            "sources_triggered": triggered,
        }
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.fetch.fetch_all_active")
def fetch_all_active_sources() -> dict[str, Any]:
    """Queue fetches for every active source.

    :returns: Dispatch result payload.
    :rtype: dict
    """
    db = SessionLocal()
    try:
        source_repo = SourceRepository(db)
        sources = source_repo.list(
            status=SourceStatus.ACTIVE,
            limit=100,
        )

        triggered = 0
        for source in sources:
            fetch_source.delay(str(source.id))
            triggered += 1

        return {
            "status": "completed",
            "sources_found": len(sources),
            "sources_triggered": triggered,
        }
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.fetch.test_source")
def test_source_fetch(source_id: str) -> dict[str, Any]:
    """Celery task trial-fetching one source.

    :param source_id: Source identifier.
    :returns: Trial result payload.
    :rtype: dict
    """
    return asyncio.run(_test_source_async(source_id))


async def _test_source_async(source_id: str) -> dict[str, Any]:
    """Fetch a source without persisting articles.

    :param source_id: Source identifier.
    :returns: Trial result payload.
    :rtype: dict
    """
    db = SessionLocal()
    try:
        source_repo = SourceRepository(db)
        source = source_repo.get(source_id)
        if not source:
            return {"success": False, "error": "Source not found"}

        scraper_cls = ScraperRegistry.get(source.source_type.value)
        if not scraper_cls:
            return {"success": False, "error": f"No scraper for type: {source.source_type.value}"}

        scraper = scraper_cls(
            timeout=10,
            user_agent=get_scraper_defaults(db).user_agent,
        )

        if source.selectors and source.source_type.value == "html":
            scraper.css_selector = source.selectors.get("content")

        articles = await scraper.fetch(source_id, source.url)

        return {
            "success": True,
            "articles_count": len(articles),
            "sample": [{"title": a.title[:100], "url": a.url} for a in articles[:3]],
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()
