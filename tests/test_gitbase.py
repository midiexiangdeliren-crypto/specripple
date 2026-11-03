"""Entry-level git baseline: changed entries, and impact for a deleted one.

The point of the second half is that a deleted artifact still has edges: its own
links (only in the baseline) and the current entries that depended on it. Both
are needed, so the test asserts a dependent is found *after* deletion.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from specripple.cli import app
from specripple.gitbase import changed_artifacts, find_entry_at_revision

runner = CliRunner()


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _write(root: Path, folder: str, name: str, frontmatter: str, body: str = "") -> Path:
    target = root / "artifacts" / folder / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"---\n{frontmatter}\n---\n{body}\n", encoding="utf-8")
    return target


def _repo(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "test")
    _git(root, "config", "commit.gpgsign", "false")
    _write(root, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Refund window\nstatus: active\n"
           "links:\n  - to: TASK-001\n    kind: realized-by\n")
    _write(root, "tasks", "TASK-001.md",
           "id: TASK-001\ntype: task\ntitle: Implement\nstatus: active\ndepends_on: [REQ-001]\n")
    _write(root, "tasks", "TASK-002.md",
           "id: TASK-002\ntype: task\ntitle: Downstream\nstatus: active\ndepends_on: [REQ-001]\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "baseline")


def test_changes_reports_modified_added_and_deleted(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)

    _write(project, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Refund window (30 days)\nstatus: active\n")
    _write(project, "spec", "REQ-002.md", "id: REQ-002\ntype: req\ntitle: New\nstatus: draft\n")
    (project / "artifacts" / "tasks" / "TASK-002.md").unlink()

    result = changed_artifacts(project, "HEAD")
    assert [item["id"] for item in result["modified"]] == ["REQ-001"]
    assert [item["id"] for item in result["added"]] == ["REQ-002"]
    assert [item["id"] for item in result["deleted"]] == ["TASK-002"]


def test_an_unchanged_tree_reports_nothing(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)
    assert changed_artifacts(project, "HEAD") == {"added": [], "modified": [], "deleted": []}


def test_impact_still_works_after_the_entry_is_deleted(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)
    (project / "artifacts" / "spec" / "REQ-001.md").unlink()

    result = runner.invoke(app, ["impact", "REQ-001", "--json", "--root", str(project)])
    assert result.exit_code == 0, result.output
    payload = __import__("json").loads(result.output)
    # reverse edges come from the current tree, outgoing edges from the baseline
    assert payload["historical"] == {"rev": "HEAD", "deleted": True}
    assert [node["id"] for node in payload["impacts"]] == ["TASK-001", "TASK-002"]


def test_a_live_entry_has_no_historical_marker(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)
    result = runner.invoke(app, ["impact", "REQ-001", "--json", "--root", str(project)])
    assert result.exit_code == 0, result.output
    assert "historical" not in __import__("json").loads(result.output)


def test_deleted_entry_keeps_its_outgoing_links(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)
    (project / "artifacts" / "spec" / "REQ-001.md").unlink()

    result = runner.invoke(app, ["impact", "REQ-001", "--json", "--root", str(project)])
    payload = __import__("json").loads(result.output)
    edges = {node["id"]: node["edges"] for node in payload["impacts"]}
    assert edges["TASK-001"] == ["realized-by"]


def test_find_entry_at_revision_returns_the_old_content(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)
    (project / "artifacts" / "spec" / "REQ-001.md").unlink()

    found = find_entry_at_revision(project, "HEAD", "REQ-001")
    assert found is not None and found.title == "Refund window"
    assert find_entry_at_revision(project, "HEAD", "REQ-999") is None


def test_changes_outside_a_git_repository_is_a_configuration_error(tmp_path: Path):
    _write(tmp_path, "spec", "REQ-001.md", "id: REQ-001\ntype: req\ntitle: Lone\nstatus: draft\n")
    result = runner.invoke(app, ["changes", "--root", str(tmp_path)])
    assert result.exit_code == 2
    assert "not a git repository" in result.output


def test_unknown_id_without_a_baseline_copy_is_still_an_error(tmp_path: Path):
    project = tmp_path / "proj"
    _repo(project)
    result = runner.invoke(app, ["impact", "REQ-999", "--root", str(project)])
    assert result.exit_code == 2
