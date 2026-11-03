"""Declared sources: impact output carries file paths, plus the two diagnostics.

The claim under test is narrow on purpose: `sources` is a *declaration*. The
tool never infers that a file implements an entry, it only reports who claimed
the file and whether that claim still points at something real.
"""

from pathlib import Path

from specripple.detect import detect
from specripple.impact import compute_impact
from specripple.index_build import build_index
from specripple.repo import load_entries


def _entry(root: Path, folder: str, name: str, frontmatter: str, body: str = "") -> None:
    target = root / "artifacts" / folder
    target.mkdir(parents=True, exist_ok=True)
    (target / name).write_text(f"---\n{frontmatter}\n---\n{body}\n", encoding="utf-8")


def _demo(root: Path) -> None:
    """REQ-001 <- TASK-001 (link), plus an unrelated CON-001."""
    _entry(root, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Refund window\nstatus: active\n"
           "sources:\n  - src/refund.py\n  - tests/test_refund.py\n")
    _entry(root, "tasks", "TASK-001.md",
           "id: TASK-001\ntype: task\ntitle: Implement the window\nstatus: active\n"
           "depends_on: [REQ-001]\nsources:\n  - src/refund.py\n")
    _entry(root, "constitution", "CON-001.md",
           "id: CON-001\ntype: con\ntitle: Money rules\nstatus: active\n")
    (root / "src").mkdir(exist_ok=True)
    (root / "tests").mkdir(exist_ok=True)
    (root / "src" / "refund.py").write_text("WINDOW = 30\n", encoding="utf-8")
    (root / "tests" / "test_refund.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")


def test_impact_lists_files_with_the_declaring_artifacts(tmp_path: Path):
    _demo(tmp_path)
    result = compute_impact(load_entries(tmp_path), "REQ-001")

    payload = {item["path"]: item["via"] for item in result["files"]}
    assert payload == {
        "src/refund.py": ["REQ-001", "TASK-001"],
        "tests/test_refund.py": ["REQ-001"],
    }
    assert [item["path"] for item in result["files"]] == sorted(payload)


def test_a_shared_file_appears_once_with_every_claimant(tmp_path: Path):
    _demo(tmp_path)
    result = compute_impact(load_entries(tmp_path), "REQ-001")

    shared = [item for item in result["files"] if item["path"] == "src/refund.py"]
    assert len(shared) == 1
    assert shared[0]["via"] == ["REQ-001", "TASK-001"]


def test_an_entry_without_sources_contributes_nothing(tmp_path: Path):
    _demo(tmp_path)
    entries = load_entries(tmp_path)
    result = compute_impact(entries, "CON-001")

    assert result["files"] == []
    assert result["impacts"] == []


def test_impact_nodes_carry_their_own_sources(tmp_path: Path):
    _demo(tmp_path)
    result = compute_impact(load_entries(tmp_path), "REQ-001")

    by_id = {node["id"]: node for node in result["impacts"]}
    assert by_id["TASK-001"]["sources"] == ["src/refund.py"]


def test_duplicate_declarations_collapse_in_author_order(tmp_path: Path):
    _entry(tmp_path, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Refund window\nstatus: active\n"
           "sources:\n  - src/b.py\n  - src/a.py\n  - src/b.py\n")
    (tmp_path / "src").mkdir()
    for name in ("a.py", "b.py"):
        (tmp_path / "src" / name).write_text("x = 1\n", encoding="utf-8")

    entry = load_entries(tmp_path)[0]
    assert entry.sources == ["src/b.py", "src/a.py"]


def test_missing_source_is_medium_and_does_not_hide_other_entries(tmp_path: Path):
    _demo(tmp_path)
    _entry(tmp_path, "spec", "REQ-002.md",
           "id: REQ-002\ntype: req\ntitle: Stale claim\nstatus: draft\n"
           "sources:\n  - src/gone.py\n")

    findings = detect(load_entries(tmp_path), tmp_path)
    d7 = [f for f in findings if f["rule"] == "D7"]
    assert len(d7) == 1
    assert d7[0]["severity"] == "MEDIUM"
    assert d7[0]["entry_id"] == "REQ-002"
    assert "src/gone.py" in d7[0]["message"]
    # the healthy entries still load and still produce an impact set
    assert compute_impact(load_entries(tmp_path), "REQ-001")["files"]


def test_source_escaping_the_repository_is_high(tmp_path: Path):
    _entry(tmp_path, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Escapes\nstatus: active\n"
           "sources:\n  - ../outside.py\n  - /etc/passwd\n  - C:/tmp/x.py\n  - ~/home.py\n")

    findings = detect(load_entries(tmp_path), tmp_path)
    d8 = [f for f in findings if f["rule"] == "D8"]
    assert len(d8) == 4
    assert {f["severity"] for f in d8} == {"HIGH"}
    # an out-of-root path is refused, not resolved: no D7 for the same entry
    assert not [f for f in findings if f["rule"] == "D7"]


def test_projects_without_sources_are_unchanged(tmp_path: Path):
    _entry(tmp_path, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Plain\nstatus: active\n")
    (tmp_path / "artifacts" / "spec" / "REQ-001.md").write_text(
        (tmp_path / "artifacts" / "spec" / "REQ-001.md").read_text(encoding="utf-8")
        + "\n## Acceptance\n\n- Given a, when b, then c.\n",
        encoding="utf-8",
    )

    result = compute_impact(load_entries(tmp_path), "REQ-001")
    assert result["files"] == []
    assert result["impacts"] == []
    assert [f["rule"] for f in detect(load_entries(tmp_path), tmp_path)] == []

    index = build_index(load_entries(tmp_path))
    assert index["entries"][0]["sources"] == []
