"""Check revision 0018 against a disposable pre-queue SQLite database and the SQL reference."""

import os
from pathlib import Path
import sqlite3
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
REVISION = "0018_private_object_cleanup"
PREVIOUS = "0017_nullable_exam_year"


def test_cleanup_revision_preserves_old_rows_and_protects_unfinished_jobs(tmp_path):
    """Upgrade a populated pre-queue schema and allow downgrade only after cleanup."""
    target = tmp_path / "migration.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{target.as_posix()}", "ENVIRONMENT": "test"}
    config = ROOT / "backend/alembic.ini"
    if not config.is_file():
        config = ROOT / "alembic.ini"

    def migrate(action, revision, *, allowed=True):
        """Run the application migration entry point against the explicit temporary target."""
        command = [sys.executable, "-m", "alembic", "-c", str(config), action, revision]
        result = subprocess.run(command, env=env, cwd=ROOT, capture_output=True, text=True, timeout=60)
        if allowed:
            assert result.returncode == 0, result.stderr
        else:
            assert result.returncode != 0 and "Drain private-object cleanup" in result.stderr

    migrate("upgrade", PREVIOUS)
    with sqlite3.connect(target) as db:
        # Some development databases bootstrapped from current ORM metadata.
        # Recreate the layout of an actual installation that predates revision 0018.
        db.execute("DROP TABLE IF EXISTS private_object_cleanup")
        db.execute("INSERT INTO users (id, email, name, password_hash, role, token_version, created_at) "
                   "VALUES ('sentinel', 'sentinel@example.test', 'Existing account', 'fixture', 'student', 0, CURRENT_TIMESTAMP)")
    migrate("upgrade", REVISION)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT name FROM users WHERE id='sentinel'").fetchone() == ("Existing account",)
        assert db.execute("SELECT count(*) FROM private_object_cleanup").fetchone() == (0,)
        db.execute("INSERT INTO private_object_cleanup (id, storage_key) VALUES ('parked', 'private.pdf')")
    migrate("downgrade", PREVIOUS, allowed=False)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT version_num FROM alembic_version").fetchone() == (REVISION,)
        assert db.execute("SELECT storage_key FROM private_object_cleanup").fetchone() == ("private.pdf",)
        db.execute("DELETE FROM private_object_cleanup")
    migrate("downgrade", PREVIOUS)
    migrate("upgrade", REVISION)
    with sqlite3.connect(target) as db, sqlite3.connect(":memory:") as reference:
        assert db.execute("SELECT name FROM users WHERE id='sentinel'").fetchone() == ("Existing account",)
        reference.executescript((ROOT / "database/init.sql").read_text(encoding="utf-8"))
        for statement in ("SELECT name, [notnull], pk FROM pragma_table_info('private_object_cleanup') ORDER BY cid",
                          "SELECT name FROM pragma_index_info('ix_private_object_cleanup_due') ORDER BY seqno"):
            assert db.execute(statement).fetchall() == reference.execute(statement).fetchall()
