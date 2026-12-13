"""Article processing backlog helpers."""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.db.models import Article, ArticleCategory, UserPreference


def count_articles_awaiting_summary(db: Session) -> int:
    """Count unsummarized articles eligible for automatic processing.

    The automatic pipeline only summarizes categories present in at least one
    user's preferences, so articles outside those categories must not be
    reported as pending work.

    :param db: Database session.
    :type db: Session
    :returns: Number of articles waiting for an automatic summary.
    :rtype: int
    """
    query = db.query(Article).filter(Article.summary.is_(None))
    if db.query(UserPreference.category_id).first() is not None:
        query = query.filter(
            exists().where(
                ArticleCategory.article_id == Article.id,
                ArticleCategory.category_id.in_(
                    select(UserPreference.category_id),
                ),
            ),
        )
    return query.count()
