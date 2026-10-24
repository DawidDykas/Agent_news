from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.summary import UserPreference
from app.db.repositories.base import BaseRepository


class UserPreferenceRepository(BaseRepository[UserPreference]):
    def __init__(self, session: Session):
        super().__init__(session, UserPreference)

    def get_by_user_and_category(self, user_id: str, category_id: UUID) -> Optional[UserPreference]:
        stmt = select(UserPreference).where(
            UserPreference.user_id == user_id,
            UserPreference.category_id == category_id,
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_by_user(
        self,
        user_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: str = "weight",
    ) -> list[UserPreference]:
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        stmt = stmt.order_by(getattr(UserPreference, order_by, UserPreference.weight).desc())
        stmt = stmt.offset(offset).limit(limit)
        return list(self.session.execute(stmt).scalars().all())

    def paginate_by_user(
        self,
        user_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: str = "weight",
    ) -> tuple[list[UserPreference], int]:
        from sqlalchemy import func

        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        order_col = getattr(UserPreference, order_by, UserPreference.weight)
        stmt = stmt.order_by(order_col.desc())

        total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

        items = list(self.session.execute(stmt.offset(offset).limit(limit)).scalars().all())

        return items, total

    def count_by_user(self, user_id: str) -> int:
        stmt = select(func.count(UserPreference.id)).where(UserPreference.user_id == user_id)
        return self.session.execute(stmt).scalar_one()

    def delete_by_user_and_category(self, user_id: str, category_id: UUID) -> bool:
        pref = self.get_by_user_and_category(user_id, category_id)
        if pref:
            self.session.delete(pref)
            self.session.flush()
            return True
        return False
