"""Privilege-boundary guard for the automated release workflow."""

from pathlib import Path

WORKFLOW = Path(__file__).parent.parent / ".github" / "workflows" / "release.yml"


def _job_block(source: str, name: str, next_name: str) -> str:
    return source.split(f"\n  {name}:\n", 1)[1].split(f"\n  {next_name}:\n", 1)[0]


def test_build_dependencies_never_run_with_pypi_oidc():
    source = WORKFLOW.read_text()
    build = _job_block(source, "build-dist", "upload-release-assets")
    upload = _job_block(source, "upload-release-assets", "publish")
    publish = _job_block(source, "publish", "bump-demo")

    assert "contents: read" in build
    assert "id-token: write" not in build
    assert "bun install --frozen-lockfile" in build and "python -m build" in build

    assert "contents: write" in upload
    assert "id-token: write" not in upload

    assert "id-token: write" in publish
    assert "contents: write" not in publish
    assert "bun install" not in publish
    assert "python -m build" not in publish
    assert "python -m pip install" not in publish
    assert "uses: actions/download-artifact@" in publish
    assert "uses: pypa/gh-action-pypi-publish@" in publish


def test_pypi_uploads_carry_attestations():
    # The publish step must sign what it uploads. `attestations: false` would
    # silently drop the provenance PyPI shows for each file. Scoped to the
    # step's own `with:` block so a comment elsewhere cannot satisfy it.
    publish = _job_block(WORKFLOW.read_text(), "publish", "bump-demo")
    step = publish.split("uses: pypa/gh-action-pypi-publish@", 1)[1]
    inputs = [
        line.strip()
        for line in step.split("\n      - ", 1)[0].splitlines()
        if not line.strip().startswith("#")
    ]
    assert "attestations: true" in inputs
    assert "attestations: false" not in inputs


def test_release_workflow_is_the_only_pypi_publisher():
    # PyPI trusts exactly one publisher: release.yml in the `pypi` environment.
    # A second workflow holding id-token: write in that environment would be a
    # second way to mint an upload token, and it would not be covered by the
    # job-boundary checks above.
    workflows = WORKFLOW.parent.glob("*.yml")
    others = [
        path.name
        for path in workflows
        if path != WORKFLOW
        and (
            "environment: pypi" in path.read_text()
            or "gh-action-pypi-publish" in path.read_text()
        )
    ]
    assert not others, f"unexpected PyPI publishing workflows: {others}"
