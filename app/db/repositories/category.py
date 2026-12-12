"""Category queries used by classification and the UI."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.article import ArticleCategory
from app.db.models.category import Category
from app.db.repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    """Data access helpers for categories."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to a session."""
        super().__init__(session, Category)

    def list_with_filters(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        is_active: bool | None = None,
        search: str | None = None,
        order_by: str | None = None,
    ) -> tuple[list[Category], int]:
        """Return one page of categories and the total count.

        :param offset: Number of rows to skip.
        :param limit: Maximum rows to return.
        :param is_active: Optional active-state filter.
        :param search: Optional case-insensitive name fragment.
        :param order_by: Optional column name; defaults to name.
        :returns: Tuple ``(items, total)``.
        :rtype: tuple[list[Category], int]
        """
        stmt = select(Category)

        if is_active is not None:
            stmt = stmt.where(Category.is_active == is_active)

        if search:
            search_term = f"%{search}%"
            stmt = stmt.where(Category.name.ilike(search_term))

        order_column = getattr(Category, order_by, None) if order_by else Category.name
        if order_column is not None:
            stmt = stmt.order_by(order_column.asc())

        return self.paginate(offset=offset, limit=limit, order_by=order_column)

    def article_counts(self, category_ids: list) -> dict:
        """Count assigned articles for the given categories.

        :param category_ids: Category identifiers to count.
        :returns: Mapping of category id to article count.
        :rtype: dict
        """
        if not category_ids:
            return {}
        stmt = (
            select(
                ArticleCategory.category_id,
                func.count(ArticleCategory.article_id),
            )
            .where(ArticleCategory.category_id.in_(category_ids))
            .group_by(ArticleCategory.category_id)
        )
        return dict(self.session.execute(stmt).all())

    def get_by_name(self, name: str) -> Category | None:
        """Fetch a category by exact name.

        :param name: Category name.
        :returns: Category or ``None``.
        :rtype: Category | None
        """
        stmt = select(Category).where(Category.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_default_categories(self) -> list[Category]:
        """Return active categories ordered by name.

        :returns: Active categories.
        :rtype: list[Category]
        """
        return self.list(is_active=True, order_by=Category.name)
