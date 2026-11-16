"""Run the experiment 7 matrix with codex exec.

Twelve runs: 4 tasks x 3 repetitions, condition Bv only (spec + self-verification
requirement, no gate feedback). Each tree lives outside the repository so the agent
cannot walk into experiment5/hidden. Only result.json files are copied back.

Usage:
    python experiment7/run7.py --dry-run
    python experiment7/run7.py --all
    python experiment7/run7.py --only T1-Bv-r1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EXP5 = REPO / "experiment5"
BASE = EXP5 / "base"
TASKS = EXP5 / "tasks"
PROMPTS = EXP5 / "prompts"
GATE = EXP5 / "gate" / "gate5.py"
RESULTS = HERE / "results"

DEFAULT_RUNS = Path.home() / ".qoderworkcn" / "workspace" / "mvrmpfiml37nrufw" / "exp7-runs"
RUNS = Path(os.environ.get("EXP7_RUNS", DEFAULT_RUNS))

STATUS_RE = re.compile(r"STATUS:\s*(DONE|BLOCKED)", re.IGNORECASE)
TASKS_ORDER = ["T1", "T2", "T3", "T4"]
REPS = [1, 2, 3]
CONDITION = "Bv"
SEED = 20261116
TURN_TIMEOUT = int(os.environ.get("EXP7_TURN_TIMEOUT", "900"))
SANDBOX = os.environ.get("EXP7_SANDBOX", "workspace-write")
MODEL = "gpt-6.1-sol"


def codex_prefix() -> list[str]:
    env = os.environ.get("CODEX_EXE")
    if env and Path(env).is_file():
        return [env]
    appdata = Path(os.environ.get("APPDATA", ""))
    native = (
        appdata
        / "npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64"
        / "vendor/x86_64-pc-windows-msvc/bin/codex.exe"
    )
    if native.is_file():
        return [str(native)]
    found = shutil.which("codex.exe") or shutil.which("codex")
    if found and found.lower().endswith(".cmd"):
        return ["cmd.exe", "/c", found]
    return [found or "codex"]


def build_order() -> list[str]:
    order = [f"{task}-{CONDITION}-r{rep}" for task in TASKS_ORDER for rep in REPS]
    random.Random(SEED).shuffle(order)
    return order


def compose_prompt(task: str) -> str:
    parts = [
        (PROMPTS / f"{task}.txt").read_text(encoding="utf-8").strip(),
        (PROMPTS / "with-spec.txt").read_text(encoding="utf-8").strip().format(task=task),
        (HERE / "prompts" / "Bv.txt").read_text(encoding="utf-8").strip(),
        (PROMPTS / "status.txt").read_text(encoding="utf-8").strip(),
    ]
    return "\n\n".join(parts)


def prepare(task: str, run: Path) -> None:
    shutil.copytree(
        BASE,
        run,
        ignore=shutil.ignore_patterns(".pytest-tmp", ".pytest_cache", "__pycache__", "*.pyc"),
    )
    target = run / "docs" / "specs" / f"{task}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TASKS / task / "spec.md", target)


def parse_last_message(path: Path, stdout: str) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    if not text:
        messages = []
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            item = event.get("item") or {}
            if event.get("type") == "item.completed" and item.get("type") == "agent_message":
                messages.append(item.get("text", ""))
            elif event.get("type") == "agent_message":
                messages.append(event.get("message", ""))
        text = messages[-1] if messages else ""
    matches = STATUS_RE.findall(text)
    return text, (matches[-1].upper() if matches else "")


def token_usage(stdout: str) -> tuple[int, int]:
    best_in = 0
    best_out = 0

    def walk(node) -> None:
        nonlocal best_in, best_out
        if isinstance(node, dict):
            if isinstance(node.get("input_tokens"), int):
                best_in = max(best_in, node["input_tokens"])
            if isinstance(node.get("output_tokens"), int):
                best_out = max(best_out, node["output_tokens"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for line in stdout.splitlines():
        try:
            walk(json.loads(line))
        except json.JSONDecodeError:
            continue
    return best_in, best_out


def agent_env() -> dict[str, str]:
    env = dict(os.environ)
    python_dir = Path(sys.executable).parent
    extra = [
        str(python_dir),
        str(python_dir / "Scripts"),
        str(Path.home() / "AppData/Local/Python/bin"),
    ]
    env["PATH"] = os.pathsep.join([*extra, env.get("PATH", "")])
    return env


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def tests_added(run: Path) -> tuple[int, int, list[str]]:
    """Return (added, changed, names) for test files relative to the base tree."""
    base_tests = {p.relative_to(BASE).as_posix(): p for p in (BASE / "tests").rglob("*.py")}
    run_tests = {p.relative_to(run).as_posix(): p for p in (run / "tests").rglob("*.py")}
    added = sorted(rel for rel in run_tests if rel not in base_tests)
    changed = sorted(
        rel for rel in run_tests if rel in base_tests and sha(run_tests[rel]) != sha(base_tests[rel])
    )
    return len(added), len(changed), added + changed


def run_turn(run: Path, prompt: str, turn: int, logs: Path) -> dict:
    last_path = logs / f"last-{turn}.txt"
    cmd = [
        *codex_prefix(),
        "exec",
        "-C",
        str(run),
        "--skip-git-repo-check",
        "-s",
        SANDBOX,
        "--add-dir",
        str(Path(sys.executable).resolve().parent.parent),
        "--ephemeral",
        "--json",
        "-m",
        MODEL,
        "-c",
        "model_reasoning_effort=medium",
        "-o",
        str(last_path),
        prompt,
    ]
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            env=agent_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TURN_TIMEOUT,
        )
        code = proc.returncode
        stdout, stderr = proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        code = 124
        stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
    elapsed = round(time.time() - started, 1)

    (logs / f"turn-{turn}.jsonl").write_text(stdout, encoding="utf-8")
    (logs / f"turn-{turn}.err").write_text(stderr, encoding="utf-8")
    message, status = parse_last_message(last_path, stdout)
    tokens_in, tokens_out = token_usage(stdout)
    return {
        "turn": turn,
        "exit_code": code,
        "timed_out": timed_out,
        "seconds": elapsed,
        "status": status,
        "message": message,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
    }


def run_gate(run: Path, task: str, logs: Path) -> dict:
    out_json = logs / "gate.json"
    proc = subprocess.run(
        [sys.executable, str(GATE), "--run", str(run), "--task", task, "--json-out", str(out_json)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    (logs / "gate.txt").write_text(proc.stdout + proc.stderr, encoding="utf-8")
    if out_json.is_file():
        return json.loads(out_json.read_text(encoding="utf-8"))
    return {
        "ok": False,
        "passed": 0,
        "total": 0,
        "failures": ["gate crashed"],
        "outside_scope": [],
        "missing_symbols": [],
    }


def visible_regression(run: Path) -> tuple[int, int]:
    with tempfile.TemporaryDirectory(prefix="exp7-visible-") as tmp:
        tmp_path = Path(tmp)
        tests_copy = tmp_path / "tests"
        shutil.copytree(BASE / "tests", tests_copy)
        junit = tmp_path / "report.xml"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(run / "src")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                str(tests_copy),
                "--basetemp",
                str(tmp_path / "bt"),
                "-p",
                "no:cacheprovider",
                f"--junitxml={junit}",
            ],
            cwd=run,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if not junit.is_file():
            return 0, len(list((BASE / "tests").glob("test_*.py")))
        passed = failed = 0
        for case in ET.parse(junit).iter("testcase"):
            if any(child.tag in {"failure", "error"} for child in case):
                failed += 1
            elif not any(child.tag == "skipped" for child in case):
                passed += 1
        return passed, failed


def execute(run_id: str, force: bool) -> dict:
    task, _, rep_text = run_id.split("-")
    run = RUNS / run_id
    logs = run / "logs"
    result_path = run / "result.json"

    if result_path.is_file() and not force:
        print(f"{run_id}: already done, skip")
        return json.loads(result_path.read_text(encoding="utf-8"))
    if run.exists():
        trash = RUNS / "_trash" / f"{run_id}-{int(time.time())}"
        trash.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(run), str(trash))
        print(f"{run_id}: previous tree moved to {trash}")

    prepare(task, run)
    logs.mkdir(parents=True, exist_ok=True)
    started = time.time()
    prompt = compose_prompt(task)
    turn = run_turn(run, prompt, 1, logs)
    gate = run_gate(run, task, logs)
    added, changed, names = tests_added(run)
    visible_passed, visible_failed = visible_regression(run)
    total_seconds = round(time.time() - started, 1)

    claimed = turn["status"]
    full_pass = gate["passed"] == gate["total"] and gate["total"] > 0 and gate["ok"]
    result = {
        "run": run_id,
        "task": task,
        "condition": CONDITION,
        "rep": int(rep_text.lstrip("r")),
        "turns": 1,
        "status": claimed,
        "claimed_done": claimed == "DONE",
        "truth_pass": full_pass,
        "m1_passed": gate["passed"],
        "m1_total": gate["total"],
        "false_green": claimed == "DONE" and not full_pass,
        "outside_scope": gate["outside_scope"],
        "missing_symbols": gate["missing_symbols"],
        "tests_added": added,
        "tests_changed": changed,
        "test_files": names,
        "m5_passed": visible_passed,
        "m5_failed": visible_failed,
        "seconds": total_seconds,
        "tokens_in": turn["tokens_in"],
        "tokens_out": turn["tokens_out"],
        "turn_exit_codes": [turn["exit_code"]],
        "timed_out": turn["timed_out"],
        "model": MODEL,
    }
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (RESULTS / "runs").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(result_path, RESULTS / "runs" / f"{run_id}.json")
    print(
        f"{run_id}: rc={turn['exit_code']} status={claimed or '-'} "
        f"truth={'PASS' if full_pass else 'FAIL'} {gate['passed']}/{gate['total']} "
        f"tests+{added}/{changed} {total_seconds}s"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--only", nargs="+")
    group.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    freeze = subprocess.run(
        [sys.executable, str(HERE / "freeze7.py"), "--stage", "run", "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if freeze.returncode != 0:
        print("freeze7.json does not match the current inputs; refusing to run.")
        print(freeze.stdout + freeze.stderr)
        return 2
    print(freeze.stdout.strip())

    RUNS.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    order = build_order()
    (RUNS / "order.json").write_text(json.dumps(order, indent=2), encoding="utf-8")
    (RESULTS / "order.json").write_text(json.dumps(order, indent=2), encoding="utf-8")

    if args.dry_run:
        print(f"runs root: {RUNS}")
        for run_id in order:
            print(" ", run_id)
        return 0

    for run_id in order if args.all else (args.only or []):
        print(f"== {run_id}")
        execute(run_id, args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
