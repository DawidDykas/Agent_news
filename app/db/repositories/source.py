from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.source import Source, SourceStatus, SourceType
from app.db.repositories.base import BaseRepository


class SourceRepository(BaseRepository[Source]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Source)

    def list_with_filters(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        is_active: bool | None = None,
        source_type: SourceType | None = None,
        status: SourceStatus | None = None,
        search: str | None = None,
        category: str | None = None,
        order_by: str | None = None,
    ) -> tuple[list[Source], int]:
        stmt = select(Source)

        if is_active is not None:
            if is_active:
                stmt = stmt.where(Source.status == SourceStatus.ACTIVE)
            else:
                stmt = stmt.where(Source.status != SourceStatus.ACTIVE)

        if source_type is not None:
            stmt = stmt.where(Source.source_type == source_type)

        if status is not None:
            stmt = stmt.where(Source.status == status)

        if category is not None:
            stmt = stmt.where(Source.category == category)

        if search:
            search_term = f"%{search}%"
            stmt = stmt.where(
                or_(
                    Source.name.ilike(search_term),
                    Source.url.ilike(search_term),
                ),
            )

        order_column = getattr(Source, order_by, None) if order_by else Source.created_at
        if order_column is not None:
            stmt = stmt.order_by(order_column.desc())

        total = self.session.execute(
            select(func.count()).select_from(stmt.subquery()),
        ).scalar_one()

        items = list(self.session.execute(stmt.offset(offset).limit(limit)).scalars().all())

        return items, total

    def get_due_sources(self, limit: int = 100) -> list[Source]:
        stmt = (
            select(Source)
            .where(
                Source.status == SourceStatus.ACTIVE,
                Source.consecutive_failures < Source.max_failures_before_alert,
            )
            .where(
                or_(
                    Source.last_fetched_at.is_(None),
                    Source.last_fetched_at + func.make_interval(
                        0, 0, 0, 0, 0, Source.fetch_interval_minutes
                    )
                    <= func.now(),
                ),
            )
            .order_by(Source.last_fetched_at.asc().nullsfirst())
            .limit(limit)
        )

        return list(self.session.execute(stmt).scalars().all())

    def increment_failure(self, source_id: str, error: str) -> Source | None:
        source = self.get(source_id)
        if source:
            source.consecutive_failures += 1
            source.last_error = error
            if source.consecutive_failures >= source.max_failures_before_alert:
                source.status = SourceStatus.ERROR
            self.session.flush()
        return source

    def record_success(self, source_id: str) -> Source | None:
        source = self.get(source_id)
        if source:
            source.consecutive_failures = 0
            source.last_error = None
            source.last_success_at = func.now()
            source.status = SourceStatus.ACTIVE
            self.session.flush()
        return source

    def update_last_fetched(self, source_id: str) -> Source | None:
        source = self.get(source_id)
        if source:
            source.last_fetched_at = func.now()
            self.session.flush()
        return source
