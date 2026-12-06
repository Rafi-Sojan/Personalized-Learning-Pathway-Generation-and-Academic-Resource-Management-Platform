"""Check whether a workstation can reproduce the repository release gates.

This script deliberately performs no installation and makes no network calls. It
is a fast, safe preflight for maintainers before they spend time running the
Python, browser, container, migration, or security commands documented in this
repository.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.check_environment import find_runtime_issues  # noqa: E402


MINIMUM_PYTHON = (3, 12)
MINIMUM_NODE = (24, 22, 1)
MINIMUM_NPM = (11, 21, 1)
VERSION_PATTERN = re.compile(r"(?<!\d)(\d+)\.(\d+)\.(\d+)(?!\d)")
NPM_EXECUTABLE = "npm.cmd" if sys.platform == "win32" else "npm"


@dataclass(frozen=True)
class CommandResult:
    """Represent a local command's availability, status, and concise output."""

    command: str
    available: bool
    returncode: int | None
    output: str


def run_command(*arguments: str) -> CommandResult:
    """Run a fixed local command without a shell and retain one diagnostic line."""
    executable = arguments[0]
    if shutil.which(executable) is None:
        return CommandResult(executable, False, None, "command not found")
    try:
        completed = subprocess.run(
            arguments,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return CommandResult(executable, True, None, str(exc))
    output = (completed.stdout or completed.stderr).strip().splitlines()
    return CommandResult(
        executable,
        True,
        completed.returncode,
        output[0] if output else "no output",
    )


def parse_version(output: str) -> tuple[int, int, int] | None:
    """Return the first semantic version in command output, or ``None`` if absent."""
    match = VERSION_PATTERN.search(output)
    if match is None:
        return None
    return tuple(int(part) for part in match.groups())


def format_version(version: tuple[int, int, int]) -> str:
    """Render a three-part version for a human-readable preflight message."""
    return ".".join(str(part) for part in version)


def find_command_version_issue(label: str, result: CommandResult, minimum: tuple[int, int, int]) -> str | None:
    """Describe a missing, failing, malformed, or old version command result."""
    if not result.available:
        return f"Install {label} {format_version(minimum)} or newer; `{result.command}` was not found."
    if result.returncode != 0:
        return f"Repair {label}; `{result.command}` did not succeed: {result.output}"
    version = parse_version(result.output)
    if version is None:
        return f"Verify {label}; its version output could not be parsed: {result.output}"
    if version < minimum:
        return f"Upgrade {label} to {format_version(minimum)} or newer; detected {format_version(version)}."
    return None


def find_release_environment_issues() -> list[str]:
    """Return all unmet local prerequisites for the documented release gates."""
    issues = list(find_runtime_issues())
    if sys.version_info[:2] < MINIMUM_PYTHON:
        issues.append(f"Use CPython {MINIMUM_PYTHON[0]}.{MINIMUM_PYTHON[1]} or newer for release verification.")

    node_issue = find_command_version_issue("Node.js", run_command("node", "--version"), MINIMUM_NODE)
    if node_issue is not None:
        issues.append(node_issue)
    npm_issue = find_command_version_issue("npm", run_command(NPM_EXECUTABLE, "--version"), MINIMUM_NPM)
    if npm_issue is not None:
        issues.append(npm_issue)

    docker = run_command("docker", "info", "--format", "{{.ServerVersion}}")
    if not docker.available:
        issues.append(
            "Install Docker Desktop and start its Linux-container engine for Compose, DAST, and restore gates."
        )
    elif docker.returncode != 0:
        issues.append(f"Start or repair the Docker daemon; `docker info` did not succeed: {docker.output}")
    elif not parse_version(docker.output):
        issues.append(f"Verify Docker daemon version output: {docker.output}")
    return issues


def main() -> int:
    """Print reproducibility status and return zero only when all prerequisites exist."""
    issues = find_release_environment_issues()
    if issues:
        print("Release-environment preflight failed:")
        print("\n".join(f"- {issue}" for issue in issues))
        return 1
    print("Release-environment preflight passed: CPython, Node/npm, and Docker are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
