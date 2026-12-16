"""Attach optional academic provenance to retained PDFs without guessing legacy scope."""

from alembic import op
import sqlalchemy as sa

revision = "0019_exam_paper_scopes"
down_revision = "0018_private_object_cleanup"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Support shared papers while keeping each course's retained resource independent."""
    op.create_table(
        "exam_paper_scopes",
        sa.Column("resource_id", sa.String(36), sa.ForeignKey("academic_resources.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("program_code", sa.String(20), primary_key=True),
        sa.Column("scheme_year", sa.Integer(), primary_key=True),
        sa.Column("semester", sa.Integer(), primary_key=True),
        sa.Column("source_page", sa.Integer(), nullable=False),
        if_not_exists=True,
    )


def downgrade() -> None:
    """Drop academic tags without modifying papers, questions, or review decisions."""
    op.drop_table("exam_paper_scopes")
