"""Initial learning roadmap schema.

Revision ID: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

# Freeze the schema from 79f8d9d, when this revision was introduced.
metadata = sa.MetaData()

sa.Table(
    "users", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("email", sa.String(320), unique=True, index=True, nullable=False),
    sa.Column("name", sa.String(120), nullable=False),
    sa.Column("password_hash", sa.String(512), nullable=False),
    sa.Column("role", sa.String(32), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

sa.Table(
    "courses", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("owner_id", sa.ForeignKey("users.id"), index=True, nullable=False),
    sa.Column("code", sa.String(20), index=True, nullable=False),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("description", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

sa.Table(
    "syllabus_versions", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("course_id", sa.ForeignKey("courses.id"), index=True, nullable=False),
    sa.Column("label", sa.String(120), nullable=False),
    sa.Column("source_resource_id", sa.ForeignKey("academic_resources.id"), nullable=True),
    sa.Column("effective_from", sa.Date(), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

sa.Table(
    "concepts", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("course_id", sa.ForeignKey("courses.id"), index=True, nullable=False),
    sa.Column("name", sa.String(200), nullable=False),
    sa.Column("difficulty", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(30), nullable=False),
)

sa.Table(
    "concept_prerequisites", metadata,
    sa.Column("concept_id", sa.ForeignKey("concepts.id"), primary_key=True),
    sa.Column("prerequisite_id", sa.ForeignKey("concepts.id"), primary_key=True),
)

sa.Table(
    "academic_resources", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("course_id", sa.ForeignKey("courses.id"), index=True, nullable=True),
    sa.Column("concept_id", sa.ForeignKey("concepts.id"), index=True, nullable=True),
    sa.Column("title", sa.String(240), nullable=False),
    sa.Column("kind", sa.String(32), nullable=False),
    sa.Column("url", sa.String(1000), nullable=False),
    sa.Column("storage_key", sa.String(500), nullable=True),
    sa.Column("checksum", sa.String(128), nullable=True),
    sa.Column("duration_minutes", sa.Integer(), nullable=False),
    sa.Column("processing_status", sa.String(32), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

sa.Table(
    "topic_progress", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("user_id", sa.ForeignKey("users.id"), index=True, nullable=False),
    sa.Column("concept_id", sa.ForeignKey("concepts.id"), index=True, nullable=False),
    sa.Column("completed", sa.Boolean(), nullable=False),
    sa.Column("score", sa.Float(), nullable=True),
    sa.Column("last_studied_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("user_id", "concept_id", name="uq_progress_user_concept"),
)

sa.Table(
    "quiz_attempts", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("user_id", sa.ForeignKey("users.id"), index=True, nullable=False),
    sa.Column("concept_id", sa.ForeignKey("concepts.id"), index=True, nullable=False),
    sa.Column("answer_index", sa.Integer(), nullable=False),
    sa.Column("correct", sa.Boolean(), nullable=False),
    sa.Column("score", sa.Float(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

sa.Table(
    "study_plans", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("user_id", sa.ForeignKey("users.id"), index=True, nullable=False),
    sa.Column("course_id", sa.ForeignKey("courses.id"), index=True, nullable=False),
    sa.Column("target_date", sa.Date(), nullable=False),
    sa.Column("daily_minutes", sa.Integer(), nullable=False),
    sa.Column("algorithm_version", sa.String(32), nullable=False),
    sa.Column("status", sa.String(32), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

sa.Table(
    "study_plan_items", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("plan_id", sa.ForeignKey("study_plans.id"), index=True, nullable=False),
    sa.Column("concept_id", sa.ForeignKey("concepts.id"), index=True, nullable=False),
    sa.Column("scheduled_date", sa.Date(), nullable=False),
    sa.Column("minutes", sa.Integer(), nullable=False),
    sa.Column("sequence", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(32), nullable=False),
    sa.Column("explanation", sa.Text(), nullable=False),
)


def upgrade() -> None:
    """Create the original mapped application tables that are not introduced later."""
    metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    """Drop metadata tables created by the initial schema revision."""
    metadata.drop_all(bind=op.get_bind())
