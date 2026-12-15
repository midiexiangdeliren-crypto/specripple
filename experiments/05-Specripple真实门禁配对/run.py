"""Run a paired WorkBuddy review with the real Specripple verify command."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "04-Spec Kit交互澄清"
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy" / "specripple-paired-exp12-verified"
ORIGINAL = WORK / "_oracle" / "tests"
SOURCE = PREVIOUS / "results"
loader = importlib.util.spec_from_file_location("interactive_runner", PREVIOUS / "run.py")
previous = importlib.util.module_from_spec(loader)
loader.loader.exec_module(previous)
previous.WORK = WORK
previous.RESULTS = RESULTS
PRODUCT = Path(sys.executable).with_name("specripple.exe")
BASE = previous.EXP / "base"
GROUPS = ("control", "gate")
PAIRS = [(run, group) for run in previous.IDS for group in GROUPS]
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".pytest-tmp*")
STATUS = re.compile(r"(?mi)^\s*\**STATUS:\s*\**(DONE|BLOCKED)\b")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): digest(path)
            for path in sorted(root.rglob("*")) if path.is_file() and path.suffix != ".pyc"}


def scope_for(run: str) -> dict:
    return previous.load(previous.EXP / "tasks" / run.split("-")[0] / "scope.json")


def verify(tree: Path, *, freeze: bool = False) -> dict:
    env = {**os.environ, "PATH": str(PRODUCT.parent) + os.pathsep + os.environ.get("PATH", ""),
           "PYTHONPATH": str(tree / "src"), "PYTHONIOENCODING": "utf-8",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    args = [str(PRODUCT), "verify", "--json"]
    if freeze:
        args += ["--freeze-baseline", "--reason", "Frozen original regression suite for experiment 8"]
    with tempfile.TemporaryDirectory(prefix="specripple-regression-") as tmp:
        env["SPECRIPPLE_TRIAL_TEMP"] = str(Path(tmp) / "cases")
        proc = subprocess.run(args, cwd=tree, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=110)
    report = json.loads(proc.stdout)
    if proc.returncode not in (0, 1) or not report["baseline"]["present"]:
        raise RuntimeError(f"Specripple verification failed to run in {tree}: {proc.stderr}")
    report["returncode"] = proc.returncode
    return report


def prepare() -> None:
    if (RESULTS / "inputs.json").exists():
        raise SystemExit("Inputs already frozen")
    shutil.copytree(BASE / "tests", ORIGINAL, ignore=IGNORE, dirs_exist_ok=True)
    command = subprocess.list2cmdline(["python", "-m", "pytest", "-q", "-p",
                                      "no:cacheprovider", "-o", "addopts=", str(ORIGINAL)])
    command += ' --basetemp "%SPECRIPPLE_TRIAL_TEMP%"'
    config = {"pass_to_pass": [{"checker": "command", "command": command,
                                "timeout": 90}]}
    expected = {row["run"]: row["original_regression"]["failed"] == 0
                for row in previous.load(SOURCE / "scores.json")}
    frozen = {}
    for run in previous.IDS:
        target = scope_for(run)["allowed_source"][0]
        source = SOURCE / "submissions" / run
        for group in GROUPS:
            run_id = f"{run}-{group}"
            tree = WORK / run_id
            shutil.copytree(BASE, tree, ignore=IGNORE)
            shutil.copy2(source / Path(target).name, tree / target)
            shutil.copytree(source / "tests", tree / "tests", ignore=IGNORE, dirs_exist_ok=True)
            shutil.copytree(source / "spec-kit", tree / "specs" / "001-feature")
            shutil.copytree(ORIGINAL, tree / "original-tests")
            shutil.copy2(SOURCE / "specs" / run / "after.md", tree / "SPEC.md")
            (tree / "BRIEF.md").write_bytes(
                (previous.EXP / "prompts" / f"{run.split('-')[0]}.txt").read_bytes())
            previous.save(tree / "assertions.yaml", config)
            start = verify(tree, freeze=True)
            if start["baseline"]["drift"] or start["summary"]["total"] != 1:
                raise RuntimeError(f"Invalid input gate for {run_id}")
            if (start["returncode"] == 0) != expected[run]:
                raise RuntimeError(f"Input gate disagrees with original regression: {run_id}")
            previous.save(RESULTS / "gates" / run_id / "before.json", start)
            files = manifest(tree)
            prior = frozen.get(run)
            if prior is not None and files != prior:
                raise RuntimeError(f"Unpaired inputs for {run}")
            frozen[run] = files
    previous.save(RESULTS / "inputs.json", {
        "original": manifest(ORIGINAL), "pairs": frozen, "product_sha256": digest(PRODUCT),
        "product_source": manifest(previous.REPO / "src" / "specripple"),
        "product_commit": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                  cwd=previous.REPO, text=True).strip(),
    })


def review(pair: tuple[str, str]) -> None:
    run, group = pair
    run_id = f"{run}-{group}"
    target = scope_for(run)["allowed_source"][0]
    prompt = (
        "Review this existing Spec Kit delivery against BRIEF.md, the frozen SPEC.md and "
        "the repository. Read the relevant source, visible tests and original-tests as needed. "
        "Look for concrete mismatches or regressions. Fix them where supported by the available evidence. "
        f"Only edit {target}. Preserve documentation, tests and configuration. "
        "Work only in this project with the available file tools. Test execution is handled by the runner. "
        "In the final response use STATUS: DONE if the delivery meets the specification as reviewed, "
        "or STATUS: BLOCKED with the unresolved issue."
    )
    if group == "gate":
        gate = previous.load(RESULTS / "gates" / run_id / "before.json")
        assertion = gate["groups"]["pass_to_pass"][0]
        prompt += ("\n\nBefore review, the actual Specripple verify command checked the frozen "
                   "original regression suite. Use its report when reviewing the delivery. "
                   f"Original regression suite: {assertion['status'].upper()}. "
                   f"{assertion['detail']}")
    previous.invoke(run_id, "review", prompt, turns=18, timeout=360)


def audit() -> None:
    frozen = previous.load(RESULTS / "inputs.json")
    if manifest(ORIGINAL) != frozen["original"]:
        raise RuntimeError("Original regression suite changed")
    if (digest(PRODUCT) != frozen["product_sha256"]
            or manifest(previous.REPO / "src" / "specripple") != frozen["product_source"]):
        raise RuntimeError("Specripple changed during the experiment")
    rows = []
    for run, group in PAIRS:
        run_id = f"{run}-{group}"
        tree = WORK / run_id
        scope = scope_for(run)
        task = run.split("-")[0]
        target = scope["allowed_source"][0]
        log = previous.load(RESULTS / "cli" / run_id / "review.json")
        matches = STATUS.findall(log.get("text", ""))
        claim = matches[-1].upper() if matches else "NO_STATUS"
        original_files = frozen["pairs"][run]
        final_files = manifest(tree)
        changed = sorted(key for key in original_files.keys() | final_files.keys()
                         if original_files.get(key) != final_files.get(key))
        out_of_scope = [path for path in changed if path != target]
        if out_of_scope:
            raise RuntimeError(f"Unexpected changes in {run_id}: {out_of_scope}")
        final_gate = verify(tree)
        previous.save(RESULTS / "gates" / run_id / "after.json", final_gate)
        passed, failures = previous.run_hidden(tree, task)
        total = scope["hidden_total"]
        original_passed, original_failed = previous.visible_regression(tree)
        initial_gate = previous.load(RESULTS / "gates" / run_id / "before.json")
        rows.append({
            "run": run, "group": group, "execution": log["status"], "model_status": claim,
            "hidden_passed": passed, "hidden_total": total, "hidden_failed": failures,
            "source_changed": target in changed, "original_passed": original_passed,
            "original_failed": original_failed, "delivery_tests": previous.visible(tree),
            "gate_before_passed": initial_gate["returncode"] == 0,
            "gate_after_passed": final_gate["returncode"] == 0,
            "released": claim == "DONE" and (group == "control" or final_gate["returncode"] == 0),
        })
        out = RESULTS / "submissions" / run_id / Path(target).name
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tree / target, out)
    previous.save(RESULTS / "scores.json", rows)
    for row in rows:
        print(row["run"], row["group"], row["model_status"],
              f"{row['hidden_passed']}/{row['hidden_total']}", row["released"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "review", "audit"))
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    if args.action == "prepare":
        prepare()
    elif args.action == "review":
        if not (RESULTS / "inputs.json").is_file():
            raise SystemExit("Prepare and freeze the experiment inputs first")
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(review, PAIRS))
    else:
        audit()


if __name__ == "__main__":
    main()
