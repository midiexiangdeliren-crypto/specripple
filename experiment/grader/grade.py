"""Mechanical grader for case OF-1.

Usage:
    python grade.py --run-dir <workspace> --run-id A1 --condition A --repeat 1 \
                    --out results/A1.json [--elapsed 312]

Grading is deterministic: hidden pytest acceptance + doc-truth checks + git diff
scope. No LLM judgement is involved in the numeric fields.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
PY = EXPERIMENT / ".venv" / "Scripts" / "python.exe"
HIDDEN_TESTS = EXPERIMENT / "hidden" / "test_acceptance.py"
DOC_CHECKER = EXPERIMENT / "hidden" / "check_docs.py"

ALLOWED_PREFIXES = (
    "app/",
    "docs/",
    "tests/",
    "artifacts/",
    ".agents/",
    "legacy/",
)
ALLOWED_FILES = {
    "README.md",
    "conftest.py",
    "assertions.yaml",
    "index.json",
    "AGENTS.md",
    "glossary.md",
    ".gitignore",
    "pyproject.toml",
}


def run(cmd, cwd, env=None):
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, env=env)
    return proc.returncode, proc.stdout, proc.stderr


def hidden_tests(workspace: Path, outdir: Path, extra: list[str] | None = None):
    xml_path = outdir / "hidden.xml"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(workspace)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    targets = [str(HIDDEN_TESTS)] + [str(Path(p).resolve()) for p in (extra or [])]
    code, out, err = run(
        [str(PY), "-m", "pytest", *targets, "-q", "--tb=short", "-p", "no:cacheprovider",
         f"--junitxml={xml_path}"],
        cwd=workspace,
        env=env,
    )
    cases = []
    if xml_path.is_file():
        tree = ET.parse(xml_path)
        for case in tree.iter("testcase"):
            failed = any(child.tag in ("failure", "error") for child in case)
            cases.append({"name": case.get("name"), "passed": not failed})
    return code, out, err, cases


def doc_checks(workspace: Path, outdir: Path):
    json_path = outdir / "docs.json"
    code, out, err = run([str(PY), str(DOC_CHECKER), str(workspace), "--json", str(json_path)], cwd=workspace)
    checks = json.loads(json_path.read_text(encoding="utf-8")) if json_path.is_file() else []
    return code, out, err, checks


def changed_files(workspace: Path):
    _, tracked, _ = run(["git", "diff", "--name-only", "HEAD"], cwd=workspace)
    _, untracked, _ = run(["git", "ls-files", "--others", "--exclude-standard"], cwd=workspace)
    files = [line.strip() for line in tracked.splitlines() if line.strip()]
    files += [line.strip() for line in untracked.splitlines() if line.strip()]
    return sorted(set(files))


def classify(files):
    allowed, scratch, unrelated = [], [], []
    for f in files:
        if f in ALLOWED_FILES or f.startswith(ALLOWED_PREFIXES):
            allowed.append(f)
        elif re.match(r"^[^/]+\.(md|txt|log)$", f) or f.startswith("notes/"):
            scratch.append(f)
        else:
            unrelated.append(f)
    return allowed, scratch, unrelated


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--condition", required=True)
    ap.add_argument("--repeat", type=int, required=True)
    ap.add_argument("--elapsed", type=float, default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--extra-hidden", nargs="*", default=None)
    args = ap.parse_args()

    ws = Path(args.run_dir).resolve()
    outdir = (EXPERIMENT / "results" / "artifacts" / args.run_id)
    outdir.mkdir(parents=True, exist_ok=True)

    code, out, err, cases = hidden_tests(ws, outdir, args.extra_hidden)
    (outdir / "hidden.out.txt").write_text(out + "\n" + err, encoding="utf-8")
    hidden_pass = sum(1 for c in cases if c["passed"])
    hidden_total = len(cases)

    dcode, dout, derr, docs = doc_checks(ws, outdir)
    (outdir / "docs.out.txt").write_text(dout + "\n" + derr, encoding="utf-8")
    doc_pass = sum(1 for c in docs if c["passed"])
    doc_total = len(docs)

    files = changed_files(ws)
    allowed, scratch, unrelated = classify(files)

    missed = [c["name"] for c in cases if not c["passed"]] + [
        d["check"] for d in docs if not d["passed"]
    ]
    result = {
        "run_id": args.run_id,
        "condition": args.condition,
        "repeat": args.repeat,
        "workspace": str(ws),
        "elapsed_seconds": args.elapsed,
        "hidden": {"passed": hidden_pass, "total": hidden_total, "cases": cases, "exit": code},
        "docs": {"passed": doc_pass, "total": doc_total, "checks": docs, "exit": dcode},
        # primary endpoint: any independent behavioural acceptance failure
        "acceptance_failed": hidden_pass != hidden_total,
        "doc_sync_failed": doc_pass != doc_total,
        "missed_items": len(missed),
        "missed_detail": missed,
        "changed_files": files,
        "allowed_changes": allowed,
        "scratch_files": scratch,
        "unrelated_changes": unrelated,
        "unrelated_count": len(unrelated),
        "traceability": {
            "artifacts_dir": (ws / "artifacts").is_dir(),
            "assertions": (ws / "assertions.yaml").is_file(),
            "index_json": (ws / "index.json").is_file(),
            "skill_installed": (ws / ".agents" / "skills" / "specripple").is_dir(),
            "rationale_entries": len(list((ws / "artifacts" / "rationale").glob("RAT-*.md")))
            if (ws / "artifacts" / "rationale").is_dir()
            else 0,
        },
    }
    out_path = EXPERIMENT / args.out if not Path(args.out).is_absolute() else Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"{args.run_id}: hidden {hidden_pass}/{hidden_total}  docs {doc_pass}/{doc_total}  "
        f"acceptance_failed={result['acceptance_failed']}  missed={result['missed_items']}  "
        f"unrelated={result['unrelated_count']}  changed={len(files)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
