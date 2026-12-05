"""Add category processing controls and category summaries."""

from alembic import op
import sqlalchemy as sa

revision = "category_processing_summaries"
down_revision = "542a8d869cac"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add category processing controls and category summaries."""
    op.add_column("categories", sa.Column("processing_interval_minutes", sa.Integer(), nullable=False, server_default="60"))
    op.add_column("categories", sa.Column("processing_priority", sa.Integer(), nullable=False, server_default="5"))
    op.create_table(
        "category_summaries",
        sa.Column("category_id", sa.UUID(), nullable=True),
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("key_points", sa.JSON(), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("category_id", "period", name="uq_category_summary_period"),
    )
    op.create_index("ix_category_summaries_category_id", "category_summaries", ["category_id"])


def downgrade() -> None:
    """Remove category processing controls and summaries."""
    op.drop_index("ix_category_summaries_category_id", table_name="category_summaries")
    op.drop_table("category_summaries")
    op.drop_column("categories", "processing_priority")
    op.drop_column("categories", "processing_interval_minutes")
