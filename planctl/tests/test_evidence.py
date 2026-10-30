"""Tests for the evidence layer (v2 P2): E12, E13, E14, freeze and review.

The point of this layer is that "verified" is a claim about a process that ran,
not about a field that was filled in. So the tests assert three things over and
over: a passing command is required, the command must touch the scope, and an
edited assertion must be visible as an edited assertion.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402

PY = f'"{sys.executable}"'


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
    status: str = "active",
    owner: str = "human",
    scope: str | list[str] | None = "app/refund.py#compute_window",
    accept: str = "",
    textual: bool | None = None,
    prose: str = "",
) -> str:
    lines = [f"## {spec_id} title", "", "```spec", f"id: {spec_id}", f"status: {status}", f"owner: {owner}"]
    if textual is not None:
        lines.append(f"textual: {str(textual).lower()}")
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


def accept(cmd: str, accept_id: str = "A1", expect: str = "rc0") -> str:
    return f"  - id: {accept_id}\n    cmd: {cmd}\n    expect: {expect}"


def project(tmp_path: Path, body: str, topic: str = "refund") -> Path:
    code_file(tmp_path)
    write(tmp_path / "docs" / "specs" / f"{topic}.md", body)
    return tmp_path


def evidence(tmp_path: Path, **kwargs) -> planctl.EvidenceBundle:
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, **kwargs)
    bundle.numbers["_report"] = report  # type: ignore[assignment]
    return bundle


def findings(tmp_path: Path, **kwargs) -> list[planctl.Finding]:
    report = planctl.Report()
    planctl.check_evidence(tmp_path, report, **kwargs)
    return report.findings


def codes(tmp_path: Path, **kwargs) -> list[str]:
    """Codes with the "not frozen yet" warning removed: that is a workflow state,
    not a property of the item under test, and every fixture starts unfrozen."""
    return [finding.code for finding in findings(tmp_path, **kwargs) if finding.code != "E14"]


PASS_CMD = f'{PY} -c "import sys; sys.exit(0)" app/refund.py'
FAIL_CMD = f'{PY} -c "import sys; sys.exit(3)" app/refund.py'


# ------------------------------------------------------------------ execution

def test_passing_accept_is_verified_without_findings(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    bundle = evidence(tmp_path, jobs=1)
    entry = bundle.evidence[0]
    assert entry.state == "verified"
    assert entry.runs[0].rc == 0
    assert entry.runs[0].touched == ["app/refund.py"]
    assert codes(tmp_path) == []


def test_failing_accept_is_e12(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(FAIL_CMD)))
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, jobs=1)
    assert bundle.evidence[0].state == "failed"
    assert [f.code for f in report.errors] == ["E12"]
    assert "rc=3" in report.errors[0].message


def test_timeout_is_reported_as_e12_not_as_hang(tmp_path: Path):
    slow = f'{PY} -c "import time; time.sleep(3)" app/refund.py'
    project(tmp_path, item("REQ-001", accept=accept(slow)))
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, jobs=1, timeout=0.4)
    run = bundle.evidence[0].runs[0]
    assert run.timed_out is True
    assert run.rc == 124
    assert [f.code for f in report.errors] == ["E12"]
    assert "timed out" in report.errors[0].message


def test_agent_owned_accept_is_never_executed(tmp_path: Path):
    marker = tmp_path / "marker.txt"
    cmd = f'{PY} -c "open(r\'{marker}\',\'w\').write(\'1\')" app/refund.py'
    project(tmp_path, item("REQ-001", owner="agent", accept=accept(cmd)))
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, jobs=1)
    assert bundle.evidence[0].state == "pending-approval"
    assert not marker.exists(), "an agent-owned accept must not be trusted enough to run"
    assert [f.code for f in report.errors] == []


def test_stdout_expectation_is_evaluated(tmp_path: Path):
    write(tmp_path / "tools" / "probe.py", "print('window=30')\n")
    cmd = f'{PY} tools/probe.py app/refund.py'
    project(tmp_path, item("REQ-001", accept=accept(cmd, expect='stdout~"window=30"')))
    assert evidence(tmp_path, jobs=1).evidence[0].state == "verified"


def test_draft_and_retired_items_are_not_executed(tmp_path: Path):
    body = item("REQ-001", status="draft", accept=accept(PASS_CMD)) + item(
        "REQ-002", status="retired", accept=accept(PASS_CMD))
    project(tmp_path, body)
    bundle = evidence(tmp_path, jobs=1)
    assert [entry.state for entry in bundle.evidence] == ["unverified", "unverified"]
    assert all(not entry.runs for entry in bundle.evidence)


# ----------------------------------------------------------------- E13 / scope

def test_item_without_accept_is_e13_and_unverified(tmp_path: Path):
    project(tmp_path, item("REQ-001"))
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, jobs=1)
    assert bundle.evidence[0].state == "unverified"
    assert [f.code for f in report.warnings] == ["E14", "E13"]
    assert "no accept" in report.warnings[1].message


def test_green_accept_that_never_reads_scope_is_e13(tmp_path: Path):
    # The classic false green: the assertion passes and proves nothing.
    blind = f'{PY} -c "import sys; sys.exit(0)"'
    project(tmp_path, item("REQ-001", accept=accept(blind)))
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, jobs=1)
    entry = bundle.evidence[0]
    assert entry.state == "unverified"
    assert [f.code for f in report.warnings] == ["E14", "E13"]
    assert report.errors == []
    assert "proves nothing" in entry.reason


def test_pytest_collect_can_supply_the_coverage_link(tmp_path: Path):
    write(tmp_path / "tests" / "test_refund.py", "def test_a():\n    assert True\n")
    project(tmp_path, item("REQ-001", scope="tests/test_refund.py",
                           accept=accept(f"{PY} -m pytest -q tests")))
    bundle = evidence(tmp_path, jobs=1)
    run = bundle.evidence[0].runs[0]
    assert run.hit == "collect"
    assert run.touched == ["tests/test_refund.py"]
    assert bundle.evidence[0].state == "verified"


def test_pytest_collect_that_misses_scope_stays_unverified(tmp_path: Path):
    write(tmp_path / "tests" / "test_other.py", "def test_a():\n    assert True\n")
    project(tmp_path, item("REQ-001", accept=accept(f"{PY} -m pytest -q tests")))
    bundle = evidence(tmp_path, jobs=1)
    assert bundle.evidence[0].state == "unverified"


# ---------------------------------------------------------------------- E14

def test_freeze_writes_digests_and_signatures(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    assert planctl.main(["--root", str(tmp_path), "freeze", "--topic", "refund", "--no-run"]) == 0
    lock = json.loads((tmp_path / "docs" / "specs" / "refund.lock.json").read_text(encoding="utf-8"))
    frozen = lock["items"]["REQ-001"]
    assert frozen["accept_digest"].startswith("sha256:")
    assert frozen["accept"][0]["cmd"] == PASS_CMD
    assert frozen["signatures"]["app/refund.py#compute_window"].startswith("sha256:")


def test_freeze_refuses_when_accept_fails(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(FAIL_CMD)))
    assert planctl.main(["--root", str(tmp_path), "freeze", "--topic", "refund", "--jobs", "1"]) == 1
    assert not (tmp_path / "docs" / "specs" / "refund.lock.json").exists()


def test_freeze_refuses_on_structural_error(tmp_path: Path):
    broken = "## REQ-001 title\n\n```spec\nid: REQ-001\nstatus: active\nscope:\n  - app/refund.py\n```\n"
    project(tmp_path, broken)  # owner missing
    assert planctl.main(["--root", str(tmp_path), "freeze", "--topic", "refund", "--no-run"]) == 1
    assert not (tmp_path / "docs" / "specs" / "refund.lock.json").exists()


def test_edited_assertion_is_e14(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    assert planctl.main(["--root", str(tmp_path), "freeze", "--topic", "refund", "--no-run"]) == 0
    # the agent "fixes" the failing assertion by widening it
    weakened = f'{PY} -c "import sys; sys.exit(0)"'
    project(tmp_path, item("REQ-001", accept=accept(weakened)))
    report = planctl.Report()
    bundle = planctl.check_evidence(tmp_path, report, jobs=1)
    assert [f.code for f in report.errors] == ["E14"]
    assert "changed A1" in report.errors[0].message
    assert bundle.evidence[0].frozen_state == "changed"


def test_unfrozen_spec_only_warns(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    report = planctl.Report()
    planctl.check_evidence(tmp_path, report, jobs=1)
    assert [f.code for f in report.errors] == []
    assert [f.code for f in report.warnings] == ["E14"]
    assert "not frozen" in report.warnings[0].message


def test_prose_edit_does_not_touch_the_frozen_digest(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD), prose="三十天内可退。"))
    assert planctl.main(["--root", str(tmp_path), "freeze", "--topic", "refund", "--no-run"]) == 0
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD), prose="三十天内可退，边界含第 30 天。"))
    report = planctl.Report()
    planctl.check_evidence(tmp_path, report, jobs=1)
    assert report.errors == []
    changes = planctl.item_changes(tmp_path)
    assert [row["item"] for row in changes] == ["REQ-001"]
    assert "正文" in changes[0]["change"]
    assert "accept" not in changes[0]["change"]


# ------------------------------------------------------------------ review.md

def test_review_writes_all_seven_sections(tmp_path: Path):
    body = item("REQ-001", accept=accept(PASS_CMD)) + item(
        "REQ-002", scope="app/refund.py#route_manual", accept=accept(FAIL_CMD))
    project(tmp_path, body)
    assert planctl.main(["--root", str(tmp_path), "freeze", "--topic", "refund", "--no-run"]) == 0
    rc = planctl.main(["--root", str(tmp_path), "review", "--jobs", "1"])
    assert rc == 1, "a failing accept must fail the review"
    text = (tmp_path / "REVIEW.md").read_text(encoding="utf-8")
    for heading in ("## 1 规格变化", "## 2 证据表", "## 3 未验证", "## 4 越界与超预算",
                    "## 5 回归栅栏", "## 6 冻结变更", "## 7 数字"):
        assert heading in text
    assert "| REQ-001 | A1 | 0 |" in text
    assert "FAIL" in text and "PASS" in text
    assert "unverified_ratio" in text


def test_review_numbers_are_present(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    assert planctl.main(["--root", str(tmp_path), "review", "--jobs", "1"]) == 0
    text = (tmp_path / "REVIEW.md").read_text(encoding="utf-8")
    assert "`ΔLOC` =" in text
    assert "`blast_ratio` =" in text
    assert "`review_surface_ratio` =" in text


def test_review_title_defaults_to_pyproject_name(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    write(tmp_path / "pyproject.toml", '[project]\nname = "specripple"\nversion = "0.5.0"\n')
    assert planctl.main(["--root", str(tmp_path), "review", "--jobs", "1"]) == 0
    text = (tmp_path / "REVIEW.md").read_text(encoding="utf-8")
    assert text.startswith("# REVIEW — specripple\n"), "title must come from [project].name"


def test_review_title_falls_back_to_checkout_dir(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    assert planctl.main(["--root", str(tmp_path), "review", "--jobs", "1"]) == 0
    text = (tmp_path / "REVIEW.md").read_text(encoding="utf-8")
    assert text.startswith(f"# REVIEW — {tmp_path.name}\n")


def test_review_title_flag_beats_pyproject(tmp_path: Path):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    write(tmp_path / "pyproject.toml", '[project]\nname = "specripple"\nversion = "0.5.0"\n')
    assert planctl.main(["--root", str(tmp_path), "review", "--jobs", "1", "--title", "custom"]) == 0
    text = (tmp_path / "REVIEW.md").read_text(encoding="utf-8")
    assert text.startswith("# REVIEW — custom\n"), "--title must still win"


# ------------------------------------------------------------- levels / baseline

def test_l3_executes_accepts_and_l2_does_not(tmp_path: Path):
    marker = tmp_path / "ran.txt"
    cmd = f'{PY} -c "open(r\'{marker}\',\'w\').write(\'1\')" app/refund.py'
    project(tmp_path, item("REQ-001", accept=accept(cmd)))
    planctl.main(["--root", str(tmp_path), "check", "--level", "l2", "--json"])
    assert not marker.exists(), "L2 must never spawn a process"
    planctl.main(["--root", str(tmp_path), "check", "--level", "l3", "--json"])
    assert marker.exists(), "L3 is the level that runs the accepts"


def test_evidence_codes_are_never_baselined():
    e12 = planctl.Finding("error", "E12", "docs/specs/a.md:3", "REQ-1/A1: rc=1")
    e9 = planctl.Finding("error", "E9", "docs/specs/a.md:3", "REQ-1: missing owner")
    known = planctl.baselinable([e12, e9])
    assert len(known) == 1, "E12 describes a present fact, so it cannot become debt"
    assert planctl.fresh_findings([e12, e9], known) == [e12]


def test_check_with_specs_never_claims_pass_at_l2(tmp_path: Path, capsys):
    project(tmp_path, item("REQ-001", accept=accept(PASS_CMD)))
    planctl.main(["--root", str(tmp_path), "check", "--level", "l2"])
    out = capsys.readouterr().out
    assert "NOT verified" in out


# ------------------------------------------------- assertion file drift (E14+)

def _pytest_project(tmp_path: Path, test_body: str = "def test_window():\n    assert 30 == 30\n") -> Path:
    """The real-world shape: the accept names a test file, the scope names code."""
    write(tmp_path / "tests" / "accept" / "test_refund.py", test_body)
    project(tmp_path, item("REQ-001", accept=accept(f"{PY} -m pytest -q tests/accept/test_refund.py")))
    return tmp_path


def test_assertion_file_is_frozen_as_a_witness(tmp_path: Path):
    root = _pytest_project(tmp_path)
    assert planctl.main(["--root", str(root), "freeze", "--topic", "refund", "--jobs", "1"]) == 0
    lock = json.loads((root / "docs" / "specs" / "refund.lock.json").read_text(encoding="utf-8"))
    witnesses = lock["witnesses"]["REQ-001"]
    assert "tests/accept/test_refund.py" in witnesses
    assert witnesses["tests/accept/test_refund.py"].startswith("sha256:")


def test_widened_assertion_file_is_e14(tmp_path: Path):
    root = _pytest_project(tmp_path)
    assert planctl.main(["--root", str(root), "freeze", "--topic", "refund", "--jobs", "1"]) == 0
    # the agent leaves the command alone and edits the test instead
    write(root / "tests" / "accept" / "test_refund.py", "def test_window():\n    assert True\n")
    report = planctl.Report()
    planctl.check_evidence(root, report, jobs=1)
    errors = [finding for finding in report.errors if finding.code == "E14"]
    assert errors, [f.message for f in report.findings]
    assert "assertion file" in errors[0].message


def test_deleted_assertion_file_is_e14(tmp_path: Path):
    root = _pytest_project(tmp_path)
    assert planctl.main(["--root", str(root), "freeze", "--topic", "refund", "--jobs", "1"]) == 0
    (root / "tests" / "accept" / "test_refund.py").unlink()
    report = planctl.Report()
    planctl.check_evidence(root, report, jobs=1)
    messages = [finding.message for finding in report.errors if finding.code == "E14"]
    assert messages and "no longer collected" in messages[0]


def test_freeze_no_run_records_no_witnesses(tmp_path: Path):
    root = _pytest_project(tmp_path)
    assert planctl.main(["--root", str(root), "freeze", "--topic", "refund", "--no-run"]) == 0
    lock = json.loads((root / "docs" / "specs" / "refund.lock.json").read_text(encoding="utf-8"))
    assert lock["witnesses"] == {}
