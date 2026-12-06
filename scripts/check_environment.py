"""Validate that the local Python runtime can install the project's pinned wheels."""

from __future__ import annotations

import platform
import sys
import sysconfig


MINIMUM_PYTHON = (3, 11)
UNSUPPORTED_PLATFORM_MARKERS = ("mingw", "msys", "cygwin")


def find_runtime_issues() -> list[str]:
    """Return actionable errors for interpreters unsupported by pinned dependencies.

    The API stack includes binary wheels such as Pydantic Core and Ruff.  MSYS2
    Python does not use a compatible wheel platform tag, so allowing installation
    to continue produces a lengthy, misleading source-build failure.
    """
    issues: list[str] = []
    if sys.implementation.name != "cpython":
        issues.append("Use CPython rather than an alternative Python implementation.")
    if sys.version_info < MINIMUM_PYTHON:
        issues.append(f"Use Python {MINIMUM_PYTHON[0]}.{MINIMUM_PYTHON[1]} or newer.")
    wheel_platform = sysconfig.get_platform().lower()
    if any(marker in wheel_platform for marker in UNSUPPORTED_PLATFORM_MARKERS):
        issues.append(
            "MSYS2/Cygwin Python is unsupported because the pinned binary dependencies "
            "do not publish compatible wheels. Install the official Windows CPython build."
        )
    return issues


def main() -> int:
    """Print runtime compatibility guidance and return a CI-friendly status code."""
    issues = find_runtime_issues()
    if issues:
        print("Unsupported local Python runtime:")
        print("\n".join(f"- {issue}" for issue in issues))
        print(f"Detected: {platform.python_implementation()} {platform.python_version()} on {sys.platform}")
        return 1
    print(f"Python runtime supported: {platform.python_implementation()} {platform.python_version()} on {sys.platform}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
