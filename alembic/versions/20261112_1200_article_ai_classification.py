"""Track title classification state for articles."""

from alembic import op
import sqlalchemy as sa

revision = "article_ai_classification"
down_revision = "summary_article_fingerprints"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Track AI title-classification state on articles."""
    op.add_column(
        "articles",
        sa.Column("ai_classified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_articles_ai_classified_at",
        "articles",
        ["ai_classified_at"],
        unique=False,
    )
    op.execute(
        """
        UPDATE articles
        SET ai_classified_at = COALESCE(updated_at, created_at, NOW())
        WHERE EXISTS (
            SELECT 1 FROM article_categories ac WHERE ac.article_id = articles.id
        )
        """,
    )


def downgrade() -> None:
    """Remove article classification state."""
    op.drop_index("ix_articles_ai_classified_at", table_name="articles")
    op.drop_column("articles", "ai_classified_at")
