"""Track article sets used by generated summaries."""

from alembic import op
import sqlalchemy as sa

revision = "summary_article_fingerprints"
down_revision = "settings_report_schedule"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "category_summaries",
        sa.Column("article_ids", sa.JSON(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("category_summaries", "article_ids")
