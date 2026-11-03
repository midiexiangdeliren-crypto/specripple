"""Three-state candidate record and the unified verdict.

The property under test is the one the product claims: a candidate never
disappears without a decision, and a green run never reads as "covered".
"""

from pathlib import Path

from specripple.baseline import write_baseline
from specripple.candidates import (
    DEFAULT_STATE,
    coverage,
    load_record,
    record_impact,
    save_record,
    set_state,
    state_path,
)
from specripple.report import build_report
from specripple.verify import load_assertions

import pytest
import yaml


def _entry(root: Path, folder: str, name: str, frontmatter: str, body: str = "") -> None:
    target = root / "artifacts" / folder
    target.mkdir(parents=True, exist_ok=True)
    (target / name).write_text(f"---\n{frontmatter}\n---\n{body}\n", encoding="utf-8")


def _project(root: Path, assertions: dict | None = None, freeze: bool = True) -> None:
    _entry(root, "spec", "REQ-001.md",
           "id: REQ-001\ntype: req\ntitle: Refund window\nstatus: active\n"
           "links:\n  - to: TASK-001\n    kind: realized-by\n")
    _entry(root, "tasks", "TASK-001.md",
           "id: TASK-001\ntype: task\ntitle: Implement\nstatus: active\ndepends_on: [REQ-001]\n")
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "refund.py").write_text("WINDOW = 30\n", encoding="utf-8")
    payload = assertions if assertions is not None else {
        "fail_to_pass": [{"checker": "file_exists", "file": "src/refund.py"}],
        "pass_to_pass": [],
    }
    (root / "assertions.yaml").write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    if freeze:
        write_baseline(root, load_assertions(root), "2026-11-03", "fixture baseline")


def test_record_starts_every_candidate_unconfirmed(tmp_path: Path):
    _project(tmp_path)
    result = record_impact(tmp_path, "REQ-001", ["TASK-001"], "2026-11-03")

    record = load_record(tmp_path)
    assert result == {"added": 1, "total": 1, "root": "REQ-001"}
    assert record["roots"] == ["REQ-001"]
    assert record["candidates"]["TASK-001"]["state"] == DEFAULT_STATE
    assert record["candidates"]["TASK-001"]["at"] == "2026-11-03"


def test_recording_again_never_resets_a_decision(tmp_path: Path):
    _project(tmp_path)
    record = load_record(tmp_path)
    record["candidates"]["TASK-001"] = {"state": "checked", "note": "read-only", "at": "2026-11-01"}
    save_record(tmp_path, record)

    result = record_impact(tmp_path, "REQ-001", ["TASK-001"], "2026-11-03")
    again = load_record(tmp_path)
    assert result["added"] == 0
    assert again["candidates"]["TASK-001"]["state"] == "checked"
    assert again["candidates"]["TASK-001"]["note"] == "read-only"


def test_set_state_requires_known_id_known_state_and_a_note(tmp_path: Path):
    _project(tmp_path)
    record_impact(tmp_path, "REQ-001", ["TASK-001"], "2026-11-03")
    record = load_record(tmp_path)

    with pytest.raises(KeyError):
        set_state(record, "REQ-999", "checked", "no such artifact", "2026-11-03")
    with pytest.raises(ValueError):
        set_state(record, "TASK-001", "done-ish", "typo", "2026-11-03")
    with pytest.raises(ValueError):
        set_state(record, "TASK-001", "checked", "   ", "2026-11-03")

    set_state(record, "TASK-001", "checked", "read-only downstream", "2026-11-03")
    assert record["candidates"]["TASK-001"]["state"] == "checked"


def test_coverage_counts_vanished_candidates_instead_of_dropping_them(tmp_path: Path):
    _project(tmp_path)
    record = record_impact(tmp_path, "REQ-001", ["TASK-001", "TASK-404"], "2026-11-03")
    assert record["total"] == 2

    loaded = load_record(tmp_path)
    covered = coverage(loaded, ["REQ-001", "TASK-001"])
    assert covered["unconfirmed"] == ["TASK-001"]
    assert covered["vanished"] == ["TASK-404"]
    assert covered["total"] == 2


def test_report_is_insufficient_when_a_candidate_is_unconfirmed(tmp_path: Path):
    _project(tmp_path)
    record_impact(tmp_path, "REQ-001", ["TASK-001"], "2026-11-03")

    result = build_report(tmp_path)
    assert result["verification"]["summary"]["failed"] == 0
    assert result["verdict"] == "evidence-insufficient"
    assert any("unconfirmed" in reason for reason in result["unresolved"])


def test_report_passes_only_when_every_candidate_is_decided(tmp_path: Path):
    _project(tmp_path)
    record_impact(tmp_path, "REQ-001", ["TASK-001"], "2026-11-03")
    record = load_record(tmp_path)
    set_state(record, "TASK-001", "changed", "window narrowed", "2026-11-03")
    save_record(tmp_path, record)

    result = build_report(tmp_path)
    assert result["verdict"] == "passed"
    assert result["coverage"]["ratio"] == 1.0


def test_a_failing_assertion_outranks_coverage(tmp_path: Path):
    _project(tmp_path, assertions={"fail_to_pass": [{"checker": "file_exists", "file": "src/gone.py"}],
                                   "pass_to_pass": []})
    record_impact(tmp_path, "REQ-001", ["TASK-001"], "2026-11-03")

    result = build_report(tmp_path)
    assert result["verdict"] == "failed"
    assert any("failing assertion" in reason for reason in result["reasons"])


def test_no_record_at_all_is_insufficient_not_passed(tmp_path: Path):
    _project(tmp_path)
    assert not state_path(tmp_path).exists()

    result = build_report(tmp_path)
    assert result["verdict"] == "evidence-insufficient"
    assert any("no candidate record" in reason for reason in result["unresolved"])
