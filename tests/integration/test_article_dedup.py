"""Integration tests for title-based duplicate detection."""

import uuid
from datetime import timedelta

from sqlalchemy import delete, func, select

from app.db.models import Article
from app.scrapers import ScrapedArticle
from app.services.article_dedup import (
    TITLE_DEDUP_THRESHOLD,
    find_duplicate_article,
)
from app.workers.tasks import fetch as fetch_tasks
from tests.integration.worker_test_support import article_url, now


def test_finds_exact_and_similar_titles_within_window(session, source) -> None:
    marker = uuid.uuid4().hex[:8]
    first = Article(
        source_id=str(source.id),
        title=f"Trump & Xi to Dine After G20 {marker}",
        url=article_url(),
        fetched_at=now(),
    )
    session.add(first)
    session.commit()

    try:
        exact, exact_score = find_duplicate_article(
            session,
            f"trump & xi to dine after g20 {marker}!",
        )
        similar, similar_score = find_duplicate_article(
            session,
            f"Trump & Xi Will Dine After G20 {marker}",
        )
        different, different_score = find_duplicate_article(
            session,
            f"Fragments: September 24 {marker}",
        )

        assert exact is not None and exact.id == first.id
        assert exact_score == 1.0
        assert similar is not None and similar.id == first.id
        assert similar_score >= TITLE_DEDUP_THRESHOLD
        assert different is None
        assert different_score < TITLE_DEDUP_THRESHOLD
    finally:
        session.execute(delete(Article).where(Article.id == first.id))
        session.commit()


def test_ignores_titles_outside_the_window(session, source) -> None:
    marker = uuid.uuid4().hex[:8]
    old = Article(
        source_id=str(source.id),
        title=f"Old duplicate title {marker}",
        url=article_url(),
        fetched_at=now() - timedelta(days=8),
    )
    session.add(old)
    session.commit()

    try:
        duplicate, score = find_duplicate_article(session, f"Old duplicate title {marker}")
        assert duplicate is None
        assert score == 0.0
    finally:
        session.execute(delete(Article).where(Article.id == old.id))
        session.commit()


def test_store_article_skips_duplicate_title_with_new_url(session, source) -> None:
    marker = uuid.uuid4().hex[:8]
    title = f"Leaders Gather in Miami {marker}"
    first, created = fetch_tasks._store_article(
        session,
        str(source.id),
        ScrapedArticle(title=title, url=article_url(), content="body"),
    )
    session.commit()

    try:
        second, second_created = fetch_tasks._store_article(
            session,
            str(source.id),
            ScrapedArticle(
                title=f"leaders gather in miami {marker}!",
                url=article_url(),
                content="different body",
            ),
        )
        session.commit()

        assert created is True
        assert second_created is False
        assert second.id == first.id
        count = session.execute(
            select(func.count()).select_from(Article).where(Article.title.ilike(f"%{marker}%")),
        ).scalar_one()
        assert count == 1
    finally:
        session.execute(delete(Article).where(Article.title.ilike(f"%{marker}%")))
        session.commit()
