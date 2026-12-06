"""Store an unknown exam year as null."""

from alembic import op
import sqlalchemy as sa

revision = "0017_nullable_exam_year"
down_revision = "0016_exam_pdf_page_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Preserve dated rows and allow undated source material."""
    with op.batch_alter_table("historical_exam_questions") as batch:
        batch.alter_column("exam_year", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    """Restore the required year only when all retained questions have dates."""
    undated = op.get_bind().scalar(sa.text(
        "SELECT 1 FROM historical_exam_questions WHERE exam_year IS NULL LIMIT 1"
    ))
    if undated is not None:
        raise RuntimeError("Undated exam questions exist. Retain this migration or restore the pre-upgrade backup.")
    with op.batch_alter_table("historical_exam_questions") as batch:
        batch.alter_column("exam_year", existing_type=sa.Integer(), nullable=False)
