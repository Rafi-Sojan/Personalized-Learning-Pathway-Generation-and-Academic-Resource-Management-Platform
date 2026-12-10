"""Keep private-object deletion obligations after their source account is removed."""

from alembic import op
import sqlalchemy as sa

revision = "0018_private_object_cleanup"
down_revision = "0017_nullable_exam_year"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add an independent work queue, including on databases bootstrapped from the ORM."""
    op.create_table(
        "private_object_cleanup",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        if_not_exists=True,
    )
    op.create_index("ix_private_object_cleanup_due", "private_object_cleanup", ["next_attempt_at", "id"], if_not_exists=True)


def downgrade() -> None:
    """Require all private deletion work to finish before removing its durable record."""
    if op.get_bind().scalar(sa.text("SELECT 1 FROM private_object_cleanup LIMIT 1")) is not None:
        raise RuntimeError("Drain private-object cleanup jobs before downgrading revision 0018.")
    op.drop_table("private_object_cleanup")
