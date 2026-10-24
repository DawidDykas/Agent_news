from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.category import Category
from app.db.repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    def __init__(self, session: Session) -> None:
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

    def get_by_name(self, name: str) -> Category | None:
        stmt = select(Category).where(Category.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_default_categories(self) -> list[Category]:
        return self.list(is_active=True, order_by=Category.name)
