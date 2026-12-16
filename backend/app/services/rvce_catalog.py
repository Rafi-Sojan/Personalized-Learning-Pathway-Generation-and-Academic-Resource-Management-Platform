"""Read-only RVCE catalog access for the API and import tooling."""

import json
from functools import lru_cache
from typing import Any

from ml.preprocessing.rvce_catalog import DEFAULT_CATALOG_PATH, load_rvce_catalog


@lru_cache(maxsize=1)
def get_rvce_catalog() -> dict[str, Any]:
    """Load the repository's validated RVCE manifest from supported package layouts."""
    return load_rvce_catalog()


def canonical_program(code: str, scheme_year: int | None = None, semester: int | None = None) -> str:
    """Resolve branch aliases and, for a complete scope, validate the applicable scheme."""
    catalog = get_rvce_catalog()
    key = code.strip().upper()
    for program in catalog["program_schemes"]:
        if key not in (program["code"], *program.get("aliases", [])):
            continue
        if semester is not None and scheme_year is not None:
            allowed = catalog["common_first_year_schemes"] if semester <= 2 else program["schemes"]
            if scheme_year not in allowed:
                raise ValueError("Scheme is not catalogued for this RVCE branch and semester")
        return str(program["code"])
    raise ValueError("Program code is not in the RVCE catalog")


@lru_cache(maxsize=1)
def get_source_manifest() -> dict[str, Any]:
    """Read the source inventory shipped alongside the program and scheme catalog."""
    return json.loads(DEFAULT_CATALOG_PATH.with_name("rvce_source_documents.json").read_text(encoding="utf-8"))
