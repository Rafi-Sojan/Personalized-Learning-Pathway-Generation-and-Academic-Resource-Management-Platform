"""Report pending RVCE source coverage and academic decisions offline, without publishing rows."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.preprocessing.rvce_catalog import validate_rvce_catalog  # noqa: E402
from scripts.export_rvce_review_packet import build_candidate_packet, build_conflict_packet  # noqa: E402
from scripts.validate_rvce_courses import validate_snapshot  # noqa: E402

DATA = ROOT / "database"
UNMAPPED = "BE-UNMAPPED"
Scope = tuple[str, int, int]
Row = dict[str, Any]


def _requested_scope(value: str, catalog: Row) -> Scope:
    """Resolve a comparison cell using the same aliases and first-year rules as course validation."""
    try:
        code, year, term = value.upper().split(":")
        scheme, semester = int(year), int(term)
    except ValueError as exc:
        raise ValueError(f"Expected PROGRAM:YEAR:SEMESTER, got {value!r}") from exc
    for program in catalog["program_schemes"]:
        if code in (program["code"], *program.get("aliases", [])):
            schemes = catalog["common_first_year_schemes"] if semester in (1, 2) else program["schemes"]
            if scheme in schemes and 1 <= semester <= 8:
                return program["code"], scheme, semester
    raise ValueError(f"Unsupported RVCE comparison scope: {value}")


def _scope(row: Row) -> Scope:
    """Read a program/scheme/semester cell from a source row or worksheet projection."""
    return row["program_code"].upper(), int(row["scheme_year"]), int(row["semester"])


def _validate_inputs(candidates: list[Row], conflicts: list[Row], schema: Row, catalog: Row, manifest: Row) -> None:
    """Require pending page evidence and a consistent source scope for both review queues."""
    validate_rvce_catalog(catalog)
    if manifest["institution"] != "RVCE" or manifest["source_url"] != catalog["institution"]["source_url"]:
        raise ValueError("Source inventory does not match the RVCE catalog")
    sources = {doc["relative_path"]: doc for doc in manifest["documents"]}
    if len(sources) != len(manifest["documents"]):
        raise ValueError("Duplicate inventory path")
    errors = validate_snapshot(candidates, schema, catalog, manifest, pending_only=True)
    if errors:
        raise ValueError("Candidates: " + "\n".join(errors))
    if not isinstance(conflicts, list):
        raise ValueError("Conflicts must be a JSON array")
    # Quarantined alternatives intentionally share identities. Validate each in isolation
    # before checking the group, preserving duplicate rejection for ordinary candidates.
    for index, row in enumerate(conflicts, 1):
        errors = validate_snapshot([row], schema, catalog, manifest, pending_only=True)
        if errors:
            raise ValueError(f"Conflict {index}: " + "\n".join(errors))
    for row in candidates + conflicts:
        source = sources[row["source_filename"]]
        if row["course_code"] != row["course_code"].strip():
            raise ValueError(f"Ambiguous whitespace in course_code: {row['course_code']!r}")
        code, scheme, semester = _scope(row)
        if code != source["program_code"] or scheme != source["scheme_year"] or semester not in source["semesters"]:
            raise ValueError(f"{row['course_code']}: inconsistent inventory scope for {row['source_filename']}")


def _group_conflicts(packet: list[Row], conflicts: list[Row]) -> dict[str, list[Row]]:
    """Keep every competing title and reject ambiguous or overlapping worksheet identities."""
    keys = {row["candidate_key"] for row in packet}
    groups: dict[str, list[Row]] = defaultdict(list)
    for alternative in build_conflict_packet(conflicts):
        key = alternative["conflict_key"]
        if key in keys:
            raise ValueError(f"Quarantined identity also present in candidates: {key}")
        groups[key].append(alternative)
    for key, alternatives in groups.items():
        titles = {" ".join(row["candidate_title"].casefold().split()) for row in alternatives}
        if len(titles) < 2:
            raise ValueError(f"Expected competing titles for {key}")
        evidence = {
            (row["source_checksum"].lower(), row["source_page"], " ".join(row["candidate_title"].casefold().split()))
            for row in alternatives
        }
        if len(evidence) != len(alternatives):
            raise ValueError(f"Duplicate conflict evidence for {key}")
    return dict(groups)


def _coverage(documents: list[Row], packet: list[Row], conflicts: list[Row], catalog: Row) -> dict[Scope, Row]:
    """Start from inventoried terms so empty extractions remain visible and alternatives stay separate."""
    indexed = {
        (item["scope"], item["scheme_year"], term)
        for item in catalog["document_matrix"] for term in item["semesters"]
    }
    cells: dict[Scope, Row] = {}
    for document in sorted(documents, key=lambda doc: doc["relative_path"]):
        code, year = document["program_code"], document["scheme_year"]
        for term in document["semesters"]:
            index_scope = "BE" if code == UNMAPPED else "program-specific"
            cell = cells.setdefault((code, year, term), {
                "program_code": code, "scheme_year": year, "semester": term,
                "in_document_matrix": (index_scope, year, term) in indexed,
                "source_filenames": [], "candidate_keys": [], "conflict_rows": 0,
            })
            cell["source_filenames"].append(document["relative_path"])
    for row in packet:
        cells[_scope(row)]["candidate_keys"].append(row["candidate_key"])
    for row in conflicts:
        cells[_scope(row)]["conflict_rows"] += 1
    for cell in cells.values():
        cell["pending_candidates"] = len(cell["candidate_keys"])
    return dict(sorted(cells.items()))


def _compare(scope: Scope, cells: dict[Scope, Row]) -> Row:
    """Expose gaps for requested branches without allocating common rows to any branch."""
    code, year, term = scope
    direct = cells.get(scope, {})
    common = cells.get((UNMAPPED, year, term), {}) if term in (1, 2) else {}
    pending = direct.get("pending_candidates", 0)
    actions = []
    if not direct and not common:
        actions.append("obtain_authorized_source")
    if (direct and not pending) or (common and not common["pending_candidates"]):
        actions.append("check_empty_extraction")
    if pending:
        actions.append("review_candidates")
    if common.get("pending_candidates"):
        actions.append("review_stream_table")
    if direct.get("conflict_rows") or common.get("conflict_rows"):
        actions.append("resolve_conflict")
    if any(cell and not cell["in_document_matrix"] for cell in (direct, common)):
        actions.append("reconcile_document_matrix")
    return {
        "program_code": code, "scheme_year": year, "semester": term,
        "branch_candidates": pending, "unmapped_pool": common.get("pending_candidates", 0),
        "actions": actions,
    }


def review_catalog(
    candidates_path: Path = DATA / "rvce_course_candidates.json",
    conflicts_path: Path = DATA / "rvce_course_conflicts.json",
    scopes: tuple[str, ...] = (),
) -> Row:
    """Fingerprint and validate a single local snapshot, then list unresolved worksheet decisions."""
    paths = {
        "candidates": candidates_path, "conflicts": conflicts_path,
        "catalog": DATA / "rvce_catalog.json", "inventory": DATA / "rvce_source_documents.json",
        "schema": DATA / "rvce-course-record.schema.json",
    }
    raw = {name: path.read_bytes() for name, path in paths.items()}
    inputs = {name: json.loads(data) for name, data in raw.items()}
    candidates, conflicts = inputs["candidates"], inputs["conflicts"]
    catalog, manifest = inputs["catalog"], inputs["inventory"]
    _validate_inputs(candidates, conflicts, inputs["schema"], catalog, manifest)
    packet = build_candidate_packet(candidates)
    groups = _group_conflicts(packet, conflicts)
    unmapped = [row for row in packet if row["program_code"].upper() == UNMAPPED]
    # A second numeral may have been captured from the semester heading. Preserve
    # the printed evidence for review without rewriting titles or splitting terms.
    heading_checks = [
        row["candidate_key"] for row in packet
        if re.match(r"^\s*/\s*(?:[IV]+|[1-8])\b", row["title"], re.IGNORECASE)
    ]
    cells = _coverage(manifest["documents"], packet, conflicts, catalog)
    requested = sorted({_requested_scope(value, catalog) for value in scopes})
    return {
        "basis": "Pending extraction and source inventory only. Scope, rights and academic decisions remain open.",
        "input_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()},
        "source_url": manifest["source_url"],
        "counts": {
            "inventory_documents": len(manifest["documents"]), "inventory_cells": len(cells),
            "cells_with_candidates": sum(bool(cell["pending_candidates"]) for cell in cells.values()),
            "cells_outside_document_matrix": sum(not cell["in_document_matrix"] for cell in cells.values()),
            "title_semester_checks": len(heading_checks),
            "pending_candidates": len(packet), "branch_candidates": len(packet) - len(unmapped),
            "first_year_unmapped": len(unmapped), "conflict_rows": len(conflicts), "conflict_groups": len(groups),
        },
        "coverage": list(cells.values()),
        "title_semester_review_keys": heading_checks,
        "requested_scope": [_compare(scope, cells) for scope in requested],
        "branch_review": [row for row in packet if row["program_code"].upper() != UNMAPPED],
        "first_year_review": unmapped,
        "conflict_review": groups,
    }


def main() -> int:
    """Print reproducible JSON to stdout and diagnose invalid inputs without emitting a partial report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=DATA / "rvce_course_candidates.json")
    parser.add_argument("--conflicts", type=Path, default=DATA / "rvce_course_conflicts.json")
    parser.add_argument("--scope", action="append", default=[], help="Repeat PROGRAM:YEAR:SEMESTER for comparison")
    parser.add_argument("--summary", action="store_true", help="Omit worksheet details and per-cell candidate keys")
    args = parser.parse_args()
    try:
        report = review_catalog(args.candidates, args.conflicts, tuple(args.scope))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Catalog review failed: {exc}", file=sys.stderr)
        return 1
    if args.summary:
        del report["branch_review"], report["first_year_review"], report["conflict_review"]
        del report["title_semester_review_keys"]
        for cell in report["coverage"]:
            del cell["candidate_keys"]
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
