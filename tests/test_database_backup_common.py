"""Regression coverage for non-destructive PostgreSQL backup integrity helpers."""

import subprocess
from pathlib import Path

import pytest

from scripts.backup_database import create_backup
from scripts.database_backup_common import (
    cli_connection_and_environment,
    database_name,
    describe_database_target,
    verify_checksum_sidecar,
    write_checksum_sidecar,
)
from scripts.restore_database import restore_backup


def test_connection_url_omits_password_from_process_arguments() -> None:
    """Move a URL password into the child environment without changing its target."""
    connection, environment = cli_connection_and_environment(
        "postgresql+psycopg://learning:pa%3Ass%40word@db.example.test:5432/roadmap"
    )
    assert connection == "postgresql://learning@db.example.test:5432/roadmap"
    assert "pa" not in connection
    assert environment["PGPASSWORD"] == "pa:ss@word"
    assert describe_database_target(connection) == "roadmap on db.example.test:5432"


def test_checksum_sidecar_detects_a_tampered_backup(tmp_path) -> None:
    """Accept the finalized backup once and reject it after byte-level modification."""
    backup = tmp_path / "learning.dump"
    backup.write_bytes(b"initial backup bytes")
    sidecar = write_checksum_sidecar(backup)
    assert sidecar.read_text(encoding="ascii").endswith("  learning.dump\n")
    verify_checksum_sidecar(backup, allow_unverified=False)
    backup.write_bytes(b"tampered backup bytes")
    with pytest.raises(SystemExit, match="checksum mismatch"):
        verify_checksum_sidecar(backup, allow_unverified=False)


def test_failed_dump_leaves_destination_retriable(tmp_path, monkeypatch) -> None:
    """Discard partial output from a failed pg_dump and permit a retry by the operator."""
    backup = tmp_path / "learning.dump"

    def failed_dump(command, **kwargs):
        """Model a database client that writes a prefix before returning an error."""
        Path(command[command.index("--file") + 1]).write_bytes(b"incomplete")
        raise subprocess.CalledProcessError(1, ["pg_dump"])

    monkeypatch.setattr(subprocess, "run", failed_dump)
    with pytest.raises(subprocess.CalledProcessError):
        create_backup(backup, "postgresql://db/learning")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("collision", ["dump", "sidecar"])
def test_backup_preserves_competing_publication(tmp_path, monkeypatch, collision) -> None:
    """Existing bytes that appear during pg_dump belong to the other publisher."""
    backup = tmp_path / "learning.dump"
    rival = backup if collision == "dump" else backup.with_suffix(".dump.sha256")

    def competing_dump(command, **kwargs):
        """Finish a dump after another writer has claimed its final destination."""
        Path(command[command.index("--file") + 1]).write_bytes(b"new backup")
        rival.write_bytes(b"already published")

    monkeypatch.setattr(subprocess, "run", competing_dump)
    with pytest.raises((SystemExit, FileExistsError)):
        create_backup(backup, "postgresql://db/learning")
    assert list(tmp_path.iterdir()) == [rival]
    assert rival.read_bytes() == b"already published"


def test_checksum_supports_unicode_backup_filename(tmp_path) -> None:
    """Preserve UTF-8 path names in checksum records created by the backup command."""
    backup = tmp_path / "ಗಣಿತ 2026.dump"
    backup.write_bytes(b"archive")
    write_checksum_sidecar(backup)
    verify_checksum_sidecar(backup, allow_unverified=False)


def test_libpq_confirmation_matches_decoded_target_and_query_password() -> None:
    """Confirm the selected name and pass credentials outside the command arguments."""
    url = "postgresql+psycopg://learner@db/rvce%20review?sslmode=require&password=a%2Bb"
    connection, environment = cli_connection_and_environment(url)
    assert connection == "postgresql://learner@db/rvce%20review?sslmode=require"
    assert environment["PGPASSWORD"] == "a+b"
    assert database_name(url) == "rvce review"
    assert describe_database_target(url) == "rvce review on db"


def test_restore_refuses_query_target_override(monkeypatch) -> None:
    """Block ambiguous libpq target options before the restore subprocess starts."""
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("unexpected restore"))
    with pytest.raises(SystemExit, match="dbname"):
        restore_backup(Path("review.dump"), "postgresql://db/selected?dbname=different")
