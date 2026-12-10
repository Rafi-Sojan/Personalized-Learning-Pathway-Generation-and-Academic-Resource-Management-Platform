"""Shared, dependency-free safeguards for PostgreSQL backup and restore commands."""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Iterator
from contextlib import contextmanager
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
    password = unquote(parsed.password) if parsed.password is not None else None
    options = []
    for option in parsed.query.split("&"):
        key, _, value = option.partition("=")
        key = unquote(key)
        if key == "password":
            password = unquote(value)
        elif key in {"dbname", "host", "hostaddr", "port", "service"}:
            raise SystemExit(f"Specify the database target in the URL authority and path, without the {key} option")
        elif option:
            options.append(option)
    environment = os.environ.copy()
    if password is not None:
        environment["PGPASSWORD"] = password
    safe_url = urlunsplit((parsed.scheme, host_port, parsed.path, "&".join(options), parsed.fragment))
    return safe_url, environment


def describe_database_target(database_url: str) -> str:
    """Return a password-free database label suitable for an operator prompt."""
    parsed = urlsplit(database_url.replace("postgresql+psycopg://", "postgresql://", 1))
    name = unquote(parsed.path.removeprefix("/")) or "default"
    host = parsed.hostname or "configured-host"
    port = f":{parsed.port}" if parsed.port else ""
    return f"{name} on {host}{port}"


def database_name(database_url: str) -> str:
    """Return the configured database name used for a precise restore confirmation."""
    name = unquote(urlsplit(database_url).path.removeprefix("/"))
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


@contextmanager
def reserved_partial(destination: Path) -> Iterator[Path]:
    """Claim a private same-directory staging file and release only this writer's claim."""
    temporary = destination.with_name(f"{destination.name}.partial")
    try:
        descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise SystemExit(f"Refusing to overwrite incomplete backup artifact: {temporary}") from exc
    try:
        os.close(descriptor)
        yield temporary
    finally:
        temporary.unlink(missing_ok=True)


def write_checksum_sidecar(backup_path: Path) -> Path:
    """Write an owner-restricted checksum record after a backup is finalized."""
    sidecar = checksum_sidecar_path(backup_path)
    if sidecar.exists():
        raise SystemExit(f"Refusing to overwrite existing checksum sidecar: {sidecar}")
    digest = calculate_sha256(backup_path)
    with reserved_partial(sidecar) as temporary:
        temporary.write_text(f"{digest}  {backup_path.name}\n", encoding="utf-8")
        os.link(temporary, sidecar)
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
    record = sidecar.read_text(encoding="utf-8").rstrip("\r\n")
    fields = record.split("  ", maxsplit=1) if "  " in record[:66] else record.split(maxsplit=1)
    if len(fields) != 2 or len(fields[0]) != 64 or fields[1] != backup_path.name:
        raise SystemExit(f"Checksum sidecar is malformed or belongs to a different backup: {sidecar}")
    expected = fields[0].lower()
    if any(character not in "0123456789abcdef" for character in expected):
        raise SystemExit(f"Checksum sidecar is malformed: {sidecar}")
    actual = calculate_sha256(backup_path)
    if not hmac.compare_digest(expected, actual):
        raise SystemExit(f"Backup checksum mismatch; restore aborted: {backup_path}")
