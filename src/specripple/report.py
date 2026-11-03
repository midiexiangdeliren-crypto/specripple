"""The unified report: one verdict that refuses to call silence success.

Three inputs, three possible outcomes. The ordering is deliberate:

  failed               -- something is wrong right now (a HIGH/CRITICAL
                          finding, or a failing assertion). Report it first.
  evidence-insufficient -- nothing is wrong, but the candidate record is
                          missing, incomplete, or names artifacts that no
                          longer exist. Coverage is not proven, so "green"
                          must not be read as "covered".
  passed                -- nothing wrong and every candidate has a decision.

`report` never collapses an unconfirmed candidate into a pass.
"""

from __future__ import annotations

from pathlib import Path

from .candidates import coverage, load_record, state_path
from .detect import detect
from .repo import load_entries
from .verify import run_verify

HARD_SEVERITIES = ("CRITICAL", "HIGH")


def build_report(project_root: Path) -> dict:
    entries = load_entries(project_root)
    findings = detect(entries, project_root)
    known_ids = [entry.id for entry in entries]

    try:
        verification = run_verify(project_root)
        verify_error = ""
    except ValueError as exc:
        verification = {"groups": {}, "summary": {"total": 0, "passed": 0, "failed": 0},
                        "baseline": {"present": False, "drift": False}}
        verify_error = str(exc)

    record = load_record(project_root)
    covered = coverage(record, known_ids)

    hard = [item for item in findings if item["severity"] in HARD_SEVERITIES]
    verify_failed = verification["summary"]["failed"] > 0
    baseline = verification.get("baseline", {"present": False, "drift": False})
    baseline_present = bool(baseline.get("present"))
    baseline_drift = bool(baseline.get("drift"))

    reasons: list[str] = []
    if hard:
        reasons.append(f"{len(hard)} hard finding(s) from detect")
    if verify_failed:
        reasons.append(f"{verification['summary']['failed']} failing assertion(s) from verify")
    if baseline_drift:
        reasons.append("the assertion set changed since the baseline was frozen")

    unresolved: list[str] = []
    if hard or verify_failed or baseline_drift:
        verdict = "failed"
    else:
        if not state_path(project_root).is_file():
            unresolved.append("no candidate record: run `specripple impact <ID> --record`")
        if covered["unconfirmed"]:
            unresolved.append(f"{len(covered['unconfirmed'])} candidate(s) still unconfirmed")
        if covered["vanished"]:
            unresolved.append(f"{len(covered['vanished'])} recorded artifact(s) no longer exist")
        if not baseline_present:
            unresolved.append("no assertion baseline: pass_to_pass is unprotected")
        if verify_error:
            unresolved.append(f"verify unavailable: {verify_error}")
        verdict = "evidence-insufficient" if unresolved else "passed"

    return {
        "verdict": verdict,
        "reasons": reasons,
        "unresolved": unresolved,
        "findings": findings,
        "verification": verification,
        "baseline": baseline,
        "coverage": covered,
        "roots": sorted(set(record.get("roots", []))),
    }


def format_report(report: dict) -> list[str]:
    lines: list[str] = []
    coverage_block = report["coverage"]
    ratio = coverage_block["ratio"]
    share = "n/a" if ratio is None else f"{ratio:.0%}"
    lines.append(
        f"coverage: {len(coverage_block['covered'])}/{coverage_block['total']} "
        f"({share}) -- unconfirmed {len(coverage_block['unconfirmed'])}, "
        f"vanished {len(coverage_block['vanished'])}"
    )
    if coverage_block["unconfirmed"]:
        lines.append("  unconfirmed: " + ", ".join(coverage_block["unconfirmed"]))
    if coverage_block["vanished"]:
        lines.append("  vanished (recorded, artifact gone): " + ", ".join(coverage_block["vanished"]))
    lines.append(f"roots recorded: {', '.join(report['roots']) or '(none)'}")

    summary = report["verification"]["summary"]
    lines.append(
        f"verify: {summary['passed']} passed / {summary['failed']} failed / {summary['total']} total"
    )
    baseline = report.get("baseline", {})
    if baseline.get("present"):
        state = "drifted" if baseline.get("drift") else "matches"
        lines.append(f"baseline: {state} (frozen {baseline.get('frozen_at') or 'unknown'})")
        difference = baseline.get("diff") or {}
        for item in difference.get("removed", []):
            lines.append(f"  [-{item['group']}] {item['assertion'].get('checker')} "
                         f"{item['assertion'].get('file') or item['assertion'].get('command')}")
        for item in difference.get("modified", []):
            lines.append(f"  [~{item['group']}] {item['before'].get('checker')} -> {item['after'].get('checker')}"
                         f" on {item['after'].get('file') or item['after'].get('command')}")
    else:
        lines.append("baseline: none -- pass_to_pass is unprotected")
    for group, items in report["verification"]["groups"].items():
        for item in items:
            if item["status"] != "pass":
                lines.append(f"  [{group}#{item['index']}] {item['checker']} {item['file']} -- {item['detail']}")

    hard = [item for item in report["findings"] if item["severity"] in HARD_SEVERITIES]
    lines.append(f"detect: {len(report['findings'])} finding(s), {len(hard)} hard")
    for item in report["findings"]:
        if item["severity"] in HARD_SEVERITIES:
            lines.append(f"  [{item['severity']} {item['rule']}] {item['message']}")

    lines.append(f"verdict: {report['verdict']}")
    for reason in report["reasons"]:
        lines.append(f"  - {reason}")
    for reason in report["unresolved"]:
        lines.append(f"  - {reason}")
    return lines
