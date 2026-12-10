"""Restore a verified PostgreSQL logical backup after a target-name confirmation.

Usage: python scripts/restore_database.py [--allow-unverified] path/to/backup.dump
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.database_backup_common import (  # noqa: E402
    cli_connection_and_environment,
    database_name,
    describe_database_target,
    require_postgresql_url,
    verify_checksum_sidecar,
)


def parse_arguments() -> argparse.Namespace:
    """Read the required backup and an explicit legacy-integrity override."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--allow-unverified",
        action="store_true",
        help="allow a legacy backup without a matching SHA-256 sidecar",
    )
    parser.add_argument("backup", type=Path, help="custom-format PostgreSQL backup to restore")
    return parser.parse_args()


def inspect_backup(backup: Path) -> None:
    """Check that ``pg_restore`` recognizes the custom-format archive before confirmation."""
    try:
        subprocess.run(["pg_restore", "--list", str(backup)], check=True, stdout=subprocess.DEVNULL)
    except FileNotFoundError as exc:
        raise SystemExit("pg_restore was not found; install PostgreSQL client tools before restoring") from exc


def restore_backup(backup: Path, database_url: str) -> None:
    """Restore a validated archive while stopping on the first PostgreSQL error."""
    connection_url, environment = cli_connection_and_environment(database_url)
    subprocess.run(
        [
            "pg_restore",
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "--exit-on-error",
            "--single-transaction",
            "--dbname",
            connection_url,
            str(backup),
        ],
        check=True,
        env=environment,
    )


def confirm_target(database_url: str) -> None:
    """Require the exact target database name before the destructive restore begins."""
    connection_url, _ = cli_connection_and_environment(database_url)
    target_name = database_name(connection_url)
    target_description = describe_database_target(connection_url)
    confirmation = input(
        f"Restore into PostgreSQL database {target_description}? Type the exact database name "
        f"'{target_name}' to continue: "
    )
    if confirmation != target_name:
        raise SystemExit("Restore cancelled")


def main() -> int:
    """Verify, inspect, confirm, and restore a selected PostgreSQL backup artifact."""
    arguments = parse_arguments()
    database_url = require_postgresql_url(os.getenv("DATABASE_URL", ""), "restore")
    backup = arguments.backup.resolve()
    if not backup.is_file():
        raise SystemExit(f"Backup file does not exist: {backup}")
    verify_checksum_sidecar(backup, arguments.allow_unverified)
    inspect_backup(backup)
    confirm_target(database_url)
    restore_backup(backup, database_url)
    print("Database restore completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
