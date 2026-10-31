"""Release facts: one version, three places, no drift.

The lock file once stayed at the 0.2.0 workspace version while pyproject moved
to 0.5.0 -- invisible in every other test, visible to anyone who opened
uv.lock. This module turns that drift into a red test instead of a footnote.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pyproject_version() -> str:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def lock_version() -> str:
    data = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = [entry for entry in data.get("package", []) if entry.get("name") == "specripple"]
    assert len(packages) == 1, "the workspace package must appear exactly once in uv.lock"
    return str(packages[0]["version"])


def changelog_version() -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## v(\d+\.\d+\.\d+)", text, re.MULTILINE)
    assert match, "CHANGELOG.md has no '## vX.Y.Z' heading"
    return match.group(1)


def test_version_agrees_in_pyproject_lock_and_changelog() -> None:
    assert pyproject_version() == lock_version() == changelog_version()


def test_license_is_mit_and_declared_everywhere() -> None:
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("MIT License")
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["license"] == "MIT"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "MIT" in readme
