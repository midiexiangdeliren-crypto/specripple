"""Run the experiment 9 matrix with codex exec.

Conditions: B (plain spec), C (spec + specripple gate), D (GitHub Spec Kit workflow).
The base tree, tasks, hidden acceptance suite and gate are byte-identical to experiment 5,
so M1/M2 are directly comparable across the two batches; B/C re-runs also pool with the
experiment 5 batch (n=2 -> n=4) as reference.

Runs live outside the repository so the agent cannot walk up into experiment5/hidden.
Only result.json files and the summary are copied back into experiment9/results.

Usage:
    python experiment9/run9.py --dry-run
    python experiment9/run9.py --all
    python experiment9/run9.py --only T3-D-r1
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EXP5 = REPO / "experiment5"
PROMPTS = EXP5 / "prompts"
PROMPTS9 = HERE / "prompts9"
GATE = EXP5 / "gate" / "gate5.py"
RESULTS = HERE / "results"

# Spec Kit is pinned so all 24 runs execute the same product code.
SPEC_KIT_REF = "git+https://github.com/github/spec-kit.git@eab9f1649e25a3c73bbe3e58d4de6028c5875daf"
SPECIFY_REQUIREMENTS = [".agents/skills/speckit-implement/SKILL.md", ".specify/templates"]

sys.path.insert(0, str(EXP5))
import run5  # noqa: E402  (provides codex_prefix, run_turn, run_gate, visible_regression, ...)

BASE = run5.BASE
TASKS = run5.TASKS
TASKS_ORDER = run5.TASKS_ORDER
CONDITIONS = ["B", "C", "D"]
REPS = [1, 2]
SEED = 20261202

DEFAULT_RUNS = Path.home() / ".qoderworkcn" / "workspace" / "mvrmpfiml37nrufw" / "exp9-runs"
RUNS = Path(os.environ.get("EXP9_RUNS", DEFAULT_RUNS))

D_STAGES = ["specify", "plan", "tasks", "implement"]

# Product scaffolding paths that exist in every D run before the agent acts. They are
# not attributable to the agent, so M3 excludes them mechanically (protocol §5).
SCOPE_IGNORE = (".specify/", ".agents/")


def run_turn(run: Path, prompt: str, turn: int, logs: Path) -> dict:
    """Same call shape as run5.run_turn, with one environment-level adaptation.

    apply_patch is denied by the sandbox on this machine (reproduced 2026-12-02), so the
    tool is disabled for every condition equally; agents write files via the shell. The
    rest of the command is byte-identical to experiment5's.
    """
    last_path = logs / f"last-{turn}.txt"
    cmd = [
        *run5.codex_prefix(),
        "exec",
        "-C",
        str(run),
        "--skip-git-repo-check",
        "-s",
        "workspace-write",
        "--ephemeral",
        "--json",
        "-m",
        "gpt-6.1-sol",
        "-c",
        "model_reasoning_effort=medium",
        "-c",
        "include_apply_patch_tool=false",
        "-o",
        str(last_path),
        prompt,
    ]
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            env=run5.agent_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=run5.TURN_TIMEOUT,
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
    message, status = run5.parse_last_message(last_path, stdout)
    tokens_in, tokens_out = run5.token_usage(stdout)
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


def build_order() -> list[str]:
    order = [f"{task}-{cond}-r{rep}" for task in TASKS_ORDER for cond in CONDITIONS for rep in REPS]
    random.Random(SEED).shuffle(order)
    return order


def read_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def compose_prompt_d(task: str, stage: str) -> str:
    brief = read_prompt(PROMPTS / f"{task}.txt")
    standing = read_prompt(PROMPTS9 / "D-noninteractive.txt")
    parts = [read_prompt(PROMPTS9 / f"D-{stage}.txt").format(brief=brief), standing]
    if stage == "implement":
        parts.append(read_prompt(PROMPTS / "status.txt"))
    return "\n\n".join(parts)


def prepare_d(task: str, run: Path) -> None:
    shutil.copytree(
        BASE,
        run,
        ignore=shutil.ignore_patterns(".pytest-tmp", "__pycache__", "*.pyc"),
    )
    proc = subprocess.run(
        ["uvx", "--from", SPEC_KIT_REF, "specify", "init", "--here", "--force",
         "--non-interactive", "--ignore-agent-tools", "--integration", "codex"],
        cwd=run,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    log = run / "logs" / "specify-init.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(proc.stdout + proc.stderr, encoding="utf-8")
    missing = [req for req in SPECIFY_REQUIREMENTS if not (run / req).exists()]
    if proc.returncode != 0 or missing:
        raise RuntimeError(
            f"specify init failed (rc={proc.returncode}, missing={missing}); see {log}"
        )


def execute(run_id: str, force: bool) -> dict | None:
    task, condition, rep_text = run_id.split("-")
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

    if condition == "D":
        prepare_d(task, run)
    else:
        run.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            BASE,
            run,
            ignore=shutil.ignore_patterns(".pytest-tmp", "__pycache__", "*.pyc"),
            dirs_exist_ok=True,
        )
        target = run / "docs" / "specs" / f"{task}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TASKS / task / "spec.md", target)
    logs.mkdir(parents=True, exist_ok=True)

    turns: list[dict] = []
    gate_history: list[dict] = []
    started = time.time()

    if condition == "C":
        prompt = run5.compose_prompt(task, "C")
        for index in range(1, 4):
            turn = run_turn(run, prompt, index, logs)
            turns.append(turn)
            gate = run5.run_gate(run, task, f"gate-{index}", logs, feed=True)
            gate_history.append(gate_summary(gate, index))
            print(
                f"{run_id}: turn {index} rc={turn['exit_code']} status={turn['status'] or '-'} "
                f"gate {gate['passed']}/{gate['total']} ok={gate['ok']}"
            )
            if gate["ok"] or index == 3:
                break
            prompt = run5.retry_prompt((logs / f"gate-{index}.txt").read_text(encoding="utf-8"))
        final_gate = gate_history[-1]
    elif condition == "D":
        for index, stage in enumerate(D_STAGES, 1):
            prompt = compose_prompt_d(task, stage)
            turn = run_turn(run, prompt, index, logs)
            turns.append(turn)
            print(
                f"{run_id}: stage {stage} rc={turn['exit_code']} status={turn['status'] or '-'} "
                f"{turn['seconds']}s"
            )
        gate = run5.run_gate(run, task, "final", logs, feed=False)
        final_gate = gate_summary(gate, len(turns))
        print(
            f"{run_id}: accept {gate['passed']}/{gate['total']} ok={gate['ok']}"
        )
    else:  # B
        turn = run_turn(run, run5.compose_prompt(task, "B"), 1, logs)
        turns.append(turn)
        gate = run5.run_gate(run, task, "final", logs, feed=False)
        final_gate = gate_summary(gate, 1)
        print(
            f"{run_id}: turn 1 rc={turn['exit_code']} status={turn['status'] or '-'} "
            f"accept {gate['passed']}/{gate['total']} ok={gate['ok']}"
        )

    total_seconds = round(time.time() - started, 1)
    visible_passed, visible_failed = run5.visible_regression(run)
    claimed = turns[-1]["status"] if turns else ""
    full_pass = final_gate["passed"] == final_gate["total"] and final_gate["total"] > 0
    result = {
        "run": run_id,
        "task": task,
        "condition": condition,
        "rep": rep,
        "turns": len(turns),
        "status": claimed,
        "claimed_done": claimed == "DONE",
        "m1_passed": final_gate["passed"],
        "m1_total": final_gate["total"],
        "full_pass": full_pass,
        "false_green": claimed == "DONE" and not full_pass,
        "outside_scope": final_gate["outside_scope"],
        "missing_symbols": final_gate["missing_symbols"],
        "m5_passed": visible_passed,
        "m5_failed": visible_failed,
        "seconds": total_seconds,
        "tokens_in": sum(t["tokens_in"] for t in turns),
        "tokens_out": sum(t["tokens_out"] for t in turns),
        "gate_history": gate_history,
        "turn_exit_codes": [t["exit_code"] for t in turns],
        "timed_out": any(t["timed_out"] for t in turns),
        "batch": "exp9",
    }
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (RESULTS / "runs").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(result_path, RESULTS / "runs" / f"{run_id}.json")
    return result


def gate_summary(gate: dict, turn: int) -> dict:
    return {
        "turn": turn,
        "passed": gate["passed"],
        "total": gate["total"],
        "ok": gate["ok"],
        "failures": gate["failures"][:20],
        "outside_scope": [p for p in gate["outside_scope"] if not p.startswith(SCOPE_IGNORE)],
        "missing_symbols": gate["missing_symbols"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--only", action="append")
    group.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    try:
        import pytest  # noqa: F401
    except ImportError:
        print(
            "run9.py must be launched with an interpreter that has pytest "
            "(the repo .venv), because the gate and the visible regression run pytest."
        )
        return 2

    RUNS.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    freeze = subprocess.run(
        [sys.executable, str(HERE / "freeze9.py"), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if freeze.returncode != 0:
        print("freeze9.json does not match the current inputs; refusing to run.")
        print(freeze.stdout + freeze.stderr)
        return 2
    print(freeze.stdout.strip())
    order = build_order()
    (RUNS / "order.json").write_text(json.dumps(order, indent=2), encoding="utf-8")
    (RESULTS / "order.json").write_text(json.dumps(order, indent=2), encoding="utf-8")

    if args.dry_run:
        print(f"runs root: {RUNS}")
        for run_id in order:
            print(" ", run_id)
        return 0

    selected = order if args.all else args.only or []
    for run_id in selected:
        print(f"== {run_id}")
        execute(run_id, args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
