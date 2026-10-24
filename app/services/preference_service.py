from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams
from app.db.models.summary import UserPreference
from app.db.models.category import Category
from app.db.repositories.preference import UserPreferenceRepository
from app.schemas.preference import UserPreferenceCreate, UserPreferenceRead, UserPreferenceListItem


class UserPreferenceService:
    def __init__(self, session: Session):
        self.session = session
        self.repo = UserPreferenceRepository(session)

    def list_preferences(
        self,
        user_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        order_by: str = "weight",
    ) -> Page[UserPreferenceListItem]:
        items, total = self.repo.paginate_by_user(
            user_id=user_id,
            offset=offset,
            limit=limit,
            order_by=order_by,
        )

        schema_items = [
            UserPreferenceListItem(
                id=item.id,
                user_id=item.user_id,
                category_id=item.category_id,
                category_name=item.category.name if item.category else None,
                weight=item.weight,
                created_at=item.created_at,
            )
            for item in items
        ]

        params = PageParams(limit=limit, offset=offset)
        return Page(items=schema_items, total=total, params=params)

    def get_preference(self, user_id: str, category_id: UUID) -> UserPreference:
        pref = self.repo.get_by_user_and_category(user_id, category_id)
        if not pref:
            raise NotFoundError("UserPreference", f"{user_id}:{category_id}")
        return pref

    def create_preference(self, user_id: str, data: "UserPreferenceCreate") -> "UserPreferenceRead":
        existing = self.repo.get_by_user_and_category(user_id, data.category_id)
        if existing:
            raise ConflictError(
                "Preference for this category already exists",
                details={"user_id": user_id, "category_id": str(data.category_id)},
            )

        # Verify category exists
        from app.db.repositories.category import CategoryRepository

        cat_repo = CategoryRepository(self.session)
        category = cat_repo.get(data.category_id)
        if not category:
            raise NotFoundError("Category", str(data.category_id))

        pref = self.repo.create(
            user_id=user_id,
            category_id=data.category_id,
            weight=data.weight,
        )
        return UserPreferenceRead.model_validate(pref)

    def update_preference(
        self, user_id: str, category_id: UUID, weight: float
    ) -> "UserPreferenceRead":
        pref = self.get_preference(user_id, category_id)
        pref.weight = weight
        self.session.flush()
        return UserPreferenceRead.model_validate(pref)

    def delete_preference(self, user_id: str, category_id: UUID) -> None:
        deleted = self.repo.delete_by_user_and_category(user_id, category_id)
        if not deleted:
            raise NotFoundError("UserPreference", f"{user_id}:{category_id}")

    def get_user_categories(self, user_id: str) -> list[UUID]:
        prefs = self.repo.list_by_user(user_id, limit=100)
        return [p.category_id for p in prefs]
