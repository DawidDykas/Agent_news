"""Category CRUD and default-taxonomy seeding."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.db.models.category import Category
from app.db.repositories.category import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryListItem, CategoryRead, CategoryUpdate


class CategoryService:
    """Coordinate category queries, validation and seeding."""

    def __init__(self, session: Session) -> None:
        """Bind the service to a session and category repository."""
        self.session = session
        self.repo = CategoryRepository(session)

    def list_categories(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        is_active: bool | None = None,
        search: str | None = None,
        order_by: str | None = None,
    ) -> Page[CategoryListItem]:
        """Return one page of categories with optional filters.

        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param is_active: Optional active-state filter.
        :param search: Optional case-insensitive name fragment.
        :param order_by: Optional column name.
        :returns: Page of category list items.
        :rtype: Page[CategoryListItem]
        """
        items, total = self.repo.list_with_filters(
            offset=offset,
            limit=limit,
            is_active=is_active,
            search=search,
            order_by=order_by,
        )

        article_counts = self.repo.article_counts([item.id for item in items])

        schema_items = [
            CategoryListItem(
                id=item.id,
                name=item.name,
                description=item.description,
                keywords=item.keywords,
                color=item.color,
                icon=item.icon,
                is_active=item.is_active,
                article_count=article_counts.get(item.id, 0),
            )
            for item in items
        ]

        return Page(items=schema_items, total=total, limit=limit, offset=offset)

    def get_category(self, category_id: UUID) -> Category:
        """Fetch a category or raise when it does not exist.

        :param category_id: Category identifier.
        :returns: Category instance.
        :rtype: Category
        :raises NotFoundError: If the category is missing.
        """
        category = self.repo.get(category_id)
        if not category:
            raise NotFoundError("Category", category_id)
        return category

    def get_category_read(self, category_id: UUID) -> CategoryRead:
        """Fetch a category as a response schema.

        :param category_id: Category identifier.
        :returns: Serialized category.
        :rtype: CategoryRead
        :raises NotFoundError: If the category is missing.
        """
        category = self.get_category(category_id)
        return CategoryRead.model_validate(category)

    def get_category_by_name(self, name: str) -> Category | None:
        """Fetch a category by exact name.

        :param name: Category name.
        :returns: Category or ``None``.
        :rtype: Category | None
        """
        return self.repo.get_by_name(name)

    def create_category(self, data: CategoryCreate) -> CategoryRead:
        """Create and commit a category after checking name uniqueness.

        :param data: Category creation payload.
        :returns: Persisted category.
        :rtype: CategoryRead
        :raises ConflictError: If the name is already used.
        """
        existing = self.repo.get_by_name(data.name)
        if existing:
            raise ConflictError(
                "Category with this name already exists",
                details={"name": data.name},
            )

        category = self.repo.create(
            name=data.name,
            description=data.description,
            keywords=data.keywords,
            color=data.color,
            icon=data.icon,
            processing_priority=data.processing_priority,
            processing_interval_minutes=data.processing_interval_minutes,
        )
        self.session.commit()
        return CategoryRead.model_validate(category)

    def update_category(self, category_id: UUID, data: CategoryUpdate) -> CategoryRead:
        """Update a category after checking name uniqueness.

        :param category_id: Category identifier.
        :param data: Partial update payload.
        :returns: Updated category.
        :rtype: CategoryRead
        :raises NotFoundError: If the category is missing.
        :raises ConflictError: If the new name is already used.
        """
        category = self.get_category(category_id)

        if data.name and data.name != category.name:
            existing = self.repo.get_by_name(data.name)
            if existing and existing.id != category_id:
                raise ConflictError(
                    "Category with this name already exists",
                    details={"name": data.name},
                )

        update_data = data.model_dump(exclude_unset=True)
        updated = self.repo.update(category, **update_data)
        self.session.commit()
        return CategoryRead.model_validate(updated)

    def delete_category(self, category_id: UUID) -> None:
        """Delete a category and commit.

        :param category_id: Category identifier.
        :raises NotFoundError: If the category is missing.
        """
        category = self.get_category(category_id)
        self.repo.delete(category)
        self.session.commit()

    def seed_default_categories(self) -> list[CategoryRead]:
        """Insert the built-in taxonomy and fill missing presentation fields.

        Existing categories are kept and only missing color, icon and keyword values are filled in.

        :returns: Categories after seeding.
        :rtype: list[CategoryRead]
        """
        defaults = [
            {
                "name": "Politics",
                "color": "#DC2626",
                "icon": "landmark",
                "keywords": ["politics", "parliament", "senate", "government", "president", "election", "party"],
            },
            {
                "name": "Economy",
                "color": "#059669",
                "icon": "trending-up",
                "keywords": [
                    "economy",
                    "economics",
                    "GDP",
                    "inflation",
                    "unemployment",
                    "budget",
                    "taxes",
                ],
            },
            {
                "name": "Technology",
                "color": "#2563EB",
                "icon": "cpu",
                "keywords": [
                    "technology",
                    "AI",
                    "artificial intelligence",
                    "software",
                    "application",
                    "startup",
                    "cybersecurity",
                ],
            },
            {
                "name": "Science",
                "color": "#7C3AED",
                "icon": "flask-conical",
                "keywords": [
                    "science",
                    "research",
                    "discovery",
                    "publication",
                    "university",
                    "laboratory",
                ],
            },
            {
                "name": "Sports",
                "color": "#EA580C",
                "icon": "trophy",
                "keywords": [
                    "sports",
                    "football",
                    "tenis",
                    "Olympics",
                    "match",
                    "athlete",
                    "league",
                ],
            },
            {
                "name": "Culture",
                "color": "#DB2777",
                "icon": "music",
                "keywords": [
                    "culture",
                    "film",
                    "music",
                    "theater",
                    "exhibition",
                    "book",
                    "festival",
                ],
            },
            {
                "name": "World",
                "color": "#0891B2",
                "icon": "globe",
                "keywords": [
                    "world",
                    "international",
                    "abroad",
                    "diplomacy",
                    "conflict",
                    "summit",
                ],
            },
            {
                "name": "Business",
                "color": "#166534",
                "icon": "briefcase",
                "keywords": [
                    "business",
                    "company",
                    "corporation",
                    "investments",
                    "stocks",
                    "mergers",
                    "acquisitions",
                ],
            },
            {
                "name": "Health",
                "color": "#DC2626",
                "icon": "heart-pulse",
                "keywords": [
                    "health",
                    "medicine",
                    "hospital",
                    "treatment",
                    "disease",
                    "prevention",
                    "public health",
                ],
            },
        ]

        created = []
        for cat_data in defaults:
            existing = self.repo.get_by_name(cat_data["name"])
            if not existing:
                created.append(self.repo.create(**cat_data))
            else:
                update_needed = False
                for key in ["color", "icon", "keywords"]:
                    if key in cat_data and not getattr(existing, key):
                        setattr(existing, key, cat_data[key])
                        update_needed = True
                if update_needed:
                    self.session.flush()
                created.append(existing)

        self.session.commit()
        return [CategoryRead.model_validate(c) for c in created]
