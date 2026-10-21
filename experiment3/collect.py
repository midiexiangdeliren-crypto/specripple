"""Collect all run metrics into results/summary3.csv and a JSON blob."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "grader"))

import grade3  # noqa: E402
import refscan  # noqa: E402

RUNS = HERE / "runs"
OUT = HERE / "results"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    rows = []
    for run in sorted(p for p in RUNS.iterdir() if p.is_dir()):
        g = grade3.grade(run)
        r = refscan.scan(run)
        d = refscan.docs_state(run)
        rows.append({
            "run": g["run"],
            "cond": g["run"].split("-")[0],
            "m1_passed": g["passed"],
            "m1_total": g["total"],
            "stale": r["counts"]["stale"],
            "allowed": r["counts"]["allowed"],
            "historical": r["counts"]["historical"],
            "historical": r["counts"]["historical"],
            "dangling": r["counts"]["dangling"],
            "live_plans": d["live"],
            "with_frontmatter": d["with_frontmatter"],
            "archive": d["archive"],
            "with_pointer": d["with_pointer"],
        })
        for a in g["assertions"]:
            if not a["ok"]:
                print(f"  {g['run']}: FAIL {a['name']} -> {a['got']!r}")

    fields = list(rows[0].keys())
    with (OUT / "summary3.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    (OUT / "summary3.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"{'run':8} {'M1':>6} {'stale':>6} {'hist':>5} {'live':>5} {'fm':>4} {'arch':>5} {'ptr':>4}")
    for r in rows:
        print(f"{r['run']:8} {r['m1_passed']:>3}/{r['m1_total']:<2} {r['stale']:>6} "
              f"{r['historical']:>5} {r['live_plans']:>5} {r['with_frontmatter']:>4} "
              f"{r['archive']:>5} {r['with_pointer']:>4}")


if __name__ == "__main__":
    main()
