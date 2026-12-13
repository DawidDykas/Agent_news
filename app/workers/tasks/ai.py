"""Classification, summarization, category-report and e-mail tasks."""

import asyncio
import logging
import time
from datetime import UTC, datetime
from email.message import EmailMessage
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.classifier import classify_article, classify_articles_batch
from app.ai.providers import ProviderNotConfiguredError
from app.ai.summarizer import summarize_article
from app.config import get_settings
from app.db.models import (
    AppSetting, Article, ArticleCategory, Category, CategorySummary, ReportSchedule, Summary,
    UserPreference,
)
from app.db.repositories.alert import AlertRepository
from app.db.session import SessionLocal
from app.services.report_pdf import build_report_pdf
from app.services.report_schedule import advance_report_schedule
from app.services.report_templates import DEFAULT_TEMPLATE, category_preference_weights
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)
ARTICLE_LOCK_TTL_SECONDS = 1800
SUMMARY_LOCK_TTL_SECONDS = 1800
CLASSIFICATION_BATCH_SIZE = 50


def _article_lock(article_id: str):
    """Acquire the Redis lock that prevents duplicate article processing.

    :param article_id: Article identifier.
    :returns: Redis client, lock key and acquisition flag.
    :rtype: tuple
    """
    import redis

    client = redis.Redis.from_url(str(get_settings().redis.url), decode_responses=True)
    key = f"agent-news:ai:article:{article_id}"
    acquired = bool(client.set(key, "1", nx=True, ex=ARTICLE_LOCK_TTL_SECONDS))
    return client, key, acquired


def _summary_lock(period: str, force: bool = False):
    """Acquire the Redis lock for category-summary generation.

    :param period: Summary window such as ``24h`` or ``7d``.
    :param force: Use a separate lock scope for manual runs.
    :returns: Redis client, lock key and acquisition flag.
    :rtype: tuple
    """
    import redis

    client = redis.Redis.from_url(str(get_settings().redis.url), decode_responses=True)
    lock_scope = "manual" if force else "scheduled"
    key = f"agent-news:ai:category-summaries:{period}:{lock_scope}"
    acquired = bool(client.set(key, "1", nx=True, ex=SUMMARY_LOCK_TTL_SECONDS))
    return client, key, acquired


def _classification_lock():
    """Acquire the Redis lock for title classification.

    :returns: Redis client, lock key and acquisition flag.
    :rtype: tuple
    """
    import redis

    client = redis.Redis.from_url(str(get_settings().redis.url), decode_responses=True)
    key = "agent-news:ai:title-classification"
    acquired = bool(client.set(key, "1", nx=True, ex=ARTICLE_LOCK_TTL_SECONDS))
    return client, key, acquired


@celery_app.task(
    bind=True,
    name="app.workers.tasks.ai.process_article",
    autoretry_for=(Exception,),
    dont_autoretry_for=(ProviderNotConfiguredError,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_kwargs={"max_retries": 3},
)
def process_article(self, article_id: str, force: bool = False) -> dict[str, Any]:
    """Celery task that summarizes one article after acquiring its lock.

    :param article_id: Article identifier.
    :param force: Reprocess even when a summary already exists.
    :returns: Task result payload.
    :rtype: dict
    """
    client, lock_key, acquired = _article_lock(article_id)
    if not acquired:
        return {"status": "skipped", "reason": "already queued", "article_id": article_id}
    try:
        return asyncio.run(_process_article_async(article_id, force=force))
    finally:
        client.delete(lock_key)


async def _process_article_async(article_id: str, force: bool = False) -> dict[str, Any]:
    """Classify and summarize one article.

    Articles outside the user's preferred categories are skipped unless
    ``force`` is set.

    :param article_id: Article identifier.
    :param force: Reprocess even when a summary already exists.
    :returns: Processing result payload.
    :rtype: dict
    :raises ValueError: If the article does not exist.
    """
    start_time = time.time()
    db = SessionLocal()

    try:
        article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
        if not article:
            raise ValueError(f"Article {article_id} not found")

        if article.summary and not force:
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
        saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
        provider = saved.get("ai.default_provider", settings.ai.default_provider)
        model = saved.get("ai.default_model", settings.ai.default_model)
        language = saved.get("ai.summary_language", settings.ai.summary_language)

        article_categories = db.execute(
            select(Category)
            .join(ArticleCategory, ArticleCategory.category_id == Category.id)
            .where(ArticleCategory.article_id == article.id),
        ).scalars().all()

        if not article_categories:
            classification = await classify_article(
                article.title,
                "",
                category_list,
                provider=provider,
                model=model,
            )
            for cat_data in classification:
                category = next((c for c in categories if c.name == cat_data["name"]), None)
                if category:
                    existing = db.execute(
                        select(ArticleCategory).where(
                            ArticleCategory.article_id == article_id,
                            ArticleCategory.category_id == category.id,
                        ),
                    ).scalar_one_or_none()
                    if not existing:
                        db.add(
                            ArticleCategory(
                                article_id=article_id,
                                category_id=category.id,
                                confidence=cat_data["confidence"],
                                assigned_by="ai",
                            ),
                        )
            article.ai_classified_at = datetime.now(UTC)
            db.commit()
            article_categories = db.execute(
                select(Category)
                .join(ArticleCategory, ArticleCategory.category_id == Category.id)
                .where(ArticleCategory.article_id == article.id),
            ).scalars().all()
        elif article.ai_classified_at is None:
            article.ai_classified_at = datetime.now(UTC)
            db.commit()

        preferred_category_ids = set(
            db.execute(select(UserPreference.category_id).distinct()).scalars().all(),
        )
        article_category_ids = {category.id for category in article_categories}
        if (
            not force
            and preferred_category_ids
            and not article_category_ids & preferred_category_ids
        ):
            return {
                "status": "skipped",
                "reason": "not_in_preferences",
                "article_id": article_id,
                "categories": [c.name for c in article_categories],
            }

        summary_data = await summarize_article(
            article.title,
            article.content or "",
            provider=provider,
            model=model,
            language=language,
        )

        article.summary = summary_data.get("summary")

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
            "categories": [c.name for c in article_categories],
            "summary_length": len(summary_data.get("summary", "")),
            "processing_time_ms": int((time.time() - start_time) * 1000),
        }

    except Exception as e:
        db.rollback()
        logger.exception(f"AI processing failed for article {article_id}")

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


async def _classify_article_chunk(
    db: Session,
    chunk: list[Article],
    category_list: list[dict],
    categories_by_name: dict[str, Category],
    provider: str,
    model: str,
) -> int:
    """Classify one chunk of titles in a single model call.

    :param db: Active database session.
    :param chunk: Articles to classify.
    :param category_list: Category dictionaries for the prompt.
    :param categories_by_name: Category lookup by name.
    :param provider: AI provider name.
    :param model: AI model name.
    :returns: Number of articles classified in this chunk.
    :rtype: int
    """
    chunk_ids = [article.id for article in chunk]
    categorized_ids = set(
        db.execute(
            select(ArticleCategory.article_id)
            .where(ArticleCategory.article_id.in_(chunk_ids))
            .distinct(),
        ).scalars().all(),
    )

    pending = []
    classified = 0
    for article in chunk:
        if article.id in categorized_ids:
            article.ai_classified_at = datetime.now(UTC)
            classified += 1
        else:
            pending.append(article)
    if not pending:
        db.commit()
        return classified

    logger.info("Classifying %s article titles in one batch", len(pending))
    results = await classify_articles_batch(
        [article.title for article in pending],
        category_list,
        provider=provider,
        model=model,
    )

    for offset, article in enumerate(pending, start=1):
        assignments = results.get(offset)
        if assignments is None:
            continue
        for cat_data in assignments:
            category = categories_by_name.get(cat_data["name"])
            if category is None:
                continue
            existing = db.execute(
                select(ArticleCategory).where(
                    ArticleCategory.article_id == article.id,
                    ArticleCategory.category_id == category.id,
                ),
            ).scalar_one_or_none()
            if not existing:
                db.add(
                    ArticleCategory(
                        article_id=article.id,
                        category_id=category.id,
                        confidence=cat_data["confidence"],
                        assigned_by="ai",
                    ),
                )
        article.ai_classified_at = datetime.now(UTC)
        classified += 1
    db.commit()
    return classified


async def _classify_pending_titles(limit: int) -> int:
    """Classify titles for articles that have no classification timestamp.

    Titles are submitted to the model in batches of
    :data:`CLASSIFICATION_BATCH_SIZE` to keep classification cheap.

    :param limit: Maximum articles to classify.
    :returns: Number of articles classified.
    :rtype: int
    """
    db = SessionLocal()
    classified = 0

    try:
        settings = get_settings()
        saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
        provider = saved.get("ai.default_provider", settings.ai.default_provider)
        model = saved.get("ai.default_model", settings.ai.default_model)

        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        if not categories:
            return 0
        category_list = [
            {"name": c.name, "description": c.description, "keywords": c.keywords}
            for c in categories
        ]
        categories_by_name = {c.name: c for c in categories}

        articles = db.execute(
            select(Article)
            .where(Article.ai_classified_at.is_(None))
            .order_by(Article.fetched_at.asc())
            .limit(limit),
        ).scalars().all()

        for start in range(0, len(articles), CLASSIFICATION_BATCH_SIZE):
            chunk = articles[start:start + CLASSIFICATION_BATCH_SIZE]
            try:
                classified += await _classify_article_chunk(
                    db,
                    chunk,
                    category_list,
                    categories_by_name,
                    provider,
                    model,
                )
            except Exception:
                db.rollback()
                logger.exception(
                    "Batch title classification failed for %s articles",
                    len(chunk),
                )

        return classified
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.ai.process_unprocessed")
def process_unprocessed_articles(limit: int = 50) -> dict[str, Any]:
    """Classify pending titles and queue summaries for preferred categories.

    Articles outside the user's preferred categories are classified but not
    summarized; when no preferences exist every classified article is queued.

    :param limit: Maximum articles to classify and queue.
    :returns: Batch result payload.
    :rtype: dict
    """
    client, lock_key, lock_acquired = _classification_lock()
    if not lock_acquired:
        return {
            "status": "busy",
            "classified": 0,
            "articles_found": 0,
            "articles_queued": 0,
        }
    try:
        classified = asyncio.run(_classify_pending_titles(limit))
    finally:
        client.delete(lock_key)

    db = SessionLocal()
    try:
        preferred_category_ids = set(
            db.execute(select(UserPreference.category_id).distinct()).scalars().all(),
        )
        stmt = select(Article.id).where(
            Article.summary.is_(None),
            Article.ai_classified_at.is_not(None),
        )
        if preferred_category_ids:
            stmt = stmt.join(
                ArticleCategory, ArticleCategory.article_id == Article.id,
            ).where(ArticleCategory.category_id.in_(preferred_category_ids))
        article_ids = db.execute(
            stmt.group_by(Article.id)
            .order_by(func.min(Article.fetched_at).asc())
            .limit(limit),
        ).scalars().all()

        if not article_ids:
            return {
                "status": "completed",
                "classified": classified,
                "articles_found": 0,
                "articles_queued": 0,
            }

        priorities: dict = dict(
            db.execute(
                select(
                    ArticleCategory.article_id,
                    func.max(Category.processing_priority),
                )
                .join(Category, Category.id == ArticleCategory.category_id)
                .where(ArticleCategory.article_id.in_(article_ids))
                .group_by(ArticleCategory.article_id),
            ).all(),
        )

        from app.workers.tasks.ai import process_article

        for article_id in article_ids:
            process_article.apply_async(
                args=[str(article_id)],
                priority=priorities.get(article_id, 5),
            )

        return {
            "status": "completed",
            "classified": classified,
            "articles_found": len(article_ids),
            "articles_queued": len(article_ids),
        }
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.ai.generate_category_summaries")
def generate_category_summaries(period: str = "24h", force: bool = False) -> dict[str, Any]:
    """Celery task generating per-category and aggregate summaries.

    :param period: Summary window such as ``24h`` or ``7d``.
    :param force: Regenerate even when the article set is unchanged.
    :returns: Generation result payload.
    :rtype: dict
    """
    client, lock_key, acquired = _summary_lock(period, force=force)
    if not acquired:
        return {"status": "skipped", "reason": "already queued", "period": period}
    try:
        result = asyncio.run(_generate_category_summaries_async(period, force=force))
        result["force"] = force
        return result
    finally:
        client.delete(lock_key)


async def _generate_category_summaries_async(
    period: str, force: bool = False
) -> dict[str, Any]:
    """Build category summaries and a weighted aggregate report.

    :param period: Summary window such as ``24h`` or ``7d``.
    :param force: Regenerate even when the article set is unchanged.
    :returns: Generation result payload.
    :rtype: dict
    """
    db = SessionLocal()
    try:
        settings = get_settings()
        saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
        provider = saved.get("ai.default_provider", settings.ai.default_provider)
        model = saved.get("ai.default_model", settings.ai.default_model)
        language = saved.get("ai.summary_language", settings.ai.summary_language)
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        since = __import__("datetime").datetime.now(__import__("datetime").UTC)
        if period == "24h":
            since -= __import__("datetime").timedelta(hours=24)
        elif period == "7d":
            since -= __import__("datetime").timedelta(days=7)
        for category in categories:
            articles = db.execute(
                select(Article)
                .join(ArticleCategory)
                .where(
                    ArticleCategory.category_id == category.id,
                    Article.fetched_at >= since,
                )
                .order_by(Article.fetched_at.desc())
                .limit(50)
            ).scalars().all()
            if not articles:
                continue
            existing = db.execute(
                select(CategorySummary).where(
                    CategorySummary.category_id == category.id,
                    CategorySummary.period == period,
                )
            ).scalar_one_or_none()
            article_ids = sorted(str(article.id) for article in articles)
            if (
                existing
                and not force
                and existing.article_ids == article_ids
                and existing.language == language
            ):
                continue
            content = "\n\n".join(f"{a.title}\n{a.summary or a.content or ''}" for a in articles)
            result = await summarize_article(
                category.name,
                content[:2800],
                provider=provider,
                model=model,
                language=language,
            )
            if existing:
                existing.summary_text = result.get("summary", "")
                existing.key_points = result.get("key_points", [])
                existing.article_ids = article_ids
                existing.language = language
            else:
                db.add(CategorySummary(
                    category_id=category.id,
                    period=period,
                    summary_text=result.get("summary", ""),
                    key_points=result.get("key_points", []),
                    article_ids=article_ids,
                    language=language,
                ))
        # Single-admin install: blend every stored preference into one weighting.
        preference_weights: dict[str, int] = {}
        for category_id, weight in db.execute(
            select(UserPreference.category_id, UserPreference.weight),
        ).all():
            key = str(category_id)
            preference_weights[key] = min(10, preference_weights.get(key, 0) + int(weight))
        weighted = []
        for category in categories:
            category_summary = db.execute(
                select(CategorySummary).where(
                    CategorySummary.category_id == category.id,
                    CategorySummary.period == period,
                )
            ).scalar_one_or_none()
            if category_summary:
                weighted.append((
                    preference_weights.get(str(category.id), 0),
                    category.processing_priority,
                    category.name,
                    category_summary.summary_text,
                ))
        if weighted:
            aggregate_input = "\n\n".join(
                (
                    f"[Preferencja użytkownika: {preference_weight}/10] "
                    f"[Priorytet kategorii: {priority}] {name}: {text}"
                    if preference_weight > 0
                    else f"[Priorytet kategorii: {priority}] {name}: {text}"
                )
                for preference_weight, priority, name, text in
                sorted(weighted, key=lambda item: (item[0], item[1]), reverse=True)
            )
            aggregate_article_ids = sorted(
                article_id
                for summary in db.execute(
                    select(CategorySummary).where(
                        CategorySummary.period == period,
                        CategorySummary.category_id.is_not(None),
                    )
                ).scalars()
                for article_id in summary.article_ids
            )
            existing = db.execute(
                select(CategorySummary).where(
                    CategorySummary.category_id.is_(None),
                    CategorySummary.period == period,
                )
            ).scalar_one_or_none()
            if (
                existing
                and not force
                and existing.article_ids == aggregate_article_ids
                and existing.language == language
            ):
                db.commit()
                return {
                    "status": "skipped",
                    "reason": "article list unchanged",
                    "period": period,
                    "categories_processed": 0,
                }
            result = await summarize_article(
                "Raport zbiorczy",
                aggregate_input[:2800],
                provider=provider,
                model=model,
                language=language,
            )
            if existing:
                existing.summary_text = result.get("summary", "")
                existing.key_points = result.get("key_points", [])
                existing.article_ids = aggregate_article_ids
                existing.language = language
            else:
                db.add(CategorySummary(
                    category_id=None,
                    period=period,
                    summary_text=result.get("summary", ""),
                    key_points=result.get("key_points", []),
                    article_ids=aggregate_article_ids,
                    language=language,
                ))
        db.commit()
        return {"status": "success", "period": period, "categories_processed": len(categories)}
    finally:
        db.close()


def _build_report_message(
    summaries: list[CategorySummary],
    period: str,
    recipient: str,
    sender: str,
    language: str,
    preferences: dict[str, int] | None = None,
    template: str = DEFAULT_TEMPLATE,
) -> EmailMessage:
    """Build the multipart report e-mail with two PDF attachments.

    :param summaries: Summary rows for the period.
    :param period: Summary window such as ``24h`` or ``7d``.
    :param recipient: Destination address.
    :param sender: ``From`` address.
    :param language: Language used for the PDF labels.
    :param preferences: Category name to weight mapping for the personalized PDF.
    :param template: Report layout slug used for both attachments.
    :returns: Message ready for delivery.
    :rtype: email.message.EmailMessage
    :raises OSError: If WeasyPrint or its system libraries are unavailable.
    """
    message = EmailMessage()
    message["Subject"] = f"Agent News - raport {period}"
    message["From"] = sender
    message["To"] = recipient
    message.set_content("\n\n".join(
        f"{s.category.name if s.category else 'Wszystkie'}\n{s.summary_text}"
        for s in summaries
    ) or "Brak podsumowań dla wybranego okresu.")
    safe_period = "".join(ch for ch in period if ch.isalnum() or ch in "-_") or "report"
    message.add_attachment(
        build_report_pdf(
            summaries, period=period, language=language, template=template,
        ),
        maintype="application",
        subtype="pdf",
        filename=f"agent-news-report-{safe_period}.pdf",
    )
    message.add_attachment(
        build_report_pdf(
            summaries,
            period=period,
            language=language,
            preferences=preferences,
            personalized=True,
            template=template,
        ),
        maintype="application",
        subtype="pdf",
        filename=f"agent-news-personalized-{safe_period}.pdf",
    )
    return message


def _summaries_need_language_refresh(
    summaries: list[CategorySummary],
    language: str,
) -> bool:
    """Return whether report summaries were generated in another language.

    :param summaries: Report rows for one period.
    :param language: Current global summary language.
    :returns: ``True`` when a summary is missing a language or uses another one.
    :rtype: bool
    """
    return not summaries or any(
        (summary.language or "") != language for summary in summaries
    )


@celery_app.task(
    name="app.workers.tasks.ai.send_report_email",
    time_limit=1800,
    soft_time_limit=1740,
)
def send_report_email(recipient: str | None = None, period: str = "24h") -> dict[str, Any]:
    """Render and send the e-mail report for one period.

    The message carries the summaries as plain text plus a general PDF and a
    preference-ordered personalized PDF.

    :param recipient: Optional recipient override.
    :param period: Summary window such as ``24h`` or ``7d``.
    :returns: Delivery result payload.
    :rtype: dict
    :raises ValueError: If no recipient is configured.
    :raises OSError: If a bundled PDF font cannot be read.
    """
    import smtplib

    db = SessionLocal()
    try:
        summaries = db.execute(
            select(CategorySummary).where(CategorySummary.period == period)
        ).scalars().all()
        settings = get_settings()
        saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
        language = saved.get("ai.summary_language", settings.ai.summary_language)
        recipient = recipient or saved.get("email.recipient") or settings.email.recipient
        if not recipient:
            schedule = db.execute(select(ReportSchedule).limit(1)).scalar_one_or_none()
            recipient = schedule.recipient if schedule else None
        if not recipient:
            raise ValueError("Brak adresu odbiorcy raportu (ustaw SMTP_TO)")
        if _summaries_need_language_refresh(summaries, language):
            logger.info(
                "Refreshing report summaries for period=%s language=%s",
                period,
                language,
            )
            asyncio.run(_generate_category_summaries_async(period, force=False))
            db.expire_all()
            summaries = db.execute(
                select(CategorySummary).where(CategorySummary.period == period)
            ).scalars().all()
        message = _build_report_message(
            summaries,
            period,
            recipient,
            saved.get("email.sender") or settings.email.sender,
            language,
            category_preference_weights(db),
            saved.get("report.template") or DEFAULT_TEMPLATE,
        )
        host = saved.get("email.host") or settings.email.host
        port = int(saved.get("email.port") or settings.email.port)
        username = saved.get("email.username") or settings.email.username
        password = saved.get("email.password") or (
            settings.email.password.get_secret_value() if settings.email.password else ""
        )
        use_tls = (saved.get("email.use_tls") or str(settings.email.use_tls)).lower() == "true"
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            if use_tls:
                smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(message)
        return {"status": "sent", "recipient": recipient, "period": period}
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.ai.send_due_reports")
def send_due_reports() -> dict[str, Any]:
    """Queue report generation and delivery for schedules that are due.

    :returns: Queue result payload.
    :rtype: dict
    """
    from datetime import UTC, datetime

    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        report_timezone = get_settings().report.timezone
        schedules = db.execute(
            select(ReportSchedule).where(
                ReportSchedule.enabled, ReportSchedule.next_send_at <= now
            )
        ).scalars().all()
        for schedule in schedules:
            from celery import chain

            logger.info(
                "Queueing scheduled report recipient=%s period=%s",
                schedule.recipient,
                schedule.period,
            )
            chain(
                generate_category_summaries.si(schedule.period),
                send_report_email.si(schedule.recipient, schedule.period),
            ).delay()
            schedule.next_send_at = advance_report_schedule(
                schedule.next_send_at,
                schedule.interval_minutes,
                report_timezone,
                now,
            )
        db.commit()
        return {"status": "queued", "reports": len(schedules)}
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.ai.generate_scheduled_summaries")
def generate_scheduled_summaries() -> dict[str, Any]:
    """Queue summaries when the UI schedule is enabled and due.

    :returns: Scheduling result payload.
    :rtype: dict
    """
    from datetime import UTC, datetime, timedelta

    db = SessionLocal()
    try:
        saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
        if saved.get("summary.schedule.enabled", "false").lower() != "true":
            return {"status": "disabled"}
        interval = max(15, int(saved.get("summary.schedule.interval_minutes", "1440")))
        now = datetime.now(UTC)
        next_run_raw = saved.get("summary.schedule.next_run_at")
        if next_run_raw and datetime.fromisoformat(next_run_raw) > now:
            return {"status": "not_due"}
        period = saved.get("summary.schedule.period", "24h")
        setting = db.get(AppSetting, "summary.schedule.next_run_at")
        next_run = now + timedelta(minutes=interval)
        if setting:
            setting.value = next_run.isoformat()
        else:
            db.add(AppSetting(key="summary.schedule.next_run_at", value=next_run.isoformat()))
        db.commit()
        generate_category_summaries.delay(period, force=False)
        return {"status": "queued", "period": period, "next_run_at": next_run.isoformat()}
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.ai.regenerate_summary")
def regenerate_summary(article_id: str, provider: str = None, model: str = None) -> dict[str, Any]:
    """Celery task regenerating one article summary.

    :param article_id: Article identifier.
    :param provider: Optional provider override.
    :param model: Optional model override.
    :returns: Regeneration result payload.
    :rtype: dict
    """
    return asyncio.run(_regenerate_summary_async(article_id, provider, model))


async def _regenerate_summary_async(
    article_id: str, provider: str = None, model: str = None,
) -> dict[str, Any]:
    """Regenerate and persist a summary for one article.

    :param article_id: Article identifier.
    :param provider: Optional provider override.
    :param model: Optional model override.
    :returns: Regeneration result payload.
    :rtype: dict
    :raises ValueError: If the article does not exist.
    """
    db = SessionLocal()
    try:
        article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
        if not article:
            raise ValueError(f"Article {article_id} not found")

        settings = get_settings()
        saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
        provider = provider or saved.get("ai.default_provider", settings.ai.default_provider)
        model = model or saved.get("ai.default_model", settings.ai.default_model)
        language = saved.get("ai.summary_language", settings.ai.summary_language)

        summary_data = await summarize_article(
            article.title,
            article.content or "",
            provider=provider,
            model=model,
            language=language,
        )

        article.summary = summary_data.get("summary")

        from app.db.models import Summary

        existing_summary = db.execute(
            select(Summary).where(Summary.article_id == article_id),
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
                ),
            )

        db.commit()

        return {"status": "success", "article_id": article_id}
    finally:
        db.close()
