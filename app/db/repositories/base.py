"""Generic repository primitives shared by all models."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.sql.elements import ColumnElement

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

ModelType = TypeVar("ModelType")


class BaseRepository[ModelType]:
    """Generic CRUD and pagination helpers for SQLAlchemy models.

    :param session: Active SQLAlchemy session.
    :param model: Mapped model class.
    """

    def __init__(self, session: Session, model: type[ModelType]) -> None:
        """Store the session and model class."""
        self.session = session
        self.model = model

    def get(self, identifier: object) -> ModelType | None:
        """Fetch a row by primary key.

        :param identifier: Primary-key value.
        :returns: Model instance or ``None``.
        :rtype: ModelType | None
        """
        return self.session.get(self.model, identifier)

    def get_by(self, **values: object) -> ModelType | None:
        """Fetch the first row matching equality filters.

        :param values: Column equality filters.
        :returns: Model instance or ``None``.
        :rtype: ModelType | None
        """
        stmt = select(self.model).filter_by(**values)
        return self.session.execute(stmt).scalar_one_or_none()

    def list(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: ColumnElement | None = None,
        **filters: object,
    ) -> list[ModelType]:
        """List rows with optional equality filters and pagination.

        :param offset: Number of rows to skip.
        :param limit: Maximum rows to return.
        :param order_by: Optional SQLAlchemy ordering expression.
        :param filters: Column equality filters.
        :returns: Matching rows.
        :rtype: list[ModelType]
        """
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
        order_by: ColumnElement | None = None,
        **filters: object,
    ) -> tuple[list[ModelType], int]:
        """Return one page of rows and the total count.

        :param offset: Number of rows to skip.
        :param limit: Maximum rows to return.
        :param order_by: Optional SQLAlchemy ordering expression.
        :param filters: Column equality filters.
        :returns: Tuple ``(items, total)``.
        :rtype: tuple[list[ModelType], int]
        """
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

    def paginate_statement(
        self,
        stmt: Select,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> tuple[list[ModelType], int]:
        """Return one page of a pre-filtered statement and its total count.

        :param stmt: Select statement with filters and ordering applied.
        :param offset: Number of rows to skip.
        :param limit: Maximum rows to return.
        :returns: Tuple ``(items, total)``.
        :rtype: tuple[list[ModelType], int]
        """
        total = self.session.execute(
            select(func.count()).select_from(stmt.order_by(None).subquery()),
        ).scalar_one()
        items = list(
            self.session.execute(stmt.offset(offset).limit(limit)).scalars().all(),
        )
        return items, total

    def create(self, **values: object) -> ModelType:
        """Insert a row from keyword arguments and flush it.

        :param values: Column values.
        :returns: Persisted model instance.
        :rtype: ModelType
        """
        instance = self.model(**values)
        self.session.add(instance)
        self.session.flush()
        return instance

    def update(self, instance: ModelType, **values: object) -> ModelType:
        """Apply keyword values to an instance and flush.

        :param instance: Model instance to update.
        :param values: Column values.
        :returns: The updated instance.
        :rtype: ModelType
        """
        for key, value in values.items():
            setattr(instance, key, value)
        self.session.flush()
        return instance

    def delete(self, instance: ModelType) -> None:
        """Delete an instance and flush.

        :param instance: Model instance to delete.
        """
        self.session.delete(instance)
        self.session.flush()

    def count(self, **filters: object) -> int:
        """Count rows matching equality filters.

        :param filters: Column equality filters.
        :returns: Number of matching rows.
        :rtype: int
        """
        stmt = select(func.count(self.model.id))
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        return self.session.execute(stmt).scalar_one()

    def exists(self, **filters: object) -> bool:
        """Report whether any row matches the filters.

        :param filters: Column equality filters.
        :returns: ``True`` when at least one row matches.
        :rtype: bool
        """
        return self.count(**filters) > 0
