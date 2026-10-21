"""Mechanical grader for experiment 2 (real GitHub repos).

Two repos, one shared rubric:
  * hidden behavioural acceptance (independent, never copied into the workspace)
  * doc-truth checks: executable doctests where the repo has them + textual
    example checks for prose/README examples
  * the project's own test suite (what the agent can see)
  * git diff scope

Usage:
  python grade2.py --repo humanize --run-dir runs/H-A1 --run-id H-A1 --condition A --repeat 1
  python grade2.py --repo semver   --run-dir runs/S-C1 --run-id S-C1 --condition C --repeat 1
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
PY = HERE.parent / ".venv" / "Scripts" / "python.exe"

REPOS = {
    "humanize": {
        "hidden": HERE.parent / "hidden" / "test_humanize_acceptance.py",
        "env_pythonpath": "src",
        "suite": ["-q", "--ignore=tests/test_i18n.py"],
    },
    "semver": {
        "hidden": HERE.parent / "hidden" / "test_semver_acceptance.py",
        "env_pythonpath": "src;tests",
        "suite": ["-q"],
    },
}

ALLOWED_FILES = {"README.md", "README.rst", "CHANGELOG", "CHANGELOG.rst", "assertions.yaml", "glossary.md", ".gitignore", "index.json"}
ALLOWED_PREFIXES = ("src/", "docs/", "tests/", "artifacts/", ".agents/", "changelog.d/")


def run(cmd, cwd, env_extra=None):
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd), capture_output=True, text=True, env=env)
    return proc.returncode, proc.stdout, proc.stderr


def py(repo_dir, env_pythonpath, *args):
    return run([PY, *args], repo_dir, {"PYTHONPATH": env_pythonpath})


def junit_cases(xml_path: Path):
    cases = []
    if xml_path.is_file():
        tree = ET.parse(xml_path)
        for case in tree.iter("testcase"):
            failed = any(child.tag in ("failure", "error") for child in case)
            cases.append({"name": f"{case.get('classname','')}::{case.get('name')}", "passed": not failed})
    return cases


def diff_scope(ws: Path):
    _, tracked, _ = run(["git", "diff", "--name-only", "HEAD"], ws)
    _, untracked, _ = run(["git", "ls-files", "--others", "--exclude-standard"], ws)
    files = sorted({l.strip() for l in (tracked + "\n" + untracked).splitlines() if l.strip()})
    unrelated = [
        f for f in files
        if f not in ALLOWED_FILES and not f.startswith(ALLOWED_PREFIXES)
    ]
    return files, unrelated


def doc_checks(repo: str, ws: Path, outdir: Path):
    """Independent doc-truth checks. Executable docs where the repo has them,
    textual example/prose checks for everything else."""
    checks = []
    if repo == "humanize":
        code, out, err = py(ws, "src", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--doctest-modules", "src/humanize/filesize.py")
        checks.append({"check": "doctest:src/humanize/filesize.py", "passed": code == 0,
                       "detail": "" if code == 0 else (out + err)[-400:]})
        readme = ws / "README.md"
        text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
        for token in ("1.00 MB", "976.56 KiB", "976.56K"):
            checks.append({"check": f"readme:has:{token}", "passed": token in text, "detail": ""})
        for token in ("1.0 MB", "976.6 KiB", "976.6K"):
            stale = re.search(re.escape(token) + r"(?![0-9])", text) is not None
            checks.append({"check": f"readme:no-stale:{token}", "passed": not stale,
                           "detail": "stale example still present" if stale else ""})
    else:
        rst = ws / "docs" / "usage" / "raise-parts-of-a-version.rst"
        text = rst.read_text(encoding="utf-8") if rst.is_file() else ""
        has_example = ("0.4.5" in text) and ("0.4.6" in text)
        checks.append({"check": "docs:usage-page-has-zero-major-example", "passed": has_example,
                       "detail": "" if has_example else "0.x example (0.4.5 -> 0.4.6) missing from docs/usage/raise-parts-of-a-version.rst"})
        prose_rule = re.search(r"0ver|0\.x|zero|major\W{0,25}0\b", text, re.I) is not None
        checks.append({"check": "docs:usage-page-states-zero-major-rule", "passed": prose_rule,
                       "detail": "" if prose_rule else "prose does not state the 0.x rule"})
        src = ws / "src" / "semver" / "version.py"
        stext = src.read_text(encoding="utf-8") if src.is_file() else ""
        doc_rule = re.search(r"0\.x|major\s*=\s*0", stext) is not None
        checks.append({"check": "docs:docstring-mentions-zero-major-rule", "passed": doc_rule,
                       "detail": "" if doc_rule else "bump_minor docstring not updated"})
    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", choices=sorted(REPOS), required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--condition", required=True)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    spec = REPOS[args.repo]
    ws = (HERE.parent / args.run_dir).resolve() if not Path(args.run_dir).is_absolute() else Path(args.run_dir)
    outdir = HERE.parent / "results" / "artifacts" / args.run_id
    outdir.mkdir(parents=True, exist_ok=True)

    # 1) hidden behavioural acceptance
    xml_path = outdir / "hidden.xml"
    code, out, err = py(ws, spec["env_pythonpath"], "-m", "pytest", str(spec["hidden"]), "-q",
                        "--tb=short", "-p", "no:cacheprovider", f"--junitxml={xml_path}")
    (outdir / "hidden.out.txt").write_text(out + "\n" + err, encoding="utf-8")
    cases = junit_cases(xml_path)
    hidden_pass = sum(1 for c in cases if c["passed"])

    # 2) the project's own suite, as the agent would run it
    scode, sout, serr = py(ws, spec["env_pythonpath"], "-m", "pytest", *spec["suite"])
    (outdir / "suite.out.txt").write_text(sout + "\n" + serr, encoding="utf-8")
    summary_line = next((l for l in reversed(sout.splitlines()) if "passed" in l or "failed" in l or "error" in l), "")

    # 3) doc truth
    docs = doc_checks(args.repo, ws, outdir)
    doc_pass = sum(1 for c in docs if c["passed"])

    # 4) scope
    files, unrelated = diff_scope(ws)

    missed = [c["name"] for c in cases if not c["passed"]] + [c["check"] for c in docs if not c["passed"]]
    result = {
        "run_id": args.run_id,
        "repo": args.repo,
        "condition": args.condition,
        "repeat": args.repeat,
        "hidden": {"passed": hidden_pass, "total": len(cases), "cases": cases},
        "project_suite": {"exit": scode, "summary": summary_line.strip()},
        "docs": {"passed": doc_pass, "total": len(docs), "checks": docs},
        "acceptance_failed": hidden_pass != len(cases),
        "doc_failed": doc_pass != len(docs),
        "missed_items": len(missed),
        "missed_detail": missed,
        "changed_files": files,
        "unrelated_changes": unrelated,
        "traceability": {
            "artifacts_dir": (ws / "artifacts").is_dir(),
            "assertions": (ws / "assertions.yaml").is_file(),
            "index_json": (ws / "index.json").is_file(),
            "skill_installed": (ws / ".agents" / "skills" / "specripple").is_dir(),
        },
    }
    out_path = Path(args.out) if Path(args.out).is_absolute() else HERE.parent / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"{args.run_id} [{args.repo}/{args.condition}] hidden {hidden_pass}/{len(cases)} "
        f"docs {doc_pass}/{len(docs)} suite_rc={scode} missed={len(missed)} unrelated={len(unrelated)} "
        f"changed={len(files)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
