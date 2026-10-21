"""Counterfactual replay of the planctl Stop-gate over the 18 recorded trajectories.

Question the hook has to answer at every turn boundary is not "is this repo
clean" but "did this turn make it worse". This script replays exactly that
question on the final state of each of the 18 runs from experiment3, using the
matching group snapshot as the install-time baseline.

Both gate variants are reported:

  new-only   baseline diff  -> block iff the turn ADDED an error
  full       no baseline    -> block iff the final state has any error

Usage: python experiment4/replay.py [--json out.json]
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
EXP3 = HERE.parent / "experiment3"
sys.path.insert(0, str(EXP3.parent / "planctl"))

import planctl  # noqa: E402


def collect(root: pathlib.Path) -> dict[str, planctl.Finding]:
    """Fingerprint -> finding, for one repo state."""
    report = planctl.check_tree(root, check_drift=False)
    return {planctl.fingerprint(f): f for f in report.findings}


def doc_tree(root: pathlib.Path) -> tuple[int, int]:
    plans = root / "docs" / "plans"
    if not plans.is_dir():
        return 0, 0
    active = [p for p in plans.glob("*.md")]
    archived = list((plans / "archive").glob("*.md")) if (plans / "archive").is_dir() else []
    return len(active), len(archived)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(HERE / "results" / "replay.json"))
    args = ap.parse_args()

    rows = []
    for run in sorted((EXP3 / "runs").iterdir()):
        if not run.is_dir():
            continue
        group = run.name.split("-")[0]
        snap = EXP3 / "snapshots" / group
        if not snap.is_dir():
            print(f"!! no snapshot for {run.name} (group {group})", file=sys.stderr)
            continue

        before = collect(snap)
        after = collect(run)

        new = {k: v for k, v in after.items() if k not in before}
        fixed = {k: v for k, v in before.items() if k not in after}
        new_errors = {k: v for k, v in new.items() if v.level == planctl.ERR}
        all_errors = [f for f in after.values() if f.level == planctl.ERR]

        active, archived = doc_tree(run)
        rows.append({
            "run": run.name,
            "group": group,
            "errors_before": sum(1 for f in before.values() if f.level == planctl.ERR),
            "errors_after": len(all_errors),
            "new_errors": len(new_errors),
            "fixed_errors": sum(1 for f in fixed.values() if f.level == planctl.ERR),
            "new_codes": "+".join(sorted({f.code for f in new_errors.values()})) or "-",
            "block_new_only": int(bool(new_errors)),
            "block_full": int(bool(all_errors)),
            "docs_active": active,
            "docs_archive": archived,
        })

    out = HERE / "results"
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "summary4.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    pathlib.Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    by_group = defaultdict(list)
    for row in rows:
        by_group[row["group"]].append(row)

    print(f"{'group':6} {'runs':>4} {'newErr':>7} {'blocked(new)':>13} {'blocked(full)':>14} "
          f"{'errBefore':>10} {'errAfter':>9} {'active':>7} {'arch':>5}")
    for group in ["A", "B1", "B2", "C", "D", "E"]:
        items = by_group.get(group, [])
        if not items:
            continue
        n = len(items)
        print(f"{group:6} {n:4} {sum(r['new_errors'] for r in items) / n:7.2f} "
              f"{sum(r['block_new_only'] for r in items)}/{n:<11} "
              f"{sum(r['block_full'] for r in items)}/{n:<12} "
              f"{sum(r['errors_before'] for r in items) / n:10.2f} "
              f"{sum(r['errors_after'] for r in items) / n:9.2f} "
              f"{sum(r['docs_active'] for r in items) / n:7.2f} "
              f"{sum(r['docs_archive'] for r in items) / n:5.2f}")

    print(f"\nwrote {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
