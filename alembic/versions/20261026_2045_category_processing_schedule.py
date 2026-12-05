"""Track category processing schedule."""

from alembic import op
import sqlalchemy as sa

revision = "category_processing_schedule"
down_revision = "category_processing_summaries"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Track the last and next category processing runs."""
    op.add_column("categories", sa.Column("last_processed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    """Remove category processing schedule columns."""
    op.drop_column("categories", "last_processed_at")
