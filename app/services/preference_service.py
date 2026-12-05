"""Per-user category preference business logic."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams
from app.db.models.summary import UserPreference
from app.db.repositories.preference import UserPreferenceRepository
from app.schemas.preference import UserPreferenceCreate, UserPreferenceListItem, UserPreferenceRead


class UserPreferenceService:
    """Coordinate preference queries and validation."""

    def __init__(self, session: Session) -> None:
        """Bind the service to a session and preference repository."""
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
        """Return one page of a user's preferences.

        :param user_id: User identifier.
        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param order_by: Column name to sort descending.
        :returns: Page of preference rows.
        :rtype: Page[UserPreferenceListItem]
        """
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

        return Page(items=schema_items, total=total, limit=limit, offset=offset)

    def get_preference(self, user_id: str, category_id: UUID) -> UserPreference:
        """Fetch one preference or raise when it does not exist.

        :param user_id: User identifier.
        :param category_id: Category identifier.
        :returns: Preference instance.
        :rtype: UserPreference
        :raises NotFoundError: If the preference is missing.
        """
        pref = self.repo.get_by_user_and_category(user_id, category_id)
        if not pref:
            raise NotFoundError("UserPreference", f"{user_id}:{category_id}")
        return pref

    def create_preference(self, user_id: str, data: "UserPreferenceCreate") -> "UserPreferenceRead":
        """Create a preference after checking duplicates and category existence.

        :param user_id: User identifier.
        :param data: Preference creation payload.
        :returns: Persisted preference.
        :rtype: UserPreferenceRead
        :raises ConflictError: If the preference already exists.
        :raises NotFoundError: If the category does not exist.
        """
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
        self.session.commit()
        return UserPreferenceRead.model_validate(pref)

    def update_preference(
        self, user_id: str, category_id: UUID, weight: float,
    ) -> "UserPreferenceRead":
        """Update a preference weight and commit.

        :param user_id: User identifier.
        :param category_id: Category identifier.
        :param weight: New preference weight.
        :returns: Updated preference.
        :rtype: UserPreferenceRead
        :raises NotFoundError: If the preference is missing.
        """
        pref = self.get_preference(user_id, category_id)
        pref.weight = weight
        self.session.commit()
        return UserPreferenceRead.model_validate(pref)

    def delete_preference(self, user_id: str, category_id: UUID) -> None:
        """Delete a preference and commit.

        :param user_id: User identifier.
        :param category_id: Category identifier.
        :raises NotFoundError: If the preference is missing.
        """
        deleted = self.repo.delete_by_user_and_category(user_id, category_id)
        if not deleted:
            raise NotFoundError("UserPreference", f"{user_id}:{category_id}")
        self.session.commit()

    def get_user_categories(self, user_id: str) -> list[UUID]:
        """Return the categories a user has selected.

        :param user_id: User identifier.
        :returns: Preferred category identifiers.
        :rtype: list[UUID]
        """
        prefs = self.repo.list_by_user(user_id, limit=100)
        return [p.category_id for p in prefs]
