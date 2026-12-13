"""Track the language used for generated category summaries."""

import sqlalchemy as sa
from alembic import op

revision = "category_summary_language"
down_revision = "users_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the language column to ``category_summaries``."""
    op.add_column(
        "category_summaries",
        sa.Column("language", sa.String(length=10), nullable=True),
    )


def downgrade() -> None:
    """Remove the language column from ``category_summaries``."""
    op.drop_column("category_summaries", "language")
