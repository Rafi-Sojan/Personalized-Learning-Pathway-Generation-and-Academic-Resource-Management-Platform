"""Regression tests for deterministic release-environment preflight helpers."""

from scripts.check_release_environment import CommandResult, find_command_version_issue, parse_version
from scripts import verify_release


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


def test_cpp_comment_gate_ignores_generated_compiler_probes(tmp_path, monkeypatch) -> None:
    """A local CMake build must not change which authored entry points require comments."""
    engine = tmp_path / "scoring-engine"
    header = engine / "include/scoring/scorer.hpp"
    header.parent.mkdir(parents=True)
    header.touch()
    authored = engine / "src/main.cpp"
    generated = engine / "build/CMakeFiles/CompilerIdCXX/CMakeCXXCompilerId.cpp"
    for entry in (authored, generated):
        entry.parent.mkdir(parents=True)
        entry.write_text("int main() { return 0; }\n", encoding="utf-8")
    monkeypatch.setattr(verify_release, "ROOT", tmp_path)
    _, findings = verify_release.verify_cpp_api_comments()
    assert findings == ["missing C++ entry-point comment: scoring-engine/src/main.cpp:1"]
