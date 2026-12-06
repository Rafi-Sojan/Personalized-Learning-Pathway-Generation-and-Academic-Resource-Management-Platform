"""Create an integrity-checked PostgreSQL logical backup using ``pg_dump``.

Usage: python scripts/backup_database.py [output-file]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.database_backup_common import (  # noqa: E402
    cli_connection_and_environment,
    checksum_sidecar_path,
    require_postgresql_url,
    set_owner_only_permissions,
    write_checksum_sidecar,
)


def parse_arguments() -> argparse.Namespace:
    """Read an optional backup destination without allowing destructive overwrite flags."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, help="new custom-format backup destination")
    return parser.parse_args()


def default_output_path() -> Path:
    """Return a UTC-timestamped custom-format backup path under the ignored directory."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path("backups") / f"learning-{timestamp}.dump"


def create_backup(output: Path, database_url: str) -> Path:
    """Write a nonempty temporary dump and atomically publish its verified artifact."""
    output = output.resolve()
    temporary_output = output.with_name(f"{output.name}.partial")
    sidecar = checksum_sidecar_path(output)
    temporary_sidecar = sidecar.with_name(f"{sidecar.name}.partial")
    if output.exists():
        raise SystemExit(f"Refusing to overwrite existing backup: {output}")
    if temporary_output.exists():
        raise SystemExit(f"Refusing to overwrite incomplete backup: {temporary_output}")
    if sidecar.exists():
        raise SystemExit(f"Refusing to overwrite existing checksum sidecar: {sidecar}")
    if temporary_sidecar.exists():
        raise SystemExit(f"Refusing to overwrite incomplete checksum sidecar: {temporary_sidecar}")
    output.parent.mkdir(parents=True, exist_ok=True)
    connection_url, environment = cli_connection_and_environment(database_url)
    try:
        subprocess.run(
            ["pg_dump", "--format=custom", "--file", str(temporary_output), connection_url],
            check=True,
            env=environment,
        )
    except FileNotFoundError as exc:
        raise SystemExit("pg_dump was not found; install PostgreSQL client tools before backing up") from exc
    if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
        raise SystemExit(f"pg_dump did not create a nonempty temporary backup: {temporary_output}")
    try:
        temporary_output.replace(output)
        set_owner_only_permissions(output)
        write_checksum_sidecar(output)
    except Exception:
        if output.is_file():
            output.unlink()
        raise
    return output


def main() -> int:
    """Create a new, checksum-protected backup for the configured PostgreSQL database."""
    arguments = parse_arguments()
    database_url = require_postgresql_url(os.getenv("DATABASE_URL", ""), "logical backup")
    output = create_backup(arguments.output or default_output_path(), database_url)
    print(f"Created database backup: {output}")
    print(f"Created checksum sidecar: {checksum_sidecar_path(output)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
