from typing import Optional, Sequence
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.pagination import Page, PageParams
from app.db.models import Article, ArticleCategory
from app.db.models.category import Category
from app.schemas.article import ArticleFeedItem, ArticleFeedResponse


class ArticleService:
    def __init__(self, session: Session):
        self.session = session

    def get_feed(
        self,
        user_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
        category_id: Optional[UUID] = None,
    ) -> Page[ArticleFeedItem]:
        from app.db.models import UserPreference
        from app.db.repositories.preference import UserPreferenceRepository

        pref_repo = UserPreferenceRepository(self.session)
        preferred_category_ids = [p.category_id for p in pref_repo.list_by_user(user_id)]

        stmt = select(Article).where(Article.summary.is_not(None))

        if preferred_category_ids:
            # Join with ArticleCategory to filter by preferred categories
            subquery = select(ArticleCategory.article_id).where(
                ArticleCategory.category_id.in_(preferred_category_ids)
            )
            stmt = stmt.where(Article.id.in_(subquery))

        if category_id:
            subquery = select(ArticleCategory.article_id).where(
                ArticleCategory.category_id == category_id
            )
            stmt = stmt.where(Article.id.in_(subquery))

        stmt = stmt.order_by(Article.published_at.desc().nullslast())

        total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

        items = list(self.session.execute(stmt.offset(offset).limit(limit)).scalars().all())

        feed_items = [
            ArticleFeedItem(
                id=item.id,
                title=item.title,
                url=item.url,
                source_id=item.source_id,
                summary=item.summary,
                key_points=item.key_points or [],
                sentiment=item.sentiment,
                published_at=item.published_at,
                fetched_at=item.fetched_at,
                categories=[ac.category.name for ac in item.categories if ac.category],
            )
            for item in items
        ]

        params = PageParams(limit=limit, offset=offset)
        return Page(items=feed_items, total=total, params=params)

    def get_by_id(self, article_id: UUID) -> Optional[Article]:
        return self.session.get(Article, article_id)
