"""Read-only RVCE catalog access for the API and import tooling."""

import json
from functools import lru_cache
from typing import Any

from ml.preprocessing.rvce_catalog import DEFAULT_CATALOG_PATH, load_rvce_catalog


@lru_cache(maxsize=1)
def get_rvce_catalog() -> dict[str, Any]:
    """Load the repository's validated RVCE manifest from supported package layouts."""
    return load_rvce_catalog()


@lru_cache(maxsize=1)
def get_source_manifest() -> dict[str, Any]:
    """Read the source inventory shipped alongside the program and scheme catalog."""
    return json.loads(DEFAULT_CATALOG_PATH.with_name("rvce_source_documents.json").read_text(encoding="utf-8"))
