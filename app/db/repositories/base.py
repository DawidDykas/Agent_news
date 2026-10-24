from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeVar

from sqlalchemy import func, select

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

ModelType = TypeVar("ModelType")


class BaseRepository[ModelType]:
    def __init__(self, session: Session, model: type[ModelType]) -> None:
        self.session = session
        self.model = model

    def get(self, id: Any) -> ModelType | None:
        return self.session.get(self.model, id)

    def get_by(self, **kwargs) -> ModelType | None:
        stmt = select(self.model).filter_by(**kwargs)
        return self.session.execute(stmt).scalar_one_or_none()

    def list(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: Any = None,
        **filters,
    ) -> list[ModelType]:
        stmt = select(self.model)
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        stmt = stmt.offset(offset).limit(limit)
        return list(self.session.execute(stmt).scalars().all())

    def paginate(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: Any = None,
        **filters,
    ) -> tuple[list[ModelType], int]:
        stmt = select(self.model)
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        if order_by is not None:
            stmt = stmt.order_by(order_by)

        total = self.session.execute(
            select(func.count()).select_from(stmt.subquery()),
        ).scalar_one()

        items = list(
            self.session.execute(stmt.offset(offset).limit(limit)).scalars().all(),
        )

        return items, total

    def create(self, **kwargs) -> ModelType:
        instance = self.model(**kwargs)
        self.session.add(instance)
        self.session.flush()
        return instance

    def update(self, instance: ModelType, **kwargs) -> ModelType:
        for key, value in kwargs.items():
            setattr(instance, key, value)
        self.session.flush()
        return instance

    def delete(self, instance: ModelType) -> None:
        self.session.delete(instance)
        self.session.flush()

    def count(self, **filters) -> int:
        stmt = select(func.count(self.model.id))
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        return self.session.execute(stmt).scalar_one()

    def exists(self, **filters) -> bool:
        return self.count(**filters) > 0
