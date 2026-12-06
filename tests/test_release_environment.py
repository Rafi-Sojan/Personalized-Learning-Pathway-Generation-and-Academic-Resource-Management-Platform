"""Regression tests for deterministic release-environment preflight helpers."""

from scripts.check_release_environment import CommandResult, find_command_version_issue, parse_version


def test_parse_version_and_command_requirement_diagnostics() -> None:
    """Parse semantic versions and retain actionable failures for each command state."""
    minimum = (24, 22, 1)
    assert parse_version("v24.22.1") == minimum
    assert parse_version("unavailable") is None
    assert find_command_version_issue("Node.js", CommandResult("node", True, 0, "v24.22.1"), minimum) is None
    assert find_command_version_issue("Node.js", CommandResult("node", True, 0, "v24.11.1"), minimum) == (
        "Upgrade Node.js to 24.22.1 or newer; detected 24.11.1."
    )
    assert find_command_version_issue("Node.js", CommandResult("node", False, None, "command not found"), minimum) == (
        "Install Node.js 24.22.1 or newer; `node` was not found."
    )
    assert find_command_version_issue("Node.js", CommandResult("node", True, 1, "broken command"), minimum) == (
        "Repair Node.js; `node` did not succeed: broken command"
    )
