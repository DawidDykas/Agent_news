import asyncio
import logging
import time
from typing import Any
from uuid import UUID

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.classifier import classify_article
from app.ai.summarizer import summarize_article
from app.config import get_settings
from app.db.models import Article, Category, Summary
from app.db.repositories.alert import AlertRepository
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="app.workers.tasks.ai.process_article",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_kwargs={"max_retries": 3},
)
def process_article(self, article_id: str) -> dict[str, Any]:
    return asyncio.run(_process_article_async(article_id))


async def _process_article_async(article_id: str) -> dict[str, Any]:
    start_time = time.time()
    db = SessionLocal()

    try:
        article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
        if not article:
            raise ValueError(f"Article {article_id} not found")

        if article.summary and article.key_points:
            return {
                "status": "skipped",
                "reason": "already processed",
                "article_id": article_id,
            }

        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        category_list = [
            {"name": c.name, "description": c.description, "keywords": c.keywords}
            for c in categories
        ]

        settings = get_settings()
        provider = settings.ai.default_provider
        model = settings.ai.default_model

        classification = await classify_article(
            article.title,
            article.content or "",
            category_list,
            provider=provider,
            model=model,
        )

        for cat_data in classification:
            category = next((c for c in categories if c.name == cat_data["name"]), None)
            if category:
                from app.db.models import ArticleCategory

                existing = db.execute(
                    select(ArticleCategory).where(
                        ArticleCategory.article_id == article_id,
                        ArticleCategory.category_id == category.id,
                    )
                ).scalar_one_or_none()
                if not existing:
                    db.add(
                        ArticleCategory(
                            article_id=article_id,
                            category_id=category.id,
                            confidence=cat_data["confidence"],
                            assigned_by="ai",
                        )
                    )

        summary_data = await summarize_article(
            article.title,
            article.content or "",
        )

        article.summary = summary_data.get("summary")
        article.key_points = summary_data.get("key_points", [])

        summary = Summary(
            article_id=article.id,
            model_provider=provider,
            model_name=model,
            summary_text=summary_data.get("summary", ""),
            key_points=summary_data.get("key_points", []),
            sentiment=summary_data.get("sentiment", "neutral"),
            tokens_used=0,
            processing_time_ms=int((time.time() - start_time) * 1000),
        )
        db.add(summary)

        db.commit()

        logger.info(f"Processed article {article_id}: classified, summarized")

        return {
            "status": "success",
            "article_id": article_id,
            "categories": [c["name"] for c in classification],
            "summary_length": len(summary_data.get("summary", "")),
            "processing_time_ms": int((time.time() - start_time) * 1000),
        }

    except Exception as e:
        db.rollback()
        logger.exception(f"AI processing failed for article {article_id}: {e}")

        alert_repo = AlertRepository(db)
        alert_repo.create_alert(
            alert_type="processing_error",
            severity="warning",
            message=f"AI processing failed: {str(e)}",
            source_id=None,
        )
        db.commit()

        raise

    finally:
        db.close()


@shared_task(name="app.workers.tasks.ai.process_unprocessed")
def process_unprocessed_articles(limit: int = 50) -> dict[str, Any]:
    db = SessionLocal()
    try:
        articles = (
            db.execute(select(Article).where(Article.summary.is_(None)).limit(limit))
            .scalars()
            .all()
        )

        if not articles:
            return {"status": "completed", "articles_found": 0, "articles_queued": 0}

        from app.workers.tasks.ai import process_article

        for article in articles:
            process_article.delay(str(article.id))

        return {
            "status": "completed",
            "articles_found": len(articles),
            "articles_queued": len(articles),
        }
    finally:
        db.close()


@shared_task(name="app.workers.tasks.ai.regenerate_summary")
def regenerate_summary(article_id: str, provider: str = None, model: str = None) -> dict[str, Any]:
    return asyncio.run(_regenerate_summary_async(article_id, provider, model))


async def _regenerate_summary_async(
    article_id: str, provider: str = None, model: str = None
) -> dict[str, Any]:
    db = SessionLocal()
    try:
        article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
        if not article:
            raise ValueError(f"Article {article_id} not found")

        summary_data = await summarize_article(
            article.title,
            article.content or "",
            provider=provider,
            model=model,
        )

        article.summary = summary_data.get("summary")
        article.key_points = summary_data.get("key_points", [])

        from app.db.models import Summary

        existing_summary = db.execute(
            select(Summary).where(Summary.article_id == article_id)
        ).scalar_one_or_none()

        if existing_summary:
            existing_summary.summary_text = summary_data.get("summary", "")
            existing_summary.key_points = summary_data.get("key_points", [])
            existing_summary.sentiment = summary_data.get("sentiment", "neutral")
        else:
            db.add(
                Summary(
                    article_id=article.id,
                    model_provider=provider or get_settings().ai.default_provider,
                    model_name=model or get_settings().ai.default_model,
                    summary_text=summary_data.get("summary", ""),
                    key_points=summary_data.get("key_points", []),
                    sentiment=summary_data.get("sentiment", "neutral"),
                )
            )

        db.commit()

        return {"status": "success", "article_id": article_id}
    finally:
        db.close()
