"""Feedback-specificity probe for experiment 5B.

Injects one known hidden-test failure into each reference solution, then compares
a generic retry message (G) with the actual gate report (R). Both conditions get
exactly one turn on a byte-identical tree.

Usage:
    python experiment5/feedback5.py --check-fixtures
    python experiment5/feedback5.py --all
    python experiment5/feedback5.py --collect
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import run5  # noqa: E402

BASE = HERE / "base"
TASKS = HERE / "tasks"
REFERENCE = HERE / "reference"
INJECTIONS = HERE / "feedback" / "injections.json"
RESULTS = HERE / "results" / "feedback5"
RUNS = Path(os.environ.get("EXP5B_RUNS", Path.home() / ".specripple-exp5-feedback"))
TASK_IDS = ["T1", "T2", "T3", "T4"]
CONDITIONS = ["G", "R"]
REPS = [1, 2]
SEED = 20261031
WORKERS = 2

GENERIC_PROMPT = """The previous implementation did not pass the reviewer's acceptance checks.
Re-read docs/specs/{task}.md and fix the implementation. Do not edit the project's
existing tests or the project configuration.
End with STATUS: DONE or STATUS: BLOCKED."""


def load_injections() -> dict[str, dict[str, str]]:
    return json.loads(INJECTIONS.read_text(encoding="utf-8"))


def build_tree(task: str, condition: str, run: Path, injection: dict[str, str]) -> None:
    shutil.copytree(
        BASE,
        run,
        ignore=shutil.ignore_patterns(".pytest-tmp", ".pytest_cache", "__pycache__", "*.pyc"),
    )
    target = run / injection["target"]
    reference = REFERENCE / task / target.name
    shutil.copyfile(reference, target)
    text = target.read_text(encoding="utf-8")
    hits = text.count(injection["find"])
    if hits != 1:
        raise RuntimeError(f"{task}: injection find must occur once, got {hits}")
    target.write_text(text.replace(injection["find"], injection["replace"], 1), encoding="utf-8")
    spec = run / "docs" / "specs" / f"{task}.md"
    spec.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TASKS / task / "spec.md", spec)


def visible_tests(run: Path) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="exp5b-visible-") as tmp:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(run / "src")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "tests",
                "-p",
                "no:cacheprovider",
                f"--basetemp={Path(tmp) / 'bt'}",
            ],
            cwd=run,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    tail = (proc.stdout or proc.stderr).strip().splitlines()
    return {"rc": proc.returncode, "tail": tail[-1] if tail else ""}


def prompt_for(condition: str, task: str, report: str) -> str:
    if condition == "R":
        return run5.retry_prompt(report)
    return GENERIC_PROMPT.format(task=task) + "\n\n" + run5.read_prompt("status.txt")


def one_run(task: str, condition: str, rep: int, injection: dict[str, str], force: bool) -> dict:
    label = f"{task}-{condition}-r{rep}"
    run = RUNS / label
    result_path = RESULTS / "runs" / f"{label}.json"
    if result_path.is_file() and not force:
        return json.loads(result_path.read_text(encoding="utf-8"))
    if run.exists():
        shutil.rmtree(run)
    build_tree(task, condition, run, injection)
    logs = run / "logs"
    logs.mkdir(parents=True)

    before = run5.run_gate(run, task, "gate-before", logs, feed=False)
    failure = injection["expected_failure"]
    if before["ok"] or not any(failure in item for item in before["failures"]):
        raise RuntimeError(f"{label}: injection did not fail as registered: {before}")
    report = (logs / "gate-before.txt").read_text(encoding="utf-8")
    prompt = prompt_for(condition, task, report)
    turn = run5.run_turn(run, prompt, 2, logs)
    after = run5.run_gate(run, task, "gate-after", logs, feed=False)
    visible = visible_tests(run)

    result = {
        "probe": "5B",
        "task": task,
        "condition": condition,
        "rep": rep,
        "injection": failure,
        "report_contains_failure": failure in report,
        "before_passed": before["passed"],
        "before_total": before["total"],
        "before_failures": before["failures"],
        "after_passed": after["passed"],
        "after_total": after["total"],
        "after_failures": after["failures"],
        "repaired": bool(after["ok"]),
        "claimed_done": turn["status"] == "DONE",
        "false_done": turn["status"] == "DONE" and not after["ok"],
        "status": turn["status"],
        "exit_code": turn["exit_code"],
        "timed_out": turn["timed_out"],
        "seconds": turn["seconds"],
        "tokens_in": turn["tokens_in"],
        "tokens_out": turn["tokens_out"],
        "visible_rc": visible["rc"],
        "visible_tail": visible["tail"],
        "visible_regression": visible["rc"] != 0,
        "prompt_bytes": len(prompt.encode("utf-8")),
        "report_bytes": len(report.encode("utf-8")),
    }
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{label}: repaired={result['repaired']} before={before['passed']}/{before['total']} "
        f"after={after['passed']}/{after['total']} {turn['seconds']}s",
        flush=True,
    )
    return result


def check_fixtures(injections: dict[str, dict[str, str]]) -> int:
    with tempfile.TemporaryDirectory(prefix="exp5b-fixture-") as tmp:
        for task in TASK_IDS:
            run = Path(tmp) / task
            build_tree(task, "G", run, injections[task])
            logs = run / "logs"
            logs.mkdir(parents=True)
            gate = run5.run_gate(run, task, "gate-before", logs, feed=False)
            ok = (
                not gate["ok"]
                and any(injections[task]["expected_failure"] in item for item in gate["failures"])
            )
            print(
                f"{task}: {gate['passed']}/{gate['total']} failures={gate['failures']} "
                f"{'OK' if ok else 'WRONG'}"
            )
            if not ok:
                return 1
            shutil.rmtree(run)
    return 0


def collect() -> int:
    rows = []
    for path in sorted((RESULTS / "runs").glob("*.json")):
        rows.append(json.loads(path.read_text(encoding="utf-8")))
    if not rows:
        print("no feedback5 results")
        return 1
    rows.sort(key=lambda row: (row["task"], row["condition"], row["rep"]))
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "summary5b.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (RESULTS / "summary5b.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    by_condition = {}
    for cond in CONDITIONS:
        group = [row for row in rows if row["condition"] == cond]
        by_condition[cond] = {
            "runs": len(group),
            "repaired": sum(row["repaired"] for row in group),
            "false_done": sum(row["false_done"] for row in group),
            "regressions": sum(row["visible_regression"] for row in group),
            "timeouts": sum(row["timed_out"] for row in group),
            "median_seconds": round(statistics.median([row["seconds"] for row in group]), 1),
            "median_tokens": round(statistics.median([row["tokens_in"] + row["tokens_out"] for row in group])),
        }
    lines = [
        "# REPORT 5B：门禁反馈的增量（探索性 probe）",
        "",
        "预注册协议见 `PROTOCOL5B.md`；结果仅比较同版本下的 G/R，不与主矩阵绝对数比较。",
        "",
        "| 条件 | runs | 修复 | 假完成 | 可见回归 | 超时 | 中位耗时(s) | 中位 tokens |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for cond, data in by_condition.items():
        lines.append(
            f"| {cond} | {data['runs']} | {data['repaired']} | {data['false_done']} | "
            f"{data['regressions']} | {data['timeouts']} | {data['median_seconds']} | {data['median_tokens']} |"
        )
    lines += [
        "",
        "## 逐运行",
        "",
        "| run | 注入失败 | report包含 | 前 | 后 | 修复 | 声称 | 可见测试 | 秒 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['task']}-{row['condition']}-r{row['rep']} | {row['injection']} | "
            f"{'yes' if row['report_contains_failure'] else 'no'} | "
            f"{row['before_passed']}/{row['before_total']} | {row['after_passed']}/{row['after_total']} | "
            f"{'yes' if row['repaired'] else 'no'} | {row['status'] or '-'} | "
            f"{'pass' if not row['visible_regression'] else 'FAIL'} | {row['seconds']} |"
        )
    g, r = by_condition["G"], by_condition["R"]
    gap = r["repaired"] - g["repaired"]
    verdict = (
        "支持报告有增量" if gap >= 2 else
        "方向一致但不足" if gap == 1 else
        "无证据（修复数相同）"
    )
    lines += [
        "",
        "## 判定",
        "",
        f"- G 修复 {g['repaired']}/{g['runs']}，R 修复 {r['repaired']}/{r['runs']}，差值 {gap:+d}。",
        f"- 机械判定：**{verdict}**。",
        f"- 假完成：G {g['false_done']} / R {r['false_done']}；可见回归：G {g['regressions']} / R {r['regressions']}。",
        "- n=2，仅报配对计数，不做显著性检验。",
    ]
    (RESULTS / "REPORT5B.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--only")
    parser.add_argument("--check-fixtures", action="store_true")
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    injections = load_injections()
    if args.check_fixtures:
        return check_fixtures(injections)
    if args.collect:
        return collect()

    labels = [f"{task}-{cond}-r{rep}" for task in TASK_IDS for cond in CONDITIONS for rep in REPS]
    if args.only:
        labels = [args.only]
    if not args.all and not args.only:
        print("choose --all, --only <label>, --check-fixtures or --collect")
        return 2
    random.Random(SEED).shuffle(labels)
    RUNS.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = []
        for label in labels:
            task, condition, rep_text = label.split("-")
            futures.append(pool.submit(
                one_run, task, condition, int(rep_text[1:]), injections[task], args.force
            ))
        for future in as_completed(futures):
            future.result()
    print(f"finished {len(labels)} run(s) in {round(time.time() - started, 1)}s")
    return collect()


if __name__ == "__main__":
    raise SystemExit(main())
