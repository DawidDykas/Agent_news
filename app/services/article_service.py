from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.pagination import Page, PageParams
from app.db.models import Article, ArticleCategory, Summary
from app.schemas.article import ArticleDetail, ArticleFeedItem


class ArticleService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _build_feed_stmt(
        self,
        preferred_category_ids: list[UUID],
        category_id: UUID | None,
        *,
        apply_preferences: bool,
    ) -> Select:
        stmt = select(Article)

        if apply_preferences and preferred_category_ids:
            subquery = select(ArticleCategory.article_id).where(
                ArticleCategory.category_id.in_(preferred_category_ids),
            )
            stmt = stmt.where(Article.id.in_(subquery))

        if category_id:
            subquery = select(ArticleCategory.article_id).where(
                ArticleCategory.category_id == category_id,
            )
            stmt = stmt.where(Article.id.in_(subquery))

        return stmt.order_by(Article.published_at.desc().nullslast())

    def get_feed_articles(
        self,
        user_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
        category_id: UUID | str | None = None,
    ) -> tuple[list[Article], int]:
        from app.db.repositories.preference import UserPreferenceRepository

        pref_repo = UserPreferenceRepository(self.session)
        preferred_category_ids = [p.category_id for p in pref_repo.list_by_user(user_id)]

        if isinstance(category_id, str):
            try:
                category_id = UUID(category_id)
            except ValueError:
                category_id = None

        stmt = self._build_feed_stmt(preferred_category_ids, category_id, apply_preferences=True)
        total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

        if total == 0 and preferred_category_ids and category_id is None:
            stmt = self._build_feed_stmt(
                preferred_category_ids, category_id, apply_preferences=False,
            )
            total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

        items = list(self.session.execute(stmt.offset(offset).limit(limit)).scalars().all())

        return items, total

    def _to_feed_item(self, item: Article) -> ArticleFeedItem:
        latest_summary = item.summaries.order_by(Summary.created_at.desc()).first()
        return ArticleFeedItem(
            id=item.id,
            title=item.title,
            url=item.url,
            source_id=item.source_id,
            summary=item.summary,
            key_points=(latest_summary.key_points if latest_summary else []) or [],
            sentiment=latest_summary.sentiment if latest_summary else None,
            published_at=item.published_at,
            fetched_at=item.fetched_at,
            categories=[ac.category.name for ac in item.categories if ac.category],
        )

    def get_feed(
        self,
        user_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
        category_id: UUID | str | None = None,
    ) -> Page[ArticleFeedItem]:
        items, total = self.get_feed_articles(
            user_id,
            limit=limit,
            offset=offset,
            category_id=category_id,
        )

        return Page(
            items=[self._to_feed_item(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_by_id(self, article_id: UUID) -> Article | None:
        return self.session.get(Article, article_id)

    def get_article_detail(self, article_id: UUID) -> ArticleDetail:
        article = self.get_by_id(article_id)
        if article is None:
            raise NotFoundError("Article", str(article_id))
        base = self._to_feed_item(article)
        return ArticleDetail(
            **base.model_dump(),
            content=article.content,
            author=article.author,
            language=article.language,
            word_count=article.word_count,
        )

    def delete_article(self, article_id: UUID) -> None:
        article = self.get_by_id(article_id)
        if article is None:
            raise NotFoundError("Article", str(article_id))
        self.session.delete(article)
        self.session.commit()
