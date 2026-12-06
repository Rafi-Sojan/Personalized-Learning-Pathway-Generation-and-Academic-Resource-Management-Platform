"""Keep imported question identity stable through review corrections."""

from alembic import op
import sqlalchemy as sa


revision = "0015_exam_source_identity"
down_revision = "0014_course_aware_roadmaps"
branch_labels = None
depends_on = None


TABLE = "historical_exam_questions"
INDEX = "ix_historical_exam_questions_import_identity"


def upgrade() -> None:
    """Add a nullable fingerprint without rewriting historical records."""
    inspector = sa.inspect(op.get_bind())
    if not any(column["name"] == "import_identity" for column in inspector.get_columns(TABLE)):
        op.add_column(TABLE, sa.Column("import_identity", sa.String(64), nullable=True))
    if not any(index["name"] == INDEX for index in inspector.get_indexes(TABLE)):
        op.create_index(INDEX, TABLE, ["import_identity"])


def downgrade() -> None:
    """Remove stored fingerprints while keeping the reviewed question rows."""
    inspector = sa.inspect(op.get_bind())
    if any(index["name"] == INDEX for index in inspector.get_indexes(TABLE)):
        op.drop_index(INDEX, table_name=TABLE)
    if any(column["name"] == "import_identity" for column in inspector.get_columns(TABLE)):
        with op.batch_alter_table(TABLE) as batch:
            batch.drop_column("import_identity")
