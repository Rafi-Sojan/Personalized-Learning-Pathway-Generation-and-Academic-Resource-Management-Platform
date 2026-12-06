"""Shared, dependency-free safeguards for PostgreSQL backup and restore commands."""

from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit


CHECKSUM_CHUNK_BYTES = 1024 * 1024


def require_postgresql_url(database_url: str, action: str) -> str:
    """Return a PostgreSQL URL or terminate before a destructive database action."""
    if not database_url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise SystemExit(f"DATABASE_URL must point to PostgreSQL for a {action}")
    return database_url


def cli_connection_and_environment(database_url: str) -> tuple[str, dict[str, str]]:
    """Remove a URL password from process arguments and pass it through ``PGPASSWORD``.

    PostgreSQL utilities accept a connection URI, but exposing the complete URI
    can leak a password through operating-system process listings. The returned
    URI keeps the database location and optional username while the copied
    process environment carries a decoded password only when the URL contains
    one. Existing passwordless or certificate-based environment configuration
    remains intact.
    """
    postgres_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    parsed = urlsplit(postgres_url)
    if not parsed.hostname:
        raise SystemExit("DATABASE_URL must include a PostgreSQL hostname")
    host_port = parsed.netloc.rsplit("@", maxsplit=1)[-1]
    if parsed.username:
        username = quote(unquote(parsed.username), safe="")
        host_port = f"{username}@{host_port}"
    password = parsed.password
    environment = os.environ.copy()
    if password:
        environment["PGPASSWORD"] = unquote(password)
    safe_url = urlunsplit((parsed.scheme, host_port, parsed.path, parsed.query, parsed.fragment))
    return safe_url, environment


def describe_database_target(database_url: str) -> str:
    """Return a password-free database label suitable for an operator prompt."""
    parsed = urlsplit(database_url.replace("postgresql+psycopg://", "postgresql://", 1))
    database_name = parsed.path.lstrip("/") or "default"
    host = parsed.hostname or "configured-host"
    port = f":{parsed.port}" if parsed.port else ""
    return f"{database_name} on {host}{port}"


def database_name(database_url: str) -> str:
    """Return the configured database name used for a precise restore confirmation."""
    name = urlsplit(database_url.replace("postgresql+psycopg://", "postgresql://", 1)).path.lstrip("/")
    if not name:
        raise SystemExit("DATABASE_URL must include a database name for a restore")
    return name


def checksum_sidecar_path(backup_path: Path) -> Path:
    """Return the deterministic SHA-256 sidecar path for one backup artifact."""
    return backup_path.with_name(f"{backup_path.name}.sha256")


def calculate_sha256(path: Path) -> str:
    """Calculate a SHA-256 digest without loading a backup into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHECKSUM_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_checksum_sidecar(backup_path: Path) -> Path:
    """Write an owner-restricted checksum record after a backup is finalized."""
    sidecar = checksum_sidecar_path(backup_path)
    if sidecar.exists():
        raise SystemExit(f"Refusing to overwrite existing checksum sidecar: {sidecar}")
    digest = calculate_sha256(backup_path)
    temporary_sidecar = sidecar.with_name(f"{sidecar.name}.partial")
    if temporary_sidecar.exists():
        raise SystemExit(f"Refusing to overwrite incomplete checksum sidecar: {temporary_sidecar}")
    temporary_sidecar.write_text(f"{digest}  {backup_path.name}\n", encoding="ascii")
    temporary_sidecar.replace(sidecar)
    set_owner_only_permissions(sidecar)
    return sidecar


def verify_checksum_sidecar(backup_path: Path, allow_unverified: bool) -> None:
    """Require a matching checksum sidecar unless an operator explicitly overrides it."""
    sidecar = checksum_sidecar_path(backup_path)
    if not sidecar.is_file():
        if allow_unverified:
            print(f"Warning: restoring unverified legacy backup without sidecar: {backup_path}")
            return
        raise SystemExit(
            f"Checksum sidecar is required for restore: {sidecar}. "
            "Use --allow-unverified only after an operator verifies a legacy backup."
        )
    fields = sidecar.read_text(encoding="ascii").strip().split(maxsplit=1)
    if len(fields) != 2 or len(fields[0]) != 64 or fields[1] != backup_path.name:
        raise SystemExit(f"Checksum sidecar is malformed or belongs to a different backup: {sidecar}")
    expected = fields[0].lower()
    if any(character not in "0123456789abcdef" for character in expected):
        raise SystemExit(f"Checksum sidecar is malformed: {sidecar}")
    actual = calculate_sha256(backup_path)
    if not hmac.compare_digest(expected, actual):
        raise SystemExit(f"Backup checksum mismatch; restore aborted: {backup_path}")


def set_owner_only_permissions(path: Path) -> None:
    """Request owner-only file permissions on platforms that support POSIX modes."""
    try:
        path.chmod(0o600)
    except OSError as exc:
        print(f"Warning: could not set owner-only permissions on {path}: {exc}")
