"""Regression coverage for non-destructive PostgreSQL backup integrity helpers."""

import pytest

from scripts.database_backup_common import (
    cli_connection_and_environment,
    describe_database_target,
    verify_checksum_sidecar,
    write_checksum_sidecar,
)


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
