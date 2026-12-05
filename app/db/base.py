"""Declarative base, naming conventions and shared model mixins."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import UUID as SQLUUID
from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Base(DeclarativeBase):
    """Declarative base with shared metadata and automatic snake_case table names."""

    metadata = metadata

    @declared_attr.directive
    def __tablename__(self) -> str:
        """Derive the table name from the class name.

        :returns: Lower-case class name.
        :rtype: str
        """
        return self.__name__.lower()


class UUIDMixin:
    """Primary-key mixin backed by a PostgreSQL UUID default."""

    id: Mapped[UUID] = mapped_column(
        SQLUUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )


class TimestampMixin:
    """Creation and update timestamps maintained in UTC."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
        server_onupdate=func.now(),
        nullable=False,
    )


class SoftDeleteMixin:
    """Optional soft-delete marker.

    Not used by the current models.
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    @property
    def is_deleted(self) -> bool:
        """Report whether the row is soft-deleted.

        :returns: ``True`` when ``deleted_at`` is set.
        :rtype: bool
        """
        return self.deleted_at is not None
