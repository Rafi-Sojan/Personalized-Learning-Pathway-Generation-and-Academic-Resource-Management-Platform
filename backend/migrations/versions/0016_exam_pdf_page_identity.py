"""Retain an immutable identity for the pages of an imported exam PDF."""

from alembic import op
import sqlalchemy as sa


revision = "0016_exam_pdf_page_identity"
down_revision = "0015_exam_source_identity"
branch_labels = None
depends_on = None

TABLE = "academic_resources"
INDEX = "uq_academic_resources_course_exam_page_identity"


def upgrade() -> None:
    """Add an optional page fingerprint without rewriting existing documents or reviews."""
    inspector = sa.inspect(op.get_bind())
    if not any(column["name"] == "exam_page_identity" for column in inspector.get_columns(TABLE)):
        op.add_column(TABLE, sa.Column("exam_page_identity", sa.String(64), nullable=True))
    if not any(index["name"] == INDEX for index in inspector.get_indexes(TABLE)):
        op.create_index(INDEX, TABLE, ["course_id", "exam_page_identity"], unique=True)


def downgrade() -> None:
    """Drop the page identity and keep each original paper and its reviewed rows."""
    inspector = sa.inspect(op.get_bind())
    if any(index["name"] == INDEX for index in inspector.get_indexes(TABLE)):
        op.drop_index(INDEX, table_name=TABLE)
    if any(column["name"] == "exam_page_identity" for column in inspector.get_columns(TABLE)):
        with op.batch_alter_table(TABLE) as batch:
            batch.drop_column("exam_page_identity")
