"""Index the category side of article and preference lookups."""

from alembic import op

revision = "category_lookup_indexes"
down_revision = "article_ai_classification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add indexes backing category-filtered feeds and preference scans."""
    op.create_index(
        "ix_article_categories_category_id",
        "article_categories",
        ["category_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_preferences_category_id",
        "user_preferences",
        ["category_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the category lookup indexes."""
    op.drop_index("ix_user_preferences_category_id", table_name="user_preferences")
    op.drop_index("ix_article_categories_category_id", table_name="article_categories")
