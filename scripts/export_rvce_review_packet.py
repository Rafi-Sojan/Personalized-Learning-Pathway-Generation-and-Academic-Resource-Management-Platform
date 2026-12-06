"""Create source-linked, blank-decision CSV packets for RVCE academic review."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.validate_rvce_courses import validate_rows  # noqa: E402


CANDIDATE_COLUMNS = (
    "candidate_key",
    "program_code",
    "scheme_year",
    "semester",
    "course_code",
    "title",
    "credits",
    "category",
    "contact_hours",
    "prerequisites",
    "outcomes",
    "source_filename",
    "source_page",
    "source_checksum",
    "source_url",
    "current_status",
    "review_decision",
    "approved_program_code",
    "reviewer_name",
    "review_date",
    "review_notes",
)

CONFLICT_COLUMNS = (
    "conflict_key",
    "program_code",
    "scheme_year",
    "semester",
    "course_code",
    "candidate_title",
    "credits",
    "category",
    "source_filename",
    "source_page",
    "source_checksum",
    "source_url",
    "resolution_decision",
    "authoritative_title",
    "authoritative_source_page",
    "reviewer_name",
    "review_date",
    "review_notes",
)


def _serialized(value: object) -> str:
    """Represent structured source fields in one CSV cell without losing review evidence."""
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _candidate_key(row: dict[str, Any]) -> str:
    """Return the stable academic identity used to reconcile one candidate decision."""
    return ":".join(
        (
            str(row["program_code"]).upper(),
            str(row["scheme_year"]),
            str(row["semester"]),
            str(row["course_code"]).upper(),
        )
    )


def build_candidate_packet(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Project validated pending candidates into reviewer-safe rows with blank decision fields."""
    packet: list[dict[str, str]] = []
    for row in sorted(rows, key=lambda item: (_candidate_key(item), str(item["title"]).casefold())):
        packet.append(
            {
                "candidate_key": _candidate_key(row),
                "program_code": _serialized(row["program_code"]),
                "scheme_year": _serialized(row["scheme_year"]),
                "semester": _serialized(row["semester"]),
                "course_code": _serialized(row["course_code"]),
                "title": _serialized(row["title"]),
                "credits": _serialized(row["credits"]),
                "category": _serialized(row.get("category")),
                "contact_hours": _serialized(row.get("contact_hours")),
                "prerequisites": _serialized(row.get("prerequisites", [])),
                "outcomes": _serialized(row.get("outcomes", [])),
                "source_filename": _serialized(row["source_filename"]),
                "source_page": _serialized(row["source_page"]),
                "source_checksum": _serialized(row["source_checksum"]),
                "source_url": _serialized(row["source_url"]),
                "current_status": _serialized(row["verification_status"]),
                "review_decision": "",
                "approved_program_code": "",
                "reviewer_name": "",
                "review_date": "",
                "review_notes": "",
            }
        )
    return packet


def build_conflict_packet(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Project quarantined duplicate identities into a resolution worksheet without choosing a title."""
    packet: list[dict[str, str]] = []
    for row in sorted(rows, key=lambda item: (_candidate_key(item), str(item["title"]).casefold(), int(item["source_page"]))):
        packet.append(
            {
                "conflict_key": _candidate_key(row),
                "program_code": _serialized(row["program_code"]),
                "scheme_year": _serialized(row["scheme_year"]),
                "semester": _serialized(row["semester"]),
                "course_code": _serialized(row["course_code"]),
                "candidate_title": _serialized(row["title"]),
                "credits": _serialized(row["credits"]),
                "category": _serialized(row.get("category")),
                "source_filename": _serialized(row["source_filename"]),
                "source_page": _serialized(row["source_page"]),
                "source_checksum": _serialized(row["source_checksum"]),
                "source_url": _serialized(row["source_url"]),
                "resolution_decision": "",
                "authoritative_title": "",
                "authoritative_source_page": "",
                "reviewer_name": "",
                "review_date": "",
                "review_notes": "",
            }
        )
    return packet


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    """Write one new UTF-8 worksheet and remove only a failed partial file owned by this export."""
    try:
        with path.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="raise")
            writer.writeheader()
            writer.writerows(rows)
    except FileExistsError:
        # A pre-existing worksheet belongs to a completed or concurrent review and must survive unchanged.
        raise
    except Exception:
        # Exclusive creation proves this invocation owns the incomplete artifact, so it can be safely removed.
        path.unlink(missing_ok=True)
        raise


def _prepare_new_outputs(output_dir: Path, filenames: tuple[str, ...]) -> dict[str, Path]:
    """Create an empty packet directory while refusing to mix a new packet with existing evidence."""
    if output_dir.exists() and not output_dir.is_dir():
        raise ValueError(f"Review packet output must be a directory: {output_dir}")
    if output_dir.is_dir() and any(output_dir.iterdir()):
        raise FileExistsError(
            "Refusing to overwrite or mix review-packet evidence in a directory that is not empty; choose a new directory or archive the existing evidence: "
            + str(output_dir)
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {filename: output_dir / filename for filename in filenames}
    existing = [str(path) for path in outputs.values() if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing review-packet output; choose a new directory or archive the completed packet: "
            + ", ".join(existing)
        )
    return outputs


def export_review_packet(candidates_path: Path, conflicts_path: Path, output_dir: Path) -> tuple[Path, Path]:
    """Validate source candidates, then create separate catalog and conflict review worksheets."""
    candidates = json.loads(candidates_path.read_text(encoding="utf-8"))
    conflicts = json.loads(conflicts_path.read_text(encoding="utf-8"))
    if not isinstance(candidates, list) or not all(isinstance(row, dict) for row in candidates):
        raise ValueError("Candidate input must be a JSON array of objects")
    if not isinstance(conflicts, list) or not all(isinstance(row, dict) for row in conflicts):
        raise ValueError("Conflict input must be a JSON array of objects")
    errors = validate_rows(candidates)
    if errors:
        raise ValueError("Candidate validation failed:\n" + "\n".join(f"- {error}" for error in errors))
    outputs = _prepare_new_outputs(
        output_dir,
        ("rvce-course-review.csv", "rvce-course-conflicts-review.csv"),
    )
    candidates_output = outputs["rvce-course-review.csv"]
    conflicts_output = outputs["rvce-course-conflicts-review.csv"]
    _write_csv(candidates_output, CANDIDATE_COLUMNS, build_candidate_packet(candidates))
    try:
        _write_csv(conflicts_output, CONFLICT_COLUMNS, build_conflict_packet(conflicts))
    except Exception:
        candidates_output.unlink(missing_ok=True)
        raise
    return candidates_output, conflicts_output


def main() -> int:
    """Parse CLI arguments, create review packets, and emit their bounded record counts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=ROOT / "database" / "rvce_course_candidates.json")
    parser.add_argument("--conflicts", type=Path, default=ROOT / "database" / "rvce_course_conflicts.json")
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="New directory without existing reviewer worksheets; ignored by Git when named review-packets.",
    )
    args = parser.parse_args()
    candidates_output, conflicts_output = export_review_packet(args.candidates, args.conflicts, args.output_dir)
    candidate_count = max(0, len(candidates_output.read_text(encoding="utf-8").splitlines()) - 1)
    conflict_count = max(0, len(conflicts_output.read_text(encoding="utf-8").splitlines()) - 1)
    print(f"Created {candidate_count} candidate rows at {candidates_output}")
    print(f"Created {conflict_count} conflict rows at {conflicts_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
