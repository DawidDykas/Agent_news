from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.db.models.category import Category
from app.db.repositories.category import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryListItem, CategoryRead, CategoryUpdate


class CategoryService:
    def __init__(self, session: Session) -> None:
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
        items, total = self.repo.list_with_filters(
            offset=offset,
            limit=limit,
            is_active=is_active,
            search=search,
            order_by=order_by,
        )

        schema_items = [
            CategoryListItem(
                id=item.id,
                name=item.name,
                description=item.description,
                keywords=item.keywords,
                color=item.color,
                icon=item.icon,
                is_active=item.is_active,
                article_count=0,  # TODO: add count
            )
            for item in items
        ]

        return Page(items=schema_items, total=total, limit=limit, offset=offset)

    def get_category(self, category_id: UUID) -> Category:
        category = self.repo.get(category_id)
        if not category:
            raise NotFoundError("Category", category_id)
        return category

    def get_category_read(self, category_id: UUID) -> CategoryRead:
        category = self.get_category(category_id)
        return CategoryRead.model_validate(category)

    def get_category_by_name(self, name: str) -> Category | None:
        return self.repo.get_by_name(name)

    def create_category(self, data: CategoryCreate) -> CategoryRead:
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
        )
        self.session.commit()
        return CategoryRead.model_validate(category)

    def update_category(self, category_id: UUID, data: CategoryUpdate) -> CategoryRead:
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
        category = self.get_category(category_id)
        self.repo.delete(category)
        self.session.commit()

    def seed_default_categories(self) -> list[CategoryRead]:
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
