"""specripple command line interface."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import typer

from .baseline import describe_assertion, write_baseline
from .candidates import (
    STATES,
    coverage,
    load_record,
    record_impact,
    save_record,
    set_state,
    state_path,
)
from .detect import SEVERITIES
from .detect import detect as run_detect
from .demo import prepare_demo_temp, run_demo
from .gitbase import changed_artifacts, find_entry_at_revision
from .impact import compute_impact
from .index_build import build_index, write_index
from .repo import load_entries
from .report import build_report, format_report
from .speckit_import import import_speckit
from .verify import load_assertions, run_verify

app = typer.Typer(
    add_completion=False,
    help="specripple: change-driven multi-artifact alignment (deterministic core).",
)


def _fail(message: str) -> None:
    typer.secho(f"error: {message}", fg=typer.colors.RED, err=True)
    raise typer.Exit(code=2)


@app.command()
def index(
    root: Path = typer.Option(Path("."), "--root", help="Project root containing artifacts/."),
    json_out: bool = typer.Option(False, "--json", help="Print the index JSON instead of a summary."),
) -> None:
    """Build and write index.json (rebuildable derived artifact)."""
    try:
        idx = build_index(load_entries(root))
    except ValueError as exc:
        _fail(str(exc))
        return
    out = write_index(idx, root)
    if json_out:
        typer.echo(json.dumps(idx, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        typer.echo(f"wrote {out.as_posix()} ({len(idx['entries'])} entries)")


@app.command()
def impact(
    entry_id: str = typer.Argument(..., help="Root artifact id, e.g. REQ-001."),
    root: Path = typer.Option(Path("."), "--root", help="Project root containing artifacts/."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
    since: str = typer.Option("HEAD", "--since", help="Revision to fall back to when the id was deleted."),
    record: bool = typer.Option(
        False, "--record",
        help="Merge this candidate set into .specmap/candidates.json, keeping existing decisions.",
    ),
) -> None:
    """Compute the change impact closure of one artifact."""
    entries = None
    historical = None
    try:
        entries = load_entries(root)
        result = compute_impact(entries, entry_id)
    except KeyError as exc:
        if entries is None:
            _fail(str(exc.args[0]) if exc.args else str(exc))
            return
        # The id is gone from the tree: use the baseline entry so its outgoing
        # links still resolve, and let current entries supply the reverse edges.
        old = find_entry_at_revision(root, since, entry_id)
        if old is None:
            _fail(str(exc.args[0]) if exc.args else f"{entry_id} is not in the tree or at {since}")
            return
        result = compute_impact(entries + [old], entry_id)
        result["historical"] = {"rev": since, "deleted": True}
        historical = since
    except ValueError as exc:
        _fail(str(exc))
        return
    merged = None
    if record:
        try:
            merged = record_impact(root, entry_id, [node["id"] for node in result["impacts"]],
                                   dt.date.today().isoformat())
        except (ValueError, OSError) as exc:
            _fail(str(exc))
            return
    if json_out:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        if merged is not None:
            typer.secho(f"recorded {merged['root']}: {merged['added']} new candidate(s), "
                        f"{merged['total']} in the record", fg=typer.colors.CYAN, err=True)
        return
    typer.echo(
        f"impact of {result['root']}: {len(result['impacts'])} artifact(s), "
        f"{len(result['unresolved'])} unresolved"
    )
    if historical:
        typer.secho(
            f"  (deleted at {historical}; impact uses the baseline entry)",
            fg=typer.colors.YELLOW,
        )
    for node in result["impacts"]:
        segments = [node["path"][0]]
        for edge, nxt in zip(node["edges"], node["path"][1:]):
            segments.append(f"--{edge}--> {nxt}")
        typer.echo(f"  [{node['id']}] depth {node['depth']} via " + " ".join(segments))
    if result["files"]:
        typer.echo(f"  files ({len(result['files'])}):")
        width = min(max(len(item["path"]) for item in result["files"]), 48)
        for item in result["files"]:
            typer.echo(f"    {item['path'].ljust(width)}  {', '.join(item['via'])}")
    for ref in result["unresolved"]:
        typer.secho(f"  [unresolved] {ref}", fg=typer.colors.YELLOW)
    if merged is not None:
        typer.echo(f"recorded {merged['root']}: {merged['added']} new candidate(s), "
                   f"{merged['total']} in the record")


SEVERITY_COLORS = {
    "CRITICAL": typer.colors.RED,
    "HIGH": typer.colors.YELLOW,
    "MEDIUM": typer.colors.CYAN,
    "LOW": typer.colors.WHITE,
}


@app.command()
def detect(
    root: Path = typer.Option(Path("."), "--root", help="Project root containing artifacts/."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
    fail_on: str | None = typer.Option(
        None,
        "--fail-on",
        help="Exit 1 when findings at this severity or above exist (CRITICAL|HIGH|MEDIUM|LOW).",
    ),
) -> None:
    """Run the zero-token rule layer over the artifact repository."""
    threshold: str | None = None
    if fail_on is not None:
        threshold = fail_on.upper()
        if threshold not in SEVERITIES:
            _fail(f"invalid --fail-on {fail_on!r} (expected one of {', '.join(SEVERITIES)})")
            return
    try:
        findings = run_detect(load_entries(root), root)
    except ValueError as exc:
        _fail(str(exc))
        return
    counts = {severity: 0 for severity in SEVERITIES}
    for finding in findings:
        counts[finding["severity"]] += 1
    if json_out:
        payload = {"findings": findings, "summary": {"total": len(findings), "counts": counts}}
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        typer.echo(
            f"detect: {len(findings)} finding(s) "
            f"(CRITICAL {counts['CRITICAL']}, HIGH {counts['HIGH']}, MEDIUM {counts['MEDIUM']}, LOW {counts['LOW']})"
        )
        for finding in findings:
            typer.secho(
                f"  [{finding['severity']} {finding['rule']}] {finding['message']}",
                fg=SEVERITY_COLORS[finding["severity"]],
            )
    if threshold is not None:
        cutoff = SEVERITIES.index(threshold)
        if any(SEVERITIES.index(finding["severity"]) <= cutoff for finding in findings):
            raise typer.Exit(code=1)


@app.command()
def changes(
    root: Path = typer.Option(Path("."), "--root", help="Project root (a git repository)."),
    since: str = typer.Option("HEAD", "--since", help="Revision to compare the working tree against."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Which artifact entries changed since a revision (added/modified/deleted)."""
    try:
        result = changed_artifacts(root, since)
    except ValueError as exc:
        _fail(str(exc))
        return
    if json_out:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    total = sum(len(items) for items in result.values())
    typer.echo(f"changes since {since}: {total} entry file(s)")
    for status, mark in (("added", "+"), ("modified", "~"), ("deleted", "-")):
        for item in result[status]:
            typer.echo(f"  [{mark}] {item['id']} {item['path']}")


@app.command()
def candidates(
    root: Path = typer.Option(Path("."), "--root", help="Project root containing .specmap/."),
    set_: str = typer.Option("", "--set", help="Set one candidate, as ID=changed|checked|unconfirmed."),
    note: str = typer.Option("", "--note", help="Why the state changed (required with --set)."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """List the three-state candidate record, or record one decision."""
    try:
        record = load_record(root)
    except (ValueError, OSError) as exc:
        _fail(str(exc))
        return

    if set_:
        if "=" not in set_:
            _fail(f"invalid --set {set_!r} (expected ID=state, e.g. REQ-002=checked)")
            return
        artifact_id, state = (part.strip() for part in set_.split("=", 1))
        try:
            set_state(record, artifact_id, state, note, dt.date.today().isoformat())
        except KeyError:
            _fail(f"{artifact_id} is not in the candidate record; record an impact set first")
            return
        except ValueError as exc:
            _fail(str(exc))
            return
        save_record(root, record)
        typer.echo(f"{artifact_id} -> {state}")
        return

    try:
        known = [entry.id for entry in load_entries(root)]
    except ValueError as exc:
        _fail(str(exc))
        return
    covered = coverage(record, known)
    if json_out:
        payload = {"roots": sorted(set(record.get("roots", []))),
                   "candidates": record.get("candidates", {}),
                   "coverage": covered}
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if not record["candidates"]:
        typer.echo(f"no candidate record at {state_path(root).as_posix()}; "
                   f"run `specripple impact <ID> --record`")
        return
    typer.echo(f"candidates: {covered['total']} recorded, {len(covered['covered'])} decided, "
               f"{len(covered['unconfirmed'])} unconfirmed")
    for artifact_id, item in sorted(record["candidates"].items()):
        mark = "?" if item["state"] == "unconfirmed" else "*"
        suffix = f" ({item['note']})" if item["note"] else ""
        typer.echo(f"  [{mark}] {artifact_id} {item['state']}{suffix}")
    if covered["vanished"]:
        typer.secho("  recorded but no longer present: " + ", ".join(covered["vanished"]),
                    fg=typer.colors.YELLOW)


@app.command()
def report(
    root: Path = typer.Option(Path("."), "--root", help="Project root."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """One verdict over coverage, conflicts, and test results."""
    try:
        result = build_report(root)
    except ValueError as exc:
        _fail(str(exc))
        return
    if json_out:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for line in format_report(result):
            typer.echo(line)
    # Both non-pass verdicts exit 1 (the exit-code contract has one "check did
    # not pass"); `--json` is what tells failed from evidence-insufficient.
    if result["verdict"] != "passed":
        raise typer.Exit(code=1)


@app.command()
def verify(
    root: Path = typer.Option(Path("."), "--root", help="Project root containing assertions.yaml."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
    freeze_baseline: bool = typer.Option(
        False, "--freeze-baseline",
        help="Record the current assertion set as the baseline. Needs --reason.",
    ),
    reason: str = typer.Option("", "--reason", help="Why the assertion set changed (with --freeze-baseline)."),
) -> None:
    """Run assertions.yaml (fail_to_pass / pass_to_pass) against the project."""
    if freeze_baseline:
        if not reason.strip():
            _fail("--freeze-baseline needs --reason: a widened baseline must say why")
            return
        try:
            write_baseline(root, load_assertions(root), dt.date.today().isoformat(), reason.strip())
        except ValueError as exc:
            _fail(str(exc))
            return
    try:
        result = run_verify(root)
    except ValueError as exc:
        _fail(str(exc))
        return
    summary = result["summary"]
    baseline = result["baseline"]
    drift = bool(baseline["present"] and baseline["drift"])
    if json_out:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        if summary["failed"] or drift:
            raise typer.Exit(code=1)
        return
    for group, items in result["groups"].items():
        for item in items:
            mark = "PASS" if item["status"] == "pass" else "FAIL"
            color = typer.colors.GREEN if item["status"] == "pass" else typer.colors.RED
            suffix = f" ({item['detail']})" if item["detail"] else ""
            target = item["file"] or item["command"]
            typer.secho(
                f"  [{mark}] {group} #{item['index'] + 1} {item['checker']} {target}{suffix}",
                fg=color,
            )
    if drift:
        _print_baseline_drift(baseline["diff"], baseline.get("frozen_at", ""))
    elif not baseline["present"]:
        typer.secho(
            "verify: no assertion baseline -- pass_to_pass is unprotected; "
            "freeze it with `verify --freeze-baseline --reason \"...\"`",
            fg=typer.colors.YELLOW,
        )
    if summary["failed"]:
        typer.secho(f"verify: FAIL ({summary['failed']} of {summary['total']} failed)", fg=typer.colors.RED)
        raise typer.Exit(code=1)
    if drift:
        typer.secho("verify: FAIL (assertion set changed since the baseline)", fg=typer.colors.RED)
        raise typer.Exit(code=1)
    typer.secho(f"verify: PASS ({summary['total']} assertions)", fg=typer.colors.GREEN)


def _print_baseline_drift(difference: dict, frozen_at: str) -> None:
    """Print the diff a reviewer needs: what left, and what it became."""
    when = f" (baseline {frozen_at})" if frozen_at else ""
    typer.secho(
        f"verify: assertion set drifted{when} -- "
        f"{len(difference['removed'])} removed, {len(difference['modified'])} modified, "
        f"{len(difference['added'])} added",
        fg=typer.colors.RED,
    )
    for item in difference["removed"]:
        typer.secho(
            f"  [-{item['group']}] {describe_assertion(item['assertion'])}",
            fg=typer.colors.RED,
        )
    for item in difference["modified"]:
        typer.secho(
            f"  [~{item['group']}] {describe_assertion(item['before'])}"
            f"  ->  {describe_assertion(item['after'])}",
            fg=typer.colors.RED,
        )
    for item in difference["added"]:
        typer.secho(
            f"  [+{item['group']}] {describe_assertion(item['assertion'])}",
            fg=typer.colors.CYAN,
        )


@app.command()
def demo() -> None:
    """Copy the bundled demo project to a temp dir and run index/impact/detect/verify."""
    run_demo(prepare_demo_temp())


@app.command("import-speckit")
def import_speckit_cmd(
    src: Path = typer.Argument(..., help="Directory with spec-kit spec.md/plan.md/tasks.md/constitution.md."),
    root: Path = typer.Option(Path("."), "--root", help="Project root to write artifacts/ into."),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Convert Spec Kit artifacts into the specripple entry repository."""
    try:
        result = import_speckit(src, root)
    except ValueError as exc:
        _fail(str(exc))
        return
    counts = result["counts"]
    if json_out:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    for warning in result["warnings"]:
        typer.secho(f"warning: {warning}", fg=typer.colors.YELLOW)
    for item in result["created"]:
        typer.echo(f"  wrote {item['path']} ({item['id']})")
    typer.secho(
        f"import-speckit: {sum(counts.values())} entries from {src.as_posix()} "
        f"(REQ {counts.get('req', 0)}, TASK {counts.get('task', 0)}, "
        f"PLAN {counts.get('plan', 0)}, CON {counts.get('con', 0)})",
        fg=typer.colors.GREEN,
    )
