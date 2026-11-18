"""Regression for failed-accept evidence: a failure must carry its own tail.

Twice in two days the review run went red with the same signature -- every
accept in one wave errored at setup, dozens of errors in seconds -- and the
second run was green again. Nothing could diagnose the first one afterwards
because the evidence snapshot keeps a state and a one-line reason only; the
output text that named the actual error was dropped by `describe_run`. A
failure that leaves no readable trace is not evidence, it is a rumour.

Now a failed run captures `output_tail` of its own output, `evidence_document`
writes it under the item's `tails`, and REVIEW.md renders it in section 2.1.
Green runs write nothing extra, so snapshot size stays independent of output
volume.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402


def _run(rc: int = 0, output: str = "", timed_out: bool = False) -> planctl.AcceptRun:
    run = planctl.AcceptRun(item="SPEC-X", accept="A1", cmd="pytest -q", ran=True)
    run.rc = rc
    run.output = output
    run.timed_out = timed_out
    return run


def test_output_tail_keeps_last_lines_and_marks_the_cut():
    text = "\n".join(f"line {i}" for i in range(100))
    tail = planctl.output_tail(text, max_lines=10)
    assert tail.startswith("[output truncated")
    assert "line 99" in tail
    assert "line 90" in tail
    assert "line 89" not in tail


def test_output_tail_respects_the_char_cap():
    text = "\n".join("x" * 200 for _ in range(100))
    tail = planctl.output_tail(text, max_lines=60, max_chars=1000)
    assert tail.startswith("[output truncated")
    assert len(tail) <= 1000 + len("[output truncated, last 60 line(s)]\n") + 1


def test_output_tail_passes_short_output_through_unmarked():
    tail = planctl.output_tail("ok\nall green\n")
    assert tail == "ok\nall green"


def test_run_one_captures_tail_only_when_failed(tmp_path, monkeypatch):
    item = planctl.SpecItem(id="SPEC-X", title="t", doc="d", line=1)
    entry = {"id": "A1", "cmd": "pytest -q", "expect": "rc0"}
    monkeypatch.setattr(planctl, "_scope_hit", lambda *a, **k: ([], "none", []))
    monkeypatch.setattr(planctl, "run_accept",
                        lambda *a, **k: (1, 0.1, False, "boom\nERRORS 3"))
    run = planctl._run_one(tmp_path, item, entry, timeout=30)
    assert not planctl.accept_ok(run)
    assert run.tail.endswith("ERRORS 3")

    monkeypatch.setattr(planctl, "run_accept",
                        lambda *a, **k: (0, 0.1, False, "all green"))
    run_ok = planctl._run_one(tmp_path, item, entry, timeout=30)
    assert planctl.accept_ok(run_ok)
    assert run_ok.tail == ""


def test_evidence_document_keeps_tails_for_failures_only(tmp_path):
    item = planctl.SpecItem(id="SPEC-X", title="t", doc="d", line=1, status="active")
    failed = _run(rc=1, output="boom\nERRORS 3")
    failed.tail = planctl.output_tail(failed.output)
    green = _run(rc=0, output="all green")
    entry = planctl.ItemEvidence(item=item, state="failed", reason="rc=1")
    entry.runs = [failed, green]
    bundle = planctl.EvidenceBundle(evidence=[entry])

    data = planctl.evidence_document(tmp_path, bundle, planctl.Report(), planctl.ChangeSet())
    record = data["items"]["SPEC-X"]
    assert record["tails"] == [{"accept": "A1", "tail": "boom\nERRORS 3"}]

    entry.state = "verified"
    entry.reason = "accept read x"
    entry.runs = [green]
    data = planctl.evidence_document(tmp_path, bundle, planctl.Report(), planctl.ChangeSet())
    assert "tails" not in data["items"]["SPEC-X"]


def test_render_review_prints_failed_tails():
    item = planctl.SpecItem(id="SPEC-X", title="t", doc="d", line=1, status="active")
    failed = _run(rc=1, output="boom\nERRORS 3")
    failed.tail = planctl.output_tail(failed.output)
    entry = planctl.ItemEvidence(item=item, state="failed", reason="rc=1")
    entry.runs = [failed]
    bundle = planctl.EvidenceBundle(evidence=[entry])

    text = planctl.render_review(Path("."), bundle, [], planctl.Report(), "t")
    assert "2.1" in text and "ERRORS 3" in text
