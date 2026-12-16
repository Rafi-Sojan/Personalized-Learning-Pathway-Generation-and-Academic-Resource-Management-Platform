"""Validate source-backed RVCE course rows before database import."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.preprocessing.rvce_catalog import load_rvce_catalog  # noqa: E402


def _field_error(field: str, value: Any, rules: dict[str, Any]) -> str | None:
    """Check the field constraints used by the checked-in course record schema."""
    kind = rules["type"]
    if isinstance(kind, list):
        if value is None and "null" in kind:
            return None
        kind, = (item for item in kind if item != "null")
    if kind == "string":
        if not isinstance(value, str):
            return "must be a string"
        if len(value) < rules.get("minLength", 0) or len(value) > rules.get("maxLength", math.inf):
            return "has an invalid length"
        if field in ("course_code", "title") and not value.strip():
            return "must not be blank"
        if "enum" in rules and value not in rules["enum"]:
            return f"must be one of {', '.join(rules['enum'])}"
        if "pattern" in rules and not re.fullmatch(rules["pattern"], value):
            return "must be a hexadecimal SHA-256 digest"
    elif kind == "array":
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            return "must be an array of strings"
    else:
        numeric_type = int if kind == "integer" else (int, float)
        if isinstance(value, bool) or not isinstance(value, numeric_type):
            return f"must be {'an integer' if kind == 'integer' else 'a number'}"
        if isinstance(value, float) and not math.isfinite(value):
            return "must be finite"
        if "exclusiveMinimum" in rules and value <= rules["exclusiveMinimum"]:
            return f"must be greater than {rules['exclusiveMinimum']}"
        if "minimum" in rules and value < rules["minimum"]:
            return f"must be at least {rules['minimum']}"
        if "maximum" in rules and value > rules["maximum"]:
            return f"must be at most {rules['maximum']}"
    return None


def validate_rows(rows: object, *, pending_only: bool = False) -> list[str]:
    """Check identity, catalog scope, status, and page-level source provenance for rows."""
    schema = json.loads((ROOT / "database" / "rvce-course-record.schema.json").read_text(encoding="utf-8"))
    source_manifest_path = ROOT / "database" / "rvce_source_documents.json"
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    return validate_snapshot(rows, schema, load_rvce_catalog(), source_manifest, pending_only=pending_only)


def validate_snapshot(
    rows: object,
    schema: dict[str, Any],
    catalog: dict[str, Any],
    source_manifest: dict[str, Any],
    *,
    pending_only: bool,
) -> list[str]:
    """Apply the same preflight to the exact in-memory inputs fingerprinted by the coverage report."""
    if not isinstance(rows, list):
        return ["Course records must be a JSON array"]
    properties = schema["properties"]
    required = set(schema["required"])
    programs = {program["code"]: set(program["schemes"]) for program in catalog["program_schemes"]}
    aliases = {alias: program["code"] for program in catalog["program_schemes"] for alias in program.get("aliases", [])}
    common_schemes = set(catalog["common_first_year_schemes"])
    sources = {item["relative_path"]: item for item in source_manifest["documents"]}
    errors: list[str] = []
    seen: set[tuple[str, int, int, str]] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            errors.append(f"row {index}: must be a JSON object")
            continue
        before = len(errors)
        missing = required - row.keys()
        if missing:
            errors.append(f"row {index}: missing fields {sorted(missing)}")
        for field, value in row.items():
            if field not in properties:
                errors.append(f"row {index}: unexpected field {field}")
            elif error := _field_error(field, value, properties[field]):
                errors.append(f"row {index}: {field} {error}")
        if len(errors) != before:
            continue
        program_code = row["program_code"].upper()
        normalized_code = aliases.get(program_code, program_code)
        scheme_year = row["scheme_year"]
        semester = row["semester"]
        if normalized_code == "BE-UNMAPPED":
            if semester not in (1, 2):
                errors.append(f"row {index}: BE-UNMAPPED records are limited to semesters 1 and 2")
            if scheme_year not in common_schemes:
                errors.append(f"row {index}: unsupported common first-year scheme {scheme_year}")
        elif normalized_code not in programs:
            errors.append(f"row {index}: unknown RVCE program code {program_code}")
        elif semester in (1, 2):
            if scheme_year not in common_schemes:
                errors.append(f"row {index}: unsupported common first-year scheme {scheme_year}")
        elif scheme_year not in programs.get(normalized_code, set()):
            errors.append(f"row {index}: scheme {scheme_year} is not catalogued for {normalized_code}")
        if pending_only and row["verification_status"] != "pending_review":
            errors.append(f"row {index}: verification_status must be pending_review for batch import")
        source = sources.get(row["source_filename"])
        if source is None:
            errors.append(f"row {index}: source_filename is not in the inventoried RVCE document set")
        else:
            if source["sha256"].lower() != row["source_checksum"].lower():
                errors.append(f"row {index}: source_checksum does not match the inventoried PDF")
            if row["source_page"] > source["pages"]:
                errors.append(f"row {index}: source_page must identify a page in the inventoried PDF")
        if row["source_url"] != source_manifest["source_url"]:
            errors.append(f"row {index}: source_url must match the official RVCE syllabus index")
        identity = (normalized_code, scheme_year, semester, row["course_code"].upper())
        if identity in seen:
            errors.append(f"row {index}: duplicate course identity {identity}")
        seen.add(identity)
    return errors


def load_validated_rows(path: Path, *, pending_only: bool = False) -> list[dict[str, Any]]:
    """Read once so the caller consumes the same rows that passed preflight."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Could not read course records as JSON from {path}: {exc}") from exc
    errors = validate_rows(rows, pending_only=pending_only)
    if errors:
        raise ValueError("RVCE course validation failed:\n" + "\n".join(f"- {error}" for error in errors))
    return rows


def main() -> int:
    """Validate a candidate JSON file and return a process status suitable for CI."""
    parser = argparse.ArgumentParser()
    parser.add_argument("records", type=Path, help="JSON array of source-backed RVCE course records")
    args = parser.parse_args()
    try:
        rows = load_validated_rows(args.records)
    except ValueError as exc:
        print(exc)
        return 1
    print(f"RVCE course validation passed: {len(rows)} source-backed records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
