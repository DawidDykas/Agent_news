"""Integration tests for processing backlog accounting."""

import uuid

from sqlalchemy import delete

from app.db.models import Article, ArticleCategory, Category, UserPreference
from app.services.article_queue import count_processing_backlog
from tests.integration.worker_test_support import article_url, now


def test_backlog_splits_preferred_excluded_and_unclassified(
    session, source,
) -> None:
    marker = uuid.uuid4().hex[:8]
    before = count_processing_backlog(session)
    preferred = Category(name=f"queue-count-preferred-{marker}")
    other = Category(name=f"queue-count-other-{marker}")
    session.add_all([preferred, other])
    session.flush()
    session.add(UserPreference(
        user_id=f"queue-count-{marker}",
        category_id=str(preferred.id),
        weight=5,
    ))
    preferred_article = Article(
        source_id=str(source.id),
        title=f"Preferred backlog {marker}",
        url=article_url(),
        fetched_at=now(),
        ai_classified_at=now(),
    )
    other_article = Article(
        source_id=str(source.id),
        title=f"Excluded backlog {marker}",
        url=article_url(),
        fetched_at=now(),
        ai_classified_at=now(),
    )
    unclassified = Article(
        source_id=str(source.id),
        title=f"Unclassified backlog {marker}",
        url=article_url(),
        fetched_at=now(),
    )
    session.add_all([preferred_article, other_article, unclassified])
    session.flush()
    session.add_all([
        ArticleCategory(
            article_id=str(preferred_article.id),
            category_id=str(preferred.id),
            assigned_by="test",
        ),
        ArticleCategory(
            article_id=str(other_article.id),
            category_id=str(other.id),
            assigned_by="test",
        ),
    ])
    session.commit()

    article_ids = [
        str(preferred_article.id),
        str(other_article.id),
        str(unclassified.id),
    ]

    try:
        after = count_processing_backlog(session)

        assert after["remaining"] == before["remaining"] + 1
        assert after["excluded"] == before["excluded"] + 1
        assert after["classifying"] == before["classifying"] + 1
    finally:
        session.execute(delete(ArticleCategory).where(ArticleCategory.article_id.in_(article_ids)))
        session.execute(delete(Article).where(Article.id.in_(article_ids)))
        session.execute(delete(UserPreference).where(UserPreference.user_id == f"queue-count-{marker}"))
        session.execute(delete(Category).where(Category.id.in_([str(preferred.id), str(other.id)])))
        session.commit()
