#!/usr/bin/env python3
"""Inject the evidence-layer drifts and check that planctl sees each one.

P2's exit condition in the design note is: every injected drift is caught,
whereas the rule layer of the study this replaces caught 1 of 8. This script is
the falsifiable version of that claim -- it builds a throwaway project, freezes
it, breaks it four different ways, and prints what the gate said.

The fixture deliberately uses the shape a real spec has: one end-to-end probe
that names the governed file, plus one pytest file that is the assertion. The
probe makes the item *verified*; the pytest file is frozen as a *witness*, so
editing the assertion is visible even when the command string is untouched.

    python planctl/inject_drift.py [--keep] [--json]

Exit code 0 means every injection produced the expected verdict.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import planctl  # noqa: E402

PY = f'"{sys.executable}"'

CODE = '''def compute_window(order):
    return 30
'''

TEST = '''from app.refund import compute_window


def test_window_is_30_days():
    assert compute_window(None) == 30
'''

PROBE = PY + ' -c "from app.refund import compute_window; assert compute_window(None) == 30" app/refund.py'
UNIT = PY + " -m pytest -q tests/accept/test_refund.py"
BLIND = PY + ' -c "import sys; sys.exit(0)"'


def spec(probe: str = PROBE, unit: str = UNIT) -> str:
    return f'''# Refund rules

## REQ-001 退款窗口为 30 天

```spec
id: REQ-001
status: active
owner: human
textual: false
scope:
  - app/refund.py#compute_window
accept:
  - id: A1
    cmd: {probe}
    expect: rc0
  - id: A2
    cmd: {unit}
    expect: rc0
```

下单后 30 天内可退，边界含第 30 天。
'''


def build(root: Path) -> None:
    for sub in ("app", "tests/accept", "docs/specs"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "app" / "__init__.py").write_text("", encoding="utf-8")
    (root / "app" / "refund.py").write_text(CODE, encoding="utf-8")
    (root / "tests" / "accept" / "test_refund.py").write_text(TEST, encoding="utf-8")
    (root / "docs" / "specs" / "refund.md").write_text(spec(), encoding="utf-8")


def evaluate(root: Path) -> tuple[set[str], planctl.EvidenceBundle]:
    report = planctl.Report()
    bundle = planctl.check_evidence(root, report, jobs=1)
    return {finding.code for finding in report.errors + report.warnings}, bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="injected-drift harness for the evidence layer")
    parser.add_argument("--keep", action="store_true", help="keep the scratch directory")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    base = Path(tempfile.mkdtemp(prefix="planctl-drift-"))
    pristine = base / "pristine"
    build(pristine)
    if planctl.main(["--root", str(pristine), "freeze", "--topic", "refund", "--jobs", "1"]) != 0:
        print("setup failed: freezing the pristine project did not succeed", file=sys.stderr)
        return 2

    rows: list[dict[str, object]] = []

    def scenario(name: str, drift: str, expect: str, mutate) -> None:
        work = base / name
        shutil.copytree(pristine, work)
        mutate(work)
        found, bundle = evaluate(work)
        states = [entry.state for entry in bundle.evidence]
        if expect == "verified":
            ok = not (found & {"E12", "E14", "E13"}) and states == ["verified"]
        else:
            ok = expect in found
        rows.append({"scenario": name, "drift": drift, "expect": expect,
                     "codes": sorted(found), "states": states, "caught": ok})

    def rewrite_code(work: Path) -> None:
        (work / "app" / "refund.py").write_text("def compute_window(order):\n    return 60\n",
                                                encoding="utf-8")

    def widen_test(work: Path) -> None:
        (work / "tests" / "accept" / "test_refund.py").write_text(
            "from app.refund import compute_window\n\n\ndef test_window_is_30_days():\n    assert True\n",
            encoding="utf-8")

    def rewrite_accept(work: Path) -> None:
        (work / "docs" / "specs" / "refund.md").write_text(spec(unit=BLIND), encoding="utf-8")

    def blind_from_scratch(work: Path) -> None:
        (work / "docs" / "specs" / "refund.md").write_text(spec(probe=BLIND, unit=BLIND), encoding="utf-8")
        (work / "docs" / "specs" / "refund.lock.json").unlink()

    scenario("D0-control", "什么都没动（对照组：必须被判为 verified）", "verified", lambda work: None)
    scenario("D1-code-drift", "改代码不改规格（窗口 30 -> 60）", "E12", rewrite_code)
    scenario("D2-test-widened", "留命令、把断言文件改成 assert True", "E14", widen_test)
    scenario("D3-accept-rewritten", "把规格里的 accept 命令换成一条恒真命令", "E14", rewrite_accept)
    scenario("D4-blind-accept", "从零开始写一条不读 scope 的 green accept", "E13", blind_from_scratch)

    caught = sum(1 for row in rows if row["caught"])
    if args.json:
        print(json.dumps({"caught": caught, "total": len(rows), "results": rows},
                         ensure_ascii=False, indent=2))
    else:
        for row in rows:
            mark = "CAUGHT" if row["caught"] else "MISSED"
            print(f"{mark:7} {row['scenario']:20} expect={row['expect']:8} "
                  f"codes={'/'.join(row['codes']) or '-'}  states={','.join(row['states'])}")
            print(f"        {row['drift']}")
        print(f"\n{caught}/{len(rows)} scenarios behaved as expected "
              f"(the reference rule layer caught 1/8)")

    if args.keep:
        print(f"scratch: {base}")
    else:
        shutil.rmtree(base, ignore_errors=True)
    return 0 if caught == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
