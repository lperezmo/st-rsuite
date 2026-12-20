"""Regression guards for the hardening every workflow file shares.

Text-based on purpose, like test_release_workflow_security: the checks run in
the browser-less suite without adding a YAML parser to the dev dependencies.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WORKFLOWS = sorted(
    (Path(__file__).parent.parent / ".github" / "workflows").glob("*.yml")
)

_USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)")
_PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
_RUN = re.compile(r"^(\s*)(?:-\s+)?run:\s*(.*)$")


def _run_scripts(source: str) -> list[str]:
    """Return the script text of every ``run:`` step, inline or block."""
    scripts = []
    lines = source.splitlines()
    i = 0
    while i < len(lines):
        match = _RUN.match(lines[i])
        i += 1
        if not match:
            continue
        indent, rest = len(match.group(1)), match.group(2)
        if rest and rest[0] not in "|>":
            scripts.append(rest)
            continue
        block = []
        while i < len(lines) and (
            not lines[i].strip()
            or len(lines[i]) - len(lines[i].lstrip()) > indent
        ):
            block.append(lines[i])
            i += 1
        scripts.append("\n".join(block))
    return scripts


def test_workflows_are_discovered():
    assert WORKFLOWS, "no workflow files found; the checks below would be vacuous"


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_actions_are_pinned_to_a_commit(workflow: Path):
    # A tag or branch ref can be moved to different code after review; a full
    # commit SHA cannot.
    for line in workflow.read_text().splitlines():
        match = _USES.match(line)
        if match and not match.group(1).startswith("./"):
            assert _PINNED.match(match.group(1)), (
                f"{workflow.name}: '{match.group(1)}' is not pinned to a full "
                "commit SHA"
            )


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_scripts_take_expressions_through_env(workflow: Path):
    # ${{ }} is substituted into the script before the shell parses it, so a
    # value containing shell syntax would run as code. Passing it through env
    # keeps it data.
    scripts = _run_scripts(workflow.read_text())
    assert scripts, f"{workflow.name}: found no run steps to check"
    for script in scripts:
        assert "${{" not in script, (
            f"{workflow.name}: a run step interpolates an expression into its "
            f"script; pass it through env instead:\n{script}"
        )


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_workflow_sets_top_level_permissions(workflow: Path):
    # Without this a job that omits its own block inherits the repository
    # default, which is a setting outside the repo and can change.
    assert re.search(r"^permissions:", workflow.read_text(), re.MULTILINE), (
        f"{workflow.name} has no top-level permissions block"
    )
