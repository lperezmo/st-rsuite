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
    # Both publish paths must sign what they upload. `attestations: false`
    # would silently drop the provenance PyPI shows for each file. Scoped to
    # the step's own `with:` block so a comment elsewhere cannot satisfy it.
    blocks = {
        "release.yml": _job_block(WORKFLOW.read_text(), "publish", "bump-demo"),
        "publish.yml": WORKFLOW.with_name("publish.yml")
        .read_text()
        .split("\n  publish:\n", 1)[1],
    }
    for name, block in blocks.items():
        step = block.split("uses: pypa/gh-action-pypi-publish@", 1)[1]
        inputs = [
            line.strip()
            for line in step.split("\n      - ", 1)[0].splitlines()
            if not line.strip().startswith("#")
        ]
        assert "attestations: true" in inputs, name
        assert "attestations: false" not in inputs, name
