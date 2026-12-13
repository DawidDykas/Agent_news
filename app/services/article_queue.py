"""Queue accounting for title classification and summarization."""

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.db.models import Article, ArticleCategory, UserPreference


def preferred_category_ids(db: Session) -> set[str]:
    """Return category identifiers present in any user preference.

    :param db: Active database session.
    :returns: Preferred category identifiers; empty when no preferences exist.
    :rtype: set[str]
    """
    return set(
        db.execute(select(UserPreference.category_id).distinct()).scalars().all(),
    )


def count_processing_backlog(db: Session) -> dict[str, int]:
    """Count classification and summarization work.

    ``remaining`` covers classified articles in preferred categories that
    still have no summary. ``excluded`` counts classified articles outside the
    preferences, and ``classifying`` counts titles awaiting classification.

    :param db: Active database session.
    :returns: Mapping with ``remaining``, ``excluded`` and ``classifying``.
    :rtype: dict[str, int]
    """
    preferred = preferred_category_ids(db)
    unsummarized = Article.summary.is_(None)

    def count(*conditions: object) -> int:
        statement = select(func.count()).select_from(Article).where(
            unsummarized,
            *conditions,
        )
        return int(db.execute(statement).scalar_one())

    classifying = count(Article.ai_classified_at.is_(None))
    classified = Article.ai_classified_at.is_not(None)

    if not preferred:
        return {"remaining": count(classified), "excluded": 0, "classifying": classifying}

    in_preferences = exists().where(
        ArticleCategory.article_id == Article.id,
        ArticleCategory.category_id.in_(preferred),
    )
    return {
        "remaining": count(classified, in_preferences),
        "excluded": count(classified, ~in_preferences),
        "classifying": classifying,
    }
