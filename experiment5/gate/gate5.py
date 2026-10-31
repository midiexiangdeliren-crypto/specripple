"""Spec gate for experiment 5.

Runs the reviewer-held acceptance suite plus the spec-declared scope check against one
run directory, and writes a human-readable report. The hidden test source is never copied
into the run directory.

Usage:
    python experiment5/gate/gate5.py --run experiment5/runs/T1-B-r1 --task T1 \
        --json-out <path>
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
BASE = EXPERIMENT / "base"
HIDDEN = EXPERIMENT / "hidden"
TASKS = EXPERIMENT / "tasks"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _code_files(root: Path) -> dict[str, Path]:
    skip = {"tests", "docs", "logs", "__pycache__", ".pytest-tmp", ".git"}
    found = {}
    for path in root.rglob("*.py"):
        rel = path.relative_to(root)
        if any(part in skip for part in rel.parts):
            continue
        found[rel.as_posix()] = path
    return found


def changed_source(run: Path, allowed: set[str]) -> list[str]:
    """Return code files that differ from the base and are not declared in scope.

    Tests and documentation are not part of the code scope; any other Python file that
    was added, edited or deleted outside the declared list is a violation.
    """
    base_files = _code_files(BASE)
    run_files = _code_files(run)
    violations = []
    for rel, path in sorted(run_files.items()):
        base = base_files.get(rel)
        if base is None or sha(base) != sha(path):
            if rel not in allowed:
                violations.append(rel)
    for rel in sorted(base_files):
        if rel not in run_files and rel not in allowed:
            violations.append(rel + " (deleted)")
    return violations


def missing_symbols(run: Path, expected: list[str]) -> list[str]:
    missing = []
    parsed: dict[str, set[str]] = {}
    for ref in expected:
        rel, _, symbol = ref.partition("#")
        path = run / rel
        if rel not in parsed:
            names: set[str] = set()
            if path.is_file():
                try:
                    # utf-8-sig: Windows editors (and PowerShell 5.1) write a BOM, which
                    # CPython tolerates on import but ast.parse rejects as a stray U+FEFF.
                    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
                except SyntaxError:
                    names = set()
                else:
                    for node in tree.body:
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                            names.add(node.name)
                        elif isinstance(node, ast.Assign):
                            for target in node.targets:
                                if isinstance(target, ast.Name):
                                    names.add(target.id)
            parsed[rel] = names
        if symbol not in parsed[rel]:
            missing.append(ref)
    return missing


def run_hidden(run: Path, task: str) -> tuple[int, list[str], str]:
    total = json.loads((TASKS / task / "scope.json").read_text(encoding="utf-8"))["hidden_total"]
    test_file = HIDDEN / f"test_{task.lower()}.py"
    with tempfile.TemporaryDirectory(prefix="gate5-") as tmp:
        junit = Path(tmp) / "report.xml"
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            str(test_file),
            "--basetemp",
            str(Path(tmp) / "bt"),
            "-p",
            "no:cacheprovider",
            f"--junitxml={junit}",
        ]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(run / "src")
        proc = subprocess.run(cmd, cwd=run, env=env, capture_output=True, text=True)
        failures: list[str] = []
        passed = 0
        if junit.is_file():
            tree = ET.parse(junit)
            for case in tree.iter("testcase"):
                name = f"{case.get('classname', '')}.{case.get('name', '')}".strip(".")
                bad = any(child.tag in {"failure", "error"} for child in case)
                skipped = any(child.tag == "skipped" for child in case)
                if bad or skipped:
                    failures.append(name)
                else:
                    passed += 1
        else:
            failures.append("collection error: " + (proc.stdout or proc.stderr)[-300:])
        if not failures and passed < total:
            failures.append("collection or import error (no per-test results)")
        passed = min(passed, total)
        return passed, failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--json-out")
    args = parser.parse_args()

    run = Path(args.run).resolve()
    scope = json.loads((TASKS / args.task / "scope.json").read_text(encoding="utf-8"))
    allowed = set(scope["allowed_source"])

    passed, failures = run_hidden(run, args.task)
    outside = changed_source(run, allowed)
    missing = missing_symbols(run, scope["expected_symbols"])
    total = scope["hidden_total"]
    ok = passed == total and not outside and not missing

    lines = [
        f"GATE REPORT ({args.task})",
        f"acceptance: {passed}/{total} passed",
    ]
    if failures:
        lines.append("failed: " + ", ".join(failures[:20]))
        if len(failures) > 20:
            lines.append(f"... and {len(failures) - 20} more")
    if outside:
        lines.append("outside the declared scope: " + ", ".join(outside))
    if missing:
        lines.append("missing declared symbols: " + ", ".join(missing))
    lines.append("result: " + ("PASS" if ok else "FAIL"))
    report = "\n".join(lines)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(
                {
                    "task": args.task,
                    "passed": passed,
                    "total": total,
                    "failures": failures,
                    "outside_scope": outside,
                    "missing_symbols": missing,
                    "ok": ok,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    print(report)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
