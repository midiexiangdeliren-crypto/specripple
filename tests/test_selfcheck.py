"""The self-review must run the project's own suite.

`--native-tests` is the switch that turns on E16's second half: the tests that
existed before the turn are an oracle the turn cannot widen. Without it every
`REVIEW.md` ends with "原生测试未运行" and nobody notices -- the review stays
green while a change that broke an unrelated test goes unseen.

CI and the README are the two places that define how this repository checks
itself. If either drops the flag, the gate silently loses that half again, so
both are pinned here instead of being trusted to memory.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NATIVE = '--native-tests "uv run --no-sync pytest -q"'


def test_ci_review_runs_native_tests() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    review_lines = [line for line in workflow.splitlines() if "planctl.py review" in line]
    assert review_lines, "ci.yml no longer calls `planctl.py review`"
    for line in review_lines:
        assert NATIVE in line, (
            "the self-hosting review must pass --native-tests; otherwise E16's "
            f"independent oracle never runs: {line.strip()}"
        )


def test_readme_documents_native_tests() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"review {NATIVE}" in readme, (
        "README must show the same self-check command the CI runs, including "
        "--native-tests"
    )
