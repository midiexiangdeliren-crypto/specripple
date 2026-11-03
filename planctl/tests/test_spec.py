"""Tests for the spec layer (v2): parsing, E9, E10 and the symbol index.

The layer is opt-in by structure: a repository without docs/specs/ must behave
exactly like the lifecycle-only tool, so that compatibility is asserted here
rather than assumed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def code_file(root: Path, rel: str = "app/refund.py") -> Path:
    path = root / rel
    write(path, "def compute_window(order):\n    return 30\n\n\ndef route_manual(order):\n    return None\n")
    return path


def item(
    spec_id: str,
    *,
    title: str = "t",
    status: str = "active",
    owner: str = "human",
    scope: str | list[str] | None = "app/refund.py#compute_window",
    accept: str = "",
    textual: bool | None = None,
    supersedes: str | None = None,
    prose: str = "",
) -> str:
    """Build one `## REQ-NNN` section with a fenced spec block."""
    lines = [f"## {spec_id} {title}", "", "```spec", f"id: {spec_id}", f"status: {status}", f"owner: {owner}"]
    if textual is not None:
        lines.append(f"textual: {str(textual).lower()}")
    if supersedes:
        lines.append(f"supersedes: {supersedes}")
    if scope:
        lines.append("scope:")
        for reference in [scope] if isinstance(scope, str) else scope:
            lines.append(f"  - {reference}")
    if accept:
        lines.append("accept:")
        lines.extend(accept.splitlines())
    lines.append("```")
    if prose:
        lines.extend(["", prose])
    return "\n".join(lines) + "\n"


def spec_doc(root: Path, topic: str = "refund", body: str = "") -> Path:
    path = root / "docs" / "specs" / f"{topic}.md"
    write(path, body)
    return path


def spec_findings(root: Path) -> list[planctl.Finding]:
    report = planctl.Report()
    planctl.check_specs(root, report)
    return report.findings


def codes(root: Path) -> list[str]:
    return [finding.code for finding in spec_findings(root)]


# --------------------------------------------------------------- compatibility

def test_repository_without_specs_gets_no_spec_rules(tmp_path: Path):
    code_file(tmp_path)
    write(tmp_path / "docs/plans/refund.md", "---\nkind: topic\ntopic: refund\nstatus: active\nversion: 1\n---\n# refund\n")
    report = planctl.check(tmp_path)
    assert [finding for finding in report.findings if finding.code in {"E9", "E10"}] == []


def test_spec_rules_run_on_a_specs_only_project(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", scope="app/refund.py#nowhere"))
    report = planctl.check(tmp_path)
    assert [finding.code for finding in report.errors] == ["E10"]


def test_empty_specs_directory_is_reported(tmp_path: Path):
    (tmp_path / "docs/specs").mkdir(parents=True)
    assert codes(tmp_path) == ["E0"]


# -------------------------------------------------------------------- parsing

def test_fields_are_parsed_from_the_fenced_block(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001", textual=True, accept="  - id: A1\n    cmd: pytest -q\n    expect: rc0")
    spec_doc(tmp_path, body=body)

    items = planctl.load_spec_items(tmp_path)
    assert len(items) == 1
    only = items[0]
    assert only.id == "REQ-001"
    assert only.status == "active"
    assert only.owner == "human"
    assert only.textual is True
    assert only.scope == ["app/refund.py#compute_window"]
    assert only.accept == [{"id": "A1", "cmd": "pytest -q", "expect": "rc0"}]
    assert only.doc == "docs/specs/refund.md"
    assert only.line == 1


def test_prose_is_never_parsed(tmp_path: Path):
    """Semantics stay with the human: wrong prose is not a finding."""
    code_file(tmp_path)
    prose = "这里写 15 分钟网格，代码其实是 60 分钟；TODO 未定；边界含第 30 天。"
    spec_doc(tmp_path, body=item("REQ-001", prose=prose))
    assert codes(tmp_path) == []


def test_two_items_in_one_document_are_separate(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001") + item("REQ-002", scope="app/refund.py#route_manual", title="second")
    spec_doc(tmp_path, body=body)
    items = planctl.load_spec_items(tmp_path)
    assert [entry.id for entry in items] == ["REQ-001", "REQ-002"]
    assert items[1].scope == ["app/refund.py#route_manual"]


# ------------------------------------------------------------------------- E9

def test_missing_required_field(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", owner=""))
    findings = spec_findings(tmp_path)
    assert [finding.code for finding in findings] == ["E9"]
    assert "owner" in findings[0].message


def test_fenced_id_is_required_even_when_heading_has_one(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001").replace("id: REQ-001\n", "", 1)
    spec_doc(tmp_path, body=body)
    findings = spec_findings(tmp_path)
    assert [finding.code for finding in findings] == ["E9"]
    assert "id" in findings[0].message


def test_fenced_id_must_match_the_heading(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001").replace("id: REQ-001", "id: REQ-002", 1)
    spec_doc(tmp_path, body=body)
    findings = spec_findings(tmp_path)
    assert [finding.code for finding in findings] == ["E9"]
    assert "REQ-001" in findings[0].message and "REQ-002" in findings[0].message


def test_invalid_status_and_owner(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", status="done", owner="robot"))
    messages = [finding.message for finding in spec_findings(tmp_path)]
    assert any("invalid status" in message for message in messages)
    assert any("invalid owner" in message for message in messages)


def test_duplicate_id_across_documents(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, "refund", item("REQ-001"))
    spec_doc(tmp_path, "other", item("REQ-001", scope="app/refund.py#route_manual"))
    assert "E9" in codes(tmp_path)


def test_supersedes_unknown_id(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", supersedes="REQ-999"))
    assert "E9" in codes(tmp_path)


def test_supersedes_must_point_at_a_retired_item(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001") + item("REQ-002", scope="app/refund.py#route_manual", supersedes="REQ-001")
    spec_doc(tmp_path, body=body)
    assert "E9" in codes(tmp_path)


def test_supersedes_a_retired_item_is_fine(tmp_path: Path):
    code_file(tmp_path)
    body = (
        item("REQ-001", status="retired")
        + item("REQ-002", scope="app/refund.py#route_manual", supersedes="REQ-001")
    )
    spec_doc(tmp_path, body=body)
    assert codes(tmp_path) == []


# ------------------------------------------------------------------------ E10

def test_scope_target_must_exist(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", scope="app/missing.py#compute_window"))
    findings = spec_findings(tmp_path)
    assert [finding.code for finding in findings] == ["E10"]
    assert "does not exist" in findings[0].message


def test_scope_symbol_must_exist(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", scope="app/refund.py#refund_everything"))
    findings = spec_findings(tmp_path)
    assert [finding.code for finding in findings] == ["E10"]
    assert "not found" in findings[0].message


def test_two_active_items_cannot_own_one_symbol(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001") + item("REQ-002", title="second")
    spec_doc(tmp_path, body=body)
    findings = spec_findings(tmp_path)
    assert [finding.code for finding in findings] == ["E10"]
    assert "REQ-001" in findings[0].message and "REQ-002" in findings[0].message


def test_retired_item_sharing_a_symbol_is_not_a_conflict(tmp_path: Path):
    """A superseded item must not look like a second owner, or every
    supersede would be reported as a collision."""
    code_file(tmp_path)
    body = item("REQ-001") + item("REQ-002", status="retired", title="old")
    spec_doc(tmp_path, body=body)
    assert codes(tmp_path) == []


def test_file_scope_without_symbol_is_allowed(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", scope="app/refund.py"))
    assert codes(tmp_path) == []


# ----------------------------------------------------------------------- bind

def test_bind_writes_symbol_index_with_spans(tmp_path: Path):
    code_file(tmp_path)
    body = item("REQ-001") + item("REQ-002", scope="app/refund.py#route_manual", title="second")
    spec_doc(tmp_path, body=body)

    assert planctl.main(["--root", str(tmp_path), "bind", "--write"]) == 0
    data = json.loads((tmp_path / ".specmap.json").read_text(encoding="utf-8"))
    assert data["symbols"]["app/refund.py#compute_window"] == ["REQ-001"]
    assert data["symbols"]["app/refund.py#route_manual"] == ["REQ-002"]
    assert data["items"]["REQ-001"]["scope"][0]["lines"] == [1, 2]
    assert data["active_symbols"] == data["symbols"]
    assert data["conflicts"] == {}


def test_bind_reports_a_conflict_and_exits_nonzero(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001") + item("REQ-002", title="second"))
    assert planctl.main(["--root", str(tmp_path), "bind"]) == 1


# ------------------------------------------------------------------ spec-check

def test_spec_check_never_executes_accept(tmp_path: Path):
    """L1/L2 only: a structural check must not run a command, ever."""
    code_file(tmp_path)
    marker = tmp_path / "executed.txt"
    accept = f"  - id: A1\n    cmd: {sys.executable} -c \"open(r'{marker}', 'w').write('x')\"\n    expect: rc0"
    spec_doc(tmp_path, body=item("REQ-001", accept=accept))

    assert planctl.main(["--root", str(tmp_path), "spec-check"]) == 0
    assert not marker.exists()


def test_spec_check_exits_one_on_errors(tmp_path: Path):
    code_file(tmp_path)
    spec_doc(tmp_path, body=item("REQ-001", scope="app/missing.py#x"))
    assert planctl.main(["--root", str(tmp_path), "spec-check"]) == 1


def test_spec_init_creates_a_skeleton(tmp_path: Path):
    assert planctl.main(["--root", str(tmp_path), "spec-init", "--topic", "refund"]) == 0
    path = tmp_path / "docs/specs/refund.md"
    assert path.is_file()
    assert "```spec" in path.read_text(encoding="utf-8")
    # the skeleton must parse, even though it points at a placeholder path
    items = planctl.load_spec_items(tmp_path)
    assert [entry.id for entry in items] == ["REQ-001"]
