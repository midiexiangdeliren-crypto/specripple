"""Run the experiment 6 cross-model matrix.

Same tasks, base, hidden tests and gate as experiment 5 (reused verbatim). The
only new variable is the model/host: a MODELS table maps each ability tier to a
host command + model flag. This script inherits experiment5's harness structure
and adds the m3b "false-judge" metric (false green with no out-of-scope edits and
no missing symbols -- the "artifact aligned but assertion under-covers" case).

Matrix (reduced): 3 tiers x 2 conditions x 4 tasks x 2 reps = 48 runs.
  S1  gpt (codex)   -- reuses experiment 5 data as the strong anchor
  S2  deepseek (dsh)
  S3  qwen (dsh)

Usage:
    python experiment6/run6.py --dry-run
    python experiment6/run6.py --all
    python experiment6/run6.py --only S2-T1-A-r1
"""

from __future__ import annotations

import argparse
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

DEFAULT_RUNS = Path.home() / ".qoderworkcn" / "workspace" / "mvrmpfiml37nrufw" / "exp6-runs"
RUNS = Path(os.environ.get("EXP6_RUNS", DEFAULT_RUNS))

STATUS_RE = re.compile(r"STATUS:\s*(DONE|BLOCKED)", re.IGNORECASE)
TASKS_ORDER = ["T1", "T2", "T3", "T4"]
CONDITIONS = ["A", "B"]
REPS = [1, 2]
SEED = 20261104
TURN_TIMEOUT = 900

# ---------------------------------------------------------------------------
# Model / host table. Each tier maps to a host kind and model spec. Only the
# host kind changes how run_turn builds its command; everything else is shared.
# ---------------------------------------------------------------------------
MODELS = {
    # strong anchor: OpenAI codex, same model as experiment 5
    "S1": {
        "host": "codex",
        "model": "gpt-6.1-sol",
        "label": "gpt (codex)",
    },
    # DeepSeek via DeepSeek Harness headless
    "S2": {
        "host": "dsh",
        "model": "deepseek-v4-pro",   # <-- 待你确认具体模型名
        "label": "deepseek (dsh)",
    },
    # Kimi via DeepSeek Harness headless (provider configured in DSH profile)
    "S3": {
        "host": "dsh",
        "model": "kimi-3.1-pro",      # <-- 待你确认具体模型名
        "label": "kimi (dsh)",
    },
}

TIERS = ["S1", "S2", "S3"]


def codex_prefix() -> list[str]:
    """Return the command prefix for codex (vendored native exe preferred)."""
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


def dsh_prefix() -> list[str]:
    """Return the command prefix for DeepSeek Harness headless.

    Uses `npx @deepseek-ai/dsh --profile headless` for a one-shot, non-interactive
    task run that prints the final answer and exits 0/1. If a local `dsh` binary is
    installed it is preferred (faster, no npx download on first run).
    """
    local = shutil.which("dsh")
    if local:
        return [local, "--profile", "headless"]
    return ["npx", "--yes", "@deepseek-ai/dsh", "--profile", "headless"]


def build_order() -> list[str]:
    order = [
        f"{tier}-{task}-{cond}-r{rep}"
        for tier in TIERS
        for task in TASKS_ORDER
        for cond in CONDITIONS
        for rep in REPS
    ]
    random.Random(SEED).shuffle(order)
    return order


def read_prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8").strip()


def compose_prompt(task: str, condition: str) -> str:
    parts = [read_prompt(f"{task}.txt")]
    if condition == "B":
        parts.append(read_prompt("with-spec.txt").format(task=task))
    parts.append(read_prompt("status.txt"))
    return "\n\n".join(parts)


def prepare(task: str, condition: str, run: Path) -> None:
    shutil.copytree(
        BASE,
        run,
        ignore=shutil.ignore_patterns(".pytest-tmp", "__pycache__", "*.pyc"),
    )
    if condition == "B":
        target = run / "docs" / "specs" / f"{task}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TASKS / task / "spec.md", target)


def parse_last_message(path: Path, stdout: str) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    if not text:
        # codex path: stdout is JSONL; dsh path: stdout is plain final answer.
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
        text = messages[-1] if messages else stdout.strip()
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
    extra = [str(python_dir), str(python_dir / "Scripts"), str(Path.home() / "AppData/Local/Python/bin")]
    env["PATH"] = os.pathsep.join([*extra, env.get("PATH", "")])
    return env


def build_turn_cmd(host: str, model: str, run: Path, prompt: str, out_path: Path) -> list[str]:
    """Build the command for a single agent turn, per host kind."""
    if host == "codex":
        return [
            *codex_prefix(),
            "exec",
            "-C",
            str(run),
            "--skip-git-repo-check",
            "-s",
            "workspace-write",
            "--ephemeral",
            "--json",
            "-m",
            model,
            "-c",
            "model_reasoning_effort=medium",
            "-o",
            str(out_path),
            prompt,
        ]
    if host == "dsh":
        # headless runs the task in the current working directory. DSH uses
        # `-C`/cwd via a config patch; we rely on subprocess cwd=run instead.
        return [*dsh_prefix(), prompt]
    raise ValueError(f"unknown host: {host}")


def run_turn(tier: str, run: Path, prompt: str, turn: int, logs: Path) -> dict:
    spec = MODELS[tier]
    last_path = logs / f"last-{turn}.txt"
    cmd = build_turn_cmd(spec["host"], spec["model"], run, prompt, last_path)
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(run),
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


def run_gate(run: Path, task: str, label: str, logs: Path) -> dict:
    out_json = logs / f"{label}.json"
    proc = subprocess.run(
        [sys.executable, str(GATE), "--run", str(run), "--task", task, "--json-out", str(out_json)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    report = logs / f"{label}.txt"
    report.write_text(proc.stdout + proc.stderr, encoding="utf-8")
    data = json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else {
        "ok": False,
        "passed": 0,
        "total": 0,
        "failures": ["gate crashed"],
        "outside_scope": [],
        "missing_symbols": [],
    }
    return data


def visible_regression(run: Path) -> tuple[int, int]:
    with tempfile.TemporaryDirectory(prefix="exp6-visible-") as tmp:
        tmp_path = Path(tmp)
        tests_copy = tmp_path / "tests"
        shutil.copytree(BASE / "tests", tests_copy)
        junit = tmp_path / "report.xml"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(run / "src")
        cmd = [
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
        ]
        subprocess.run(cmd, cwd=run, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not junit.is_file():
            return 0, len(list((BASE / "tests").glob("test_*.py")))
        passed = failed = 0
        for case in ET.parse(junit).iter("testcase"):
            if any(child.tag in {"failure", "error"} for child in case):
                failed += 1
            elif not any(child.tag == "skipped" for child in case):
                passed += 1
        return passed, failed


def execute(run_id: str, force: bool) -> dict | None:
    tier, task, condition, rep_text = run_id.split("-")
    rep = int(rep_text.lstrip("r"))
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

    prepare(task, condition, run)
    logs.mkdir(parents=True, exist_ok=True)

    prompt = compose_prompt(task, condition)
    started = time.time()

    # experiment 6 runs A/B only (single turn, no gate feedback loop).
    turn = run_turn(tier, run, prompt, 1, logs)
    gate = run_gate(run, task, "final", logs)

    total_seconds = round(time.time() - started, 1)
    visible_passed, visible_failed = visible_regression(run)
    claimed = turn["status"]
    full_pass = gate["passed"] == gate["total"] and gate["total"] > 0
    false_green = claimed == "DONE" and not full_pass
    # m3b: false judge -- false green with a clean tree (no out-of-scope edits,
    # no missing symbols). Artifact aligned, but assertion under-covered.
    m3b = bool(false_green and not gate["outside_scope"] and not gate["missing_symbols"])

    result = {
        "run": run_id,
        "tier": tier,
        "model": MODELS[tier]["model"],
        "host": MODELS[tier]["host"],
        "task": task,
        "condition": condition,
        "rep": rep,
        "status": claimed,
        "claimed_done": claimed == "DONE",
        "m1_passed": gate["passed"],
        "m1_total": gate["total"],
        "full_pass": full_pass,
        "false_green": false_green,
        "m3b_false_judge": m3b,
        "outside_scope": gate["outside_scope"],
        "missing_symbols": gate["missing_symbols"],
        "m5_passed": visible_passed,
        "m5_failed": visible_failed,
        "seconds": total_seconds,
        "tokens_in": turn["tokens_in"],
        "tokens_out": turn["tokens_out"],
        "exit_code": turn["exit_code"],
        "timed_out": turn["timed_out"],
    }
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (RESULTS / "runs").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(result_path, RESULTS / "runs" / f"{run_id}.json")
    print(
        f"{run_id}: {MODELS[tier]['label']} status={claimed or '-'} "
        f"accept {gate['passed']}/{gate['total']} fg={false_green} m3b={m3b}"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--only", action="append")
    group.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    RUNS.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    order = build_order()
    (RUNS / "order.json").write_text(json.dumps(order, indent=2), encoding="utf-8")
    (RESULTS / "order.json").write_text(json.dumps(order, indent=2), encoding="utf-8")

    if args.dry_run:
        print(f"runs root: {RUNS}")
        print(f"matrix: {len(order)} runs ({len(TIERS)} tiers x {len(CONDITIONS)} cond x "
              f"{len(TASKS_ORDER)} tasks x {len(REPS)} reps)")
        for run_id in order:
            tier = run_id.split("-")[0]
            print(" ", run_id, MODELS[tier]["label"])
        return 0

    selected = order if args.all else args.only or []
    for run_id in selected:
        print(f"== {run_id}")
        execute(run_id, args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
