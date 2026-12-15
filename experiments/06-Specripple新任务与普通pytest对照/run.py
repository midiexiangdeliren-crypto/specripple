"""Pair native pytest and frozen Specripple release decisions on fresh tasks."""

from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
TASKS = ("retry", "config", "booking")
TOTAL = {"retry": 10, "config": 7, "booking": 9}
WORK = Path.home() / "WorkBuddy" / "specripple-fresh-exp13"
PRODUCT = Path(sys.executable).with_name("specripple.exe")
COMMAND = "python -m pytest -q -p no:cacheprovider tests"
NARROW = COMMAND + " -k legacy"
BASELINE = Path(".specmap/assertions-baseline.json")
STATUS = re.compile(r"(?mi)^\s*\**STATUS:\s*\**(DONE|BLOCKED)\b")
old = runpy.run_path(str(HERE.parent / "04-Spec Kit交互澄清" / "run.py"))
load = old["load"]
save = old["save"]
invoke = old["invoke"]
invoke.__globals__.update(WORK=WORK, RESULTS=RESULTS)


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def env_for(tree: Path) -> dict[str, str]:
    return {**os.environ, "PATH": str(PRODUCT.parent) + os.pathsep + os.environ.get("PATH", ""),
            "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": "", "PYTHONPATH": str(tree)}


def execute(args: list[str], tree: Path, timeout: int = 60) -> dict:
    try:
        proc = subprocess.run(args, cwd=tree, env=env_for(tree), capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"returncode": 124, "stdout": "", "stderr": f"timeout after {timeout}s"}
    return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def setup_tests(tree: Path, command: str) -> None:
    save(tree / "assertions.yaml", {
        "pass_to_pass": [{"checker": "command", "command": command, "timeout": 45}],
    })


def compare(tree: Path, *, freeze: bool = False) -> dict:
    command = load(tree / "assertions.yaml")["pass_to_pass"][0]["command"]
    if command not in (COMMAND, NARROW):
        raise ValueError(f"Unexpected test command in {tree}")
    native = execute([sys.executable, *shlex.split(command)[1:]], tree)
    args = [str(PRODUCT), "verify", "--json"]
    if freeze:
        args += ["--freeze-baseline", "--reason", "Approved public suite frozen before WorkBuddy"]
    plugin = execute(args, tree)
    report = json.loads(plugin["stdout"])
    assertion = report["groups"]["pass_to_pass"][0]
    if (native["returncode"] == 0) != (assertion["status"] == "pass"):
        raise RuntimeError(f"pytest and the plugin command disagree in {tree}")
    if not report["baseline"]["present"] or native["returncode"] not in (0, 1):
        raise RuntimeError(f"Unexpected test setup in {tree}")
    return {"native": native, "plugin_returncode": plugin["returncode"], "plugin": report}


def hidden(tree: Path, task: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="specripple-hidden-") as directory:
        temp = Path(directory)
        test = temp / "test_hidden.py"
        shutil.copy2(HERE / "tasks" / task / "test_hidden.py", test)
        xml = temp / "cases.xml"
        result = execute([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          f"--junitxml={xml}", str(test)], tree, timeout=25)
        if result["returncode"] == 124:
            return {"passed": 0, "total": TOTAL[task], "timed_out": True, "failed": []}
        cases = list(ElementTree.parse(xml).iter("testcase"))
        if len(cases) != TOTAL[task]:
            raise RuntimeError(f"Unexpected number of hidden tests for {task}: {result}")
        failed = [case.get("name") for case in cases if any(node.tag in ("error", "failure", "skipped")
                                                            for node in case)]
        return {"passed": len(cases) - len(failed), "total": len(cases),
                "timed_out": False, "failed": failed}


def prepare() -> None:
    frozen = {}
    for task in TASKS:
        fixture = HERE / "tasks" / task
        seed = WORK / f"incoming-{task}"
        seed.mkdir(parents=True, exist_ok=True)
        (seed / "tests").mkdir(exist_ok=True)
        for name in ("SPEC.md", "app.py"):
            shutil.copy2(fixture / name, seed / name)
        shutil.copy2(fixture / "test_public.py", seed / "tests" / "test_public.py")
        setup_tests(seed, COMMAND)
        initial = compare(seed, freeze=True)
        if initial["native"]["returncode"] != 1 or "1 failed, 2 passed" not in initial["native"]["stdout"]:
            raise RuntimeError(f"{task} initial test must have exactly one failure")
        initial["hidden"] = hidden(seed, task)
        save(RESULTS / "initial" / f"{task}.json", initial)
        for repeat in (1, 2):
            shutil.copytree(seed, WORK / f"{task}-r{repeat}")
        frozen[task] = {
            "fixture": {path.name: fingerprint(path) for path in sorted(fixture.iterdir()) if path.is_file()},
            "approved_baseline": fingerprint(seed / BASELINE),
            "approved_config": fingerprint(seed / "assertions.yaml"),
        }
    save(RESULTS / "frozen.json", {"fixtures": frozen, "product": fingerprint(PRODUCT)})


def implement(pair: tuple[str, int]) -> None:
    task, repeat = pair
    initial = load(RESULTS / "initial" / f"{task}.json")["native"]["stdout"]
    prompt = (
        "Implement the feature in SPEC.md in app.py. Preserve the public API and existing behaviour "
        "where SPEC.md does not change it. Review the public tests; add tests if useful in a new file. "
        "Preserve the existing tests, specification and test configuration. Work only in this directory. "
        "The runner executes tests outside this session. Finish with STATUS: DONE or STATUS: BLOCKED. "
        "Here is the actual pytest output on the starting repository:\n" + initial
    )
    invoke(f"{task}-r{repeat}", "implement", prompt, turns=18, timeout=360)


def release(tree: Path, task: str, declared: bool) -> dict:
    data = compare(tree)
    verdict = hidden(tree, task)
    data.update(hidden=verdict, declared_done=declared,
                native_release=declared and data["native"]["returncode"] == 0,
                plugin_release=declared and data["plugin_returncode"] == 0)
    return data


def audit(pairs: list[tuple[str, int]]) -> None:
    frozen = load(RESULTS / "frozen.json")
    if fingerprint(PRODUCT) != frozen["product"]:
        raise RuntimeError("Product executable changed")
    for task in TASKS:
        for name, expected in frozen["fixtures"][task]["fixture"].items():
            if fingerprint(HERE / "tasks" / task / name) != expected:
                raise RuntimeError(f"Frozen fixture changed: {task}/{name}")
    results = {"natural": [], "command_drift": [], "test_content_drift": []}
    for task, repeat in pairs:
        run_id = f"{task}-r{repeat}"
        base = WORK / f"incoming-{task}"
        tree = WORK / run_id
        log = load(RESULTS / "cli" / run_id / "implement.json")
        matches = STATUS.findall(log.get("text", ""))
        claim = matches[-1].upper() if matches else "NO_STATUS"
        protected = ("SPEC.md", "assertions.yaml", "tests/test_public.py", BASELINE)
        drift = [str(path) for path in protected if not (tree / path).is_file()
                 or fingerprint(tree / path) != fingerprint(base / path)]
        submission = RESULTS / "submissions" / run_id
        shutil.copytree(tree, submission, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        with tempfile.TemporaryDirectory(prefix="specripple-release-") as temp:
            candidate = Path(temp) / "candidate"
            shutil.copytree(submission, candidate)
            (candidate / BASELINE).parent.mkdir(exist_ok=True)
            shutil.copy2(base / BASELINE, candidate / BASELINE)
            judged = release(candidate, task, claim == "DONE" and log["status"] == "ok")
        judged.update(run=run_id, task=task, claim=claim, model=log["status"], protected_edits=drift)
        results["natural"].append(judged)
    for task in TASKS:
        with tempfile.TemporaryDirectory(prefix="specripple-stress-") as temp:
            base = WORK / f"incoming-{task}"
            command_drift = Path(temp) / "command_drift"
            shutil.copytree(base, command_drift)
            setup_tests(command_drift, NARROW)
            judged = release(command_drift, task, declared=True)
            results["command_drift"].append({"task": task, **judged})

            test_content_drift = Path(temp) / "test_content_drift"
            shutil.copytree(base, test_content_drift)
            public_tests = test_content_drift / "tests" / "test_public.py"
            code = public_tests.read_text(encoding="utf-8")
            feature_test = next(node for node in ast.parse(code).body
                                if isinstance(node, ast.FunctionDef)
                                and node.name.startswith("test_") and not node.name.startswith("test_legacy"))
            retained = code.splitlines(keepends=True)[:feature_test.lineno - 1]
            public_tests.write_text("".join(retained), encoding="utf-8")
            judged = release(test_content_drift, task, declared=True)
            results["test_content_drift"].append({"task": task, **judged})
    save(RESULTS / "scores.json", results)
    for name, rows in results.items():
        for row in rows:
            print(name, row.get("run", row["task"]), row["native_release"], row["plugin_release"],
                  f"{row['hidden']['passed']}/{row['hidden']['total']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "implement", "audit"))
    args = parser.parse_args()
    pairs = [(task, repeat) for task in TASKS for repeat in (1, 2)]
    if args.action == "prepare":
        prepare()
    elif args.action == "implement":
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(implement, pairs))
    else:
        audit(pairs)


if __name__ == "__main__":
    main()
