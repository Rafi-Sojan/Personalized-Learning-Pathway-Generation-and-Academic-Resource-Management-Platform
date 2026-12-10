"""Exercise the historical Alembic chain on disposable SQLite databases."""

from dataclasses import replace
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
import sqlalchemy as sa

from app.core import config


@pytest.fixture
def migrations(tmp_path, monkeypatch):
    """Give Alembic and the assertions the same private database."""
    url = f"sqlite:///{(tmp_path / 'lifecycle.db').as_posix()}"
    monkeypatch.setattr(config, "settings", replace(config.settings, database_url=url))
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "backend" / "migrations"))
    engine = sa.create_engine(url)
    try:
        yield cfg, engine
    finally:
        engine.dispose()


def test_fresh_head_base_head(migrations):
    """A full downgrade removes every application table and the next upgrade reaches head."""
    cfg, engine = migrations
    command.upgrade(cfg, "head")
    tables = set(sa.inspect(engine).get_table_names())
    assert "historical_exam_questions" in tables
    command.downgrade(cfg, "base")
    assert sa.inspect(engine).get_table_names() == ["alembic_version"]
    command.upgrade(cfg, "head")
    assert set(sa.inspect(engine).get_table_names()) == tables
    with engine.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == ScriptDirectory.from_config(cfg).get_current_head()


def test_initial_revision_owns_only_original_schema(migrations):
    """Later revisions must be able to create their own tables and foreign keys."""
    cfg, engine = migrations
    command.upgrade(cfg, "0001_initial")
    inspector = sa.inspect(engine)
    assert set(inspector.get_table_names()) == {
        "alembic_version", "users", "courses", "concepts", "concept_prerequisites",
        "academic_resources", "syllabus_versions", "quiz_attempts", "topic_progress",
        "study_plans", "study_plan_items",
    }
    assert {column["name"] for column in inspector.get_columns("concepts")} == {
        "id", "course_id", "name", "difficulty", "status",
    }


def test_downgrade_of_metadata_created_concept_foreign_keys(migrations):
    """Old installs already had unnamed concept FKs when 0009 and 0011 ran."""
    cfg, engine = migrations
    command.upgrade(cfg, "0008_rvce_source_page")
    with engine.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE concepts ADD COLUMN syllabus_version_id VARCHAR(36) REFERENCES syllabus_versions(id)")
        conn.exec_driver_sql("ALTER TABLE concepts ADD COLUMN parent_concept_id VARCHAR(36) REFERENCES concepts(id)")
        conn.exec_driver_sql("CREATE INDEX ix_concepts_parent_concept_id ON concepts (parent_concept_id)")
    command.upgrade(cfg, "0011_ingestion_provenance_review")
    command.downgrade(cfg, "0008_rvce_source_page")
    foreign_keys = sa.inspect(engine).get_foreign_keys("concepts")
    assert [(key["constrained_columns"], key["referred_table"]) for key in foreign_keys] == [(["course_id"], "courses")]


def test_undated_downgrade_preserves_question(migrations):
    """A dated question survives upgrade and an undated one blocks downgrade in place."""
    cfg, engine = migrations
    command.upgrade(cfg, "0004_exam_storage_audit")
    with engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO users (id, email, name, password_hash, role, created_at) "
                             "VALUES ('u', 'a@example.test', 'A', 'hash', 'student', CURRENT_TIMESTAMP)")
        conn.exec_driver_sql("INSERT INTO courses (id, owner_id, code, title, description, created_at) "
                             "VALUES ('c', 'u', 'C', 'Course', '', CURRENT_TIMESTAMP)")
        conn.exec_driver_sql("INSERT INTO historical_exam_questions (id, course_id, source, prompt, exam_year, created_at) "
                             "VALUES ('q', 'c', 'paper', 'Original question', 2020, CURRENT_TIMESTAMP)")
    command.upgrade(cfg, "0017_nullable_exam_year")
    query = sa.text("SELECT prompt, exam_year FROM historical_exam_questions WHERE id = 'q'")
    with engine.begin() as conn:
        assert conn.execute(query).one() == ("Original question", 2020)
        conn.exec_driver_sql("UPDATE historical_exam_questions SET exam_year = NULL WHERE id = 'q'")
    with pytest.raises(RuntimeError, match="Undated exam questions"):
        command.downgrade(cfg, "0016_exam_pdf_page_identity")
    with engine.connect() as conn:
        assert conn.execute(query).one() == ("Original question", None)
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == "0017_nullable_exam_year"
