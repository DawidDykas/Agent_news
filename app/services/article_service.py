"""Personalized feed and article detail queries."""

import re
from uuid import UUID

from sqlalchemy import Select, exists, func, select, text
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.core.pagination import Page
from app.db.models import Article, ArticleCategory, Summary, UserPreference
from app.schemas.article import ArticleDetail, ArticleFeedItem

DATE_FILTER_PATTERN = re.compile(r"^(\d{1,4})d$")


class ArticleService:
    """Build the personalized feed and fetch article details."""

    def __init__(self, session: Session) -> None:
        """Bind the service to a session."""
        self.session = session

    def _build_feed_stmt(
        self,
        preferred_category_ids: list[UUID],
        category_id: UUID | None,
        *,
        apply_preferences: bool,
    ) -> Select:
        """Build the article query with optional preference and category filters.

        :param preferred_category_ids: Categories preferred by the user.
        :param category_id: Optional single-category filter.
        :param apply_preferences: Whether to filter by preferred categories.
        :returns: Ordered select statement.
        :rtype: Select
        """
        stmt = select(Article).options(joinedload(Article.source))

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
        """Return one page of feed articles and the total count.

        If the preference-filtered feed is empty, the filter is dropped and all
        articles are returned.

        :param user_id: User identifier whose preferences are applied.
        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param category_id: Optional category filter; invalid strings are ignored.
        :returns: Tuple ``(items, total)``.
        :rtype: tuple[list[Article], int]
        """
        from app.db.repositories.preference import UserPreferenceRepository

        pref_repo = UserPreferenceRepository(self.session)
        preferred_category_ids = [p.category_id for p in pref_repo.list_by_user(user_id)]

        if isinstance(category_id, str):
            try:
                category_id = UUID(category_id)
            except ValueError:
                category_id = None

        # An explicit category selection wins over the preference filter: the
        # feed dropdown offers every category, so intersecting it with the
        # preferences made every non-preferred choice render an empty list.
        stmt = self._build_feed_stmt(
            preferred_category_ids,
            category_id,
            apply_preferences=category_id is None,
        )
        total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

        if total == 0 and preferred_category_ids and category_id is None:
            stmt = self._build_feed_stmt(
                preferred_category_ids, category_id, apply_preferences=False,
            )
            total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

        items = list(self.session.execute(stmt.offset(offset).limit(limit)).scalars().all())

        return items, total

    def list_articles(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        search: str | None = None,
        category: str | None = None,
        date_filter: str | None = None,
        preference_filter: str | None = None,
    ) -> tuple[list[Article], int]:
        """Return one page of all articles with optional filters.

        This listing ignores personal preferences by default; ``/feed`` is the
        preference-aware view. ``preference_filter`` is a UI-only tab filter
        that keeps or removes articles matching any stored preference.

        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param search: Optional case-insensitive title fragment.
        :param category: Optional category identifier.
        :param date_filter: Optional ``Nd`` window such as ``7d``.
        :param preference_filter: Optional ``preferred`` or ``excluded`` tab.
        :returns: Tuple ``(items, total)``.
        :rtype: tuple[list[Article], int]
        :raises ValueError: If a filter value is malformed.
        """
        stmt = (
            select(Article)
            .options(joinedload(Article.source))
            .order_by(Article.fetched_at.desc())
        )

        if search:
            stmt = stmt.where(Article.title.ilike(f"%{search.strip()}%"))

        if category:
            try:
                category_id = UUID(category)
            except ValueError as exc:
                raise ValueError(f"Invalid category identifier: {category!r}") from exc
            subquery = select(ArticleCategory.article_id).where(
                ArticleCategory.category_id == category_id,
            )
            stmt = stmt.where(Article.id.in_(subquery))

        if date_filter:
            match = DATE_FILTER_PATTERN.match(date_filter.strip())
            if match is None:
                raise ValueError("date_filter must look like '1d', '7d' or '30d'")
            days = int(match.group(1))
            stmt = stmt.where(
                Article.fetched_at >= func.now() - text(f"INTERVAL '{days} days'"),
            )

        if preference_filter:
            preferred_exists = exists().where(
                ArticleCategory.article_id == Article.id,
                ArticleCategory.category_id.in_(
                    select(UserPreference.category_id),
                ),
            )
            if preference_filter == "preferred":
                stmt = stmt.where(preferred_exists)
            elif preference_filter == "excluded":
                stmt = stmt.where(
                    Article.ai_classified_at.is_not(None),
                    ~preferred_exists,
                )
            else:
                raise ValueError("preference must be 'preferred' or 'excluded'")

        total = self.session.execute(
            select(func.count()).select_from(stmt.order_by(None).subquery()),
        ).scalar_one()
        items = list(
            self.session.execute(stmt.offset(offset).limit(limit)).scalars().all(),
        )
        return items, total

    def _to_feed_item(self, item: Article) -> ArticleFeedItem:
        """Convert an article into a feed row with its latest summary.

        :param item: Article instance.
        :returns: Feed item payload.
        :rtype: ArticleFeedItem
        """
        latest_summary = item.summaries.order_by(Summary.created_at.desc()).first()
        return ArticleFeedItem(
            id=item.id,
            title=item.title,
            url=item.url,
            source_id=item.source_id,
            source_name=item.source.name if item.source else None,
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
        """Return a paginated personalized feed.

        :param user_id: User identifier whose preferences are applied.
        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param category_id: Optional category filter.
        :returns: Page of feed items.
        :rtype: Page[ArticleFeedItem]
        """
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
        """Fetch an article by identifier.

        :param article_id: Article identifier.
        :returns: Article or ``None``.
        :rtype: Article | None
        """
        return self.session.get(Article, article_id)

    def get_article_detail(self, article_id: UUID) -> ArticleDetail:
        """Fetch an article with full content.

        :param article_id: Article identifier.
        :returns: Article detail payload.
        :rtype: ArticleDetail
        :raises NotFoundError: If the article is missing.
        """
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
        """Delete an article and commit.

        :param article_id: Article identifier.
        :raises NotFoundError: If the article is missing.
        """
        article = self.get_by_id(article_id)
        if article is None:
            raise NotFoundError("Article", str(article_id))
        self.session.delete(article)
        self.session.commit()
