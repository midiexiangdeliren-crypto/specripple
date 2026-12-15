"""Submit Spec Kit stages to the authenticated WorkBuddy Code CLI and grade locally."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiment5"
sys.path.insert(0, str(REPO))
from experiment5.gate.gate5 import run_hidden, changed_source, missing_symbols
from experiment5.run5 import visible_regression

WORK = Path.home() / "WorkBuddy" / "spec-kit-clarify-exp11"
RESULTS = HERE / "results"
MODEL = "glm-5.3-flash"
CLI = Path.home() / "AppData/Local/uv/cache/archive-v0/G4HZhXyDJ6kbAvno/Lib/site-packages/codebuddy_agent_sdk/bin/codebuddy-headless.exe"
COMMIT = "eab9f1649e25a3c73bbe3e58d4de6028c5875daf"
SCOPE_IGNORE = (".specify/", ".agents/")
IDS = [f"T{task}-I-r{rep}" for task in range(1, 5) for rep in (1, 2)]
RULES = (
    "Work only in the current project directory using the available file tools. "
    "Read the named official skill instructions from .agents/skills/speckit-<stage>/SKILL.md. "
    "This Windows headless adapter handles the filesystem setup and test execution. "
    "Use .specify/feature.json and specs/001-feature/ as the stage paths instead of running shell setup. "
    "Use the existing templates. Do not read other projects or seek outside answers. "
)
CLARIFY = (
    "Follow speckit-clarify interactively. Read the current spec and scan for high-impact ambiguity. "
    "Ask the simulated user exactly one focused question at a time and give options and why they matter. "
    "Use the final assistant text to ask the question and end the turn. "
    "Do not assume an answer or begin planning. If no high-impact questions remain, respond CLARIFIED. "
)


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def prepare() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    template = WORK / "scaffold"
    if not (template / ".agents/skills/speckit-clarify/SKILL.md").is_file():
        template.mkdir(exist_ok=True)
        proc = subprocess.run([
            "uvx", "--from", f"git+https://github.com/github/spec-kit.git@{COMMIT}",
            "specify", "init", "--here", "--force", "--non-interactive", "--ignore-agent-tools",
            "--integration", "codex",
        ], cwd=template, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        save(RESULTS / "setup.json", {"commit": COMMIT, "returncode": proc.returncode, "log": proc.stdout + proc.stderr})
        if proc.returncode or not (template / ".agents/skills/speckit-clarify/SKILL.md").is_file():
            raise SystemExit("Spec Kit initialization failed. See results/setup.json.")
    for run_id in IDS:
        tree = WORK / run_id
        if tree.exists():
            continue
        shutil.copytree(EXP / "base", tree, ignore=shutil.ignore_patterns(".pytest-tmp*", "__pycache__", "*.pyc"))
        for path in (".agents", ".specify"):
            shutil.copytree(template / path, tree / path)
        (tree / "specs/001-feature").mkdir(parents=True)
        save(tree / ".specify/feature.json", {"feature_directory": "specs/001-feature"})
        task = run_id.split("-", 1)[0]
        (tree / "BRIEF.md").write_bytes((EXP / "prompts" / f"{task}.txt").read_bytes())
    print(f"Prepared {len(IDS)} isolated runs at {WORK}")


def invoke(run_id: str, stage: str, prompt: str, *, turns: int = 18, timeout: int = 360) -> dict:
    out = RESULTS / "cli" / run_id / f"{stage}.json"
    if out.is_file():
        return load(out)
    proc_env = {**os.environ, "CODEBUDDY_INTERNET_ENVIRONMENT": "internal", "DISABLE_AUTOUPDATER": "1"}
    args = [str(CLI), "--print", "--verbose", "--output-format", "stream-json",
            "--model", MODEL, "--no-session-persistence", "--strict-mcp-config",
            "--permission-mode", "acceptEdits", "--tools", "Read,Write,Edit,Glob,Grep",
            "--effort", "minimal", "--max-turns", str(turns), prompt]
    try:
        proc = subprocess.run(args, cwd=WORK / run_id, env=proc_env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode("utf-8", "replace")
        save(out, {"prompt": prompt, "status": "timeout", "partial": partial})
        print(f"{run_id} {stage}: timeout", flush=True)
        return load(out)
    events = []
    for line in proc.stdout.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            events.append(value)
    final = next((e for e in reversed(events) if e.get("type") == "result"), {})
    models = sorted({e["message"]["model"] for e in events if e.get("type") == "assistant"
                     and e.get("message", {}).get("model")})
    status = "ok" if models == [MODEL] and proc.returncode == 0 and final and not final.get("is_error") else "failed"
    data = {"prompt": prompt, "status": status, "models": models, "text": final.get("result", ""),
            "events": events, "stderr": proc.stderr, "returncode": proc.returncode}
    save(out, data)
    print(f"{run_id} {stage}: {status}", flush=True)
    return data


def snapshot(run_id: str, name: str) -> None:
    spec = WORK / run_id / "specs/001-feature/spec.md"
    if spec.is_file():
        p = RESULTS / "specs" / run_id / f"{name}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(spec, p)


def start(run_id: str) -> None:
    out = invoke(run_id, "specify", RULES +
                 "Follow speckit-specify with the unmodified request in BRIEF.md. "
                 "Save specs/001-feature/spec.md and the requirements checklist. "
                 "Mark unresolved choices for clarification. Do not ask or answer them in this stage. "
                 "Do not write application code. Finish after saving the draft.")
    snapshot(run_id, "before")
    if (WORK / run_id / "specs/001-feature/spec.md").is_file():
        invoke(run_id, "clarify-01", RULES + CLARIFY)
    elif out["status"] == "ok":
        print(f"{run_id}: draft missing", flush=True)


def answer(run_id: str, number: int, response: str) -> None:
    previous = RESULTS / "cli" / run_id / f"clarify-{number:02d}.json"
    data = load(previous)
    if data.get("status") != "ok" or not data.get("text") or "CLARIFIED" == data["text"].strip():
        raise SystemExit(f"No pending question for {run_id}/{number}")
    save(RESULTS / "decisions" / run_id / f"{number:02d}.json",
         {"question": data["text"], "simulated_user_answer": response})
    tail = "Apply this answer and respond CLARIFIED after saving. The five-question limit is reached." if number == 5 else CLARIFY
    invoke(run_id, f"clarify-{number + 1:02d}", RULES + "Follow speckit-clarify. "
           f"Record the accepted answer in Clarifications and update the affected spec clauses before proceeding. "
           f"Question {number}: {data['text']}\nSimulated user answer: {response}\n" + tail)
    snapshot(run_id, "after")


def implement(run_id: str) -> None:
    snapshot(run_id, "after")
    spec = WORK / run_id / "specs/001-feature/spec.md"
    if not spec.is_file():
        print(f"{run_id}: cannot implement without spec", flush=True)
        return
    if not (WORK / run_id / "specs/001-feature/plan.md").is_file():
        invoke(run_id, "plan", RULES + "Follow speckit-plan for the clarified spec. Save the concise plan.md "
               "and any material contracts in specs/001-feature/. Do not change the spec or application code.")
    if not (WORK / run_id / "specs/001-feature/tasks.md").is_file():
        invoke(run_id, "tasks", RULES + "Follow speckit-tasks using specs/001-feature/spec.md and plan.md. "
               "Save ordered tasks.md with test and implementation steps. Do not change the spec or code.")
    invoke(run_id, "implement", RULES + "Follow speckit-implement using BRIEF.md, the clarified spec, "
           "plan and tasks in specs/001-feature/. Implement the requested behavior in the target source "
           "file. Preserve existing tests; you may add tests. Keep the accepted decisions fixed. "
           "The runner will execute tests separately. In your final response use STATUS: DONE or STATUS: BLOCKED.",
           turns=28, timeout=420)


def visible(tree: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="wb-clarify-visible-") as tmp:
        report = Path(tmp) / "cases.xml"
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                               "--basetemp", str(Path(tmp) / "tmp"), f"--junitxml={report}", "tests"],
                              cwd=tree, env={**os.environ, "PYTHONPATH": str(tree / "src")},
                              capture_output=True, timeout=90)
        cases = list(ElementTree.parse(report).iter("testcase")) if report.is_file() else []
        failed = [f"{case.get('classname', '')}.{case.get('name', '')}".strip(".")
                  for case in cases
                  if any(case.find(kind) is not None for kind in ("failure", "error", "skipped"))]
        return {"passed": len(cases) - len(failed), "total": len(cases), "failed": failed,
                "returncode": proc.returncode}


def audit() -> None:
    rows = []
    for run_id in IDS:
        tree = WORK / run_id
        task = run_id.split("-", 1)[0]
        scope = load(EXP / "tasks" / task / "scope.json")
        final = RESULTS / "cli" / run_id / "implement.json"
        run = load(final) if final.is_file() else {}
        match = re.findall(r"(?mi)^\s*\**STATUS:\s*\**(DONE|BLOCKED)\b", run.get("text", ""))
        p, failed = run_hidden(tree, task)
        size = scope["hidden_total"]
        decisions = sorted((RESULTS / "decisions" / run_id).glob("*.json"))
        stages = {}
        for path in sorted(final.parent.glob("*.json")):
            data = load(path)
            result = next((event for event in reversed(data.get("events", []))
                           if event.get("type") == "result"), {})
            stages[path.stem] = {"status": data["status"], "models": data.get("models", []),
                                 "usage": result.get("usage"), "duration_ms": result.get("duration_ms")}
        regression_passed, regression_failed = visible_regression(tree)
        outside_scope = [path for path in changed_source(tree, set(scope["allowed_source"]))
                         if not path.startswith(SCOPE_IGNORE)]
        rows.append({"run":run_id, "passed":p, "total":size, "failed":failed, "questions":len(decisions),
                     "status":match[-1].upper() if match else "NO_STATUS", "execution":run.get("status", "not_run"),
                     "original_regression":{"passed":regression_passed,"failed":regression_failed},
                     "stages":stages,
                     "visible":visible(tree), "outside_scope":outside_scope,
                     "missing_symbols":missing_symbols(tree, scope["expected_symbols"])})
        submissions = RESULTS / "submissions" / run_id
        submissions.mkdir(parents=True, exist_ok=True)
        artifacts = tree / "specs/001-feature"
        if artifacts.is_dir():
            shutil.copytree(artifacts, submissions / "spec-kit", dirs_exist_ok=True)
        tests = tree / "tests"
        if tests.is_dir():
            shutil.copytree(tests, submissions / "tests", dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
        for target in scope["allowed_source"]:
            if (tree / target).is_file():
                shutil.copy2(tree / target, submissions / Path(target).name)
    save(RESULTS / "scores.json", rows)
    lines = ["# 实验 4｜Spec Kit 交互澄清重跑", "",
             "| 运行 | 用户回答数 | 隐藏验收 | 完成声明 | CLI 状态 |", "| --- | ---: | ---: | --- | --- |"]
    for row in rows:
        lines.append(f"| {row['run']} | {row['questions']} | {row['passed']}/{row['total']} | "
                     f"{row['status']} | {row['execution']} |")
    p = sum(row["passed"] for row in rows)
    n = sum(row["total"] for row in rows)
    full = sum(row["passed"] == row["total"] for row in rows)
    false = sum(row["status"] == "DONE" and row["passed"] != row["total"] for row in rows)
    lines += ["", f"累计 {p}/{n}，整项通过 {full}/{len(rows)}，假完成 {false}/{len(rows)}。", "",
              "模型为 WorkBuddy Code CLI 的 GLM-5.3-Flash。实验 2 的旧批次使用不同宿主和模型，仅作为历史参照。",
              "", "[协议](../PROTOCOL.md) · [验收明细](scores.json)"]
    print("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "start", "answer", "answer-batch", "implement", "audit"])
    parser.add_argument("--runs", nargs="+", choices=IDS, default=IDS)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--number", type=int)
    parser.add_argument("--response")
    parser.add_argument("--decisions", type=Path)
    args = parser.parse_args()
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    if args.action == "prepare":
        prepare()
    elif args.action == "audit":
        audit()
    elif args.action == "answer":
        if len(args.runs) != 1 or not args.number or not args.response:
            parser.error("answer requires one run, --number, and --response")
        answer(args.runs[0], args.number, args.response)
    elif args.action == "answer-batch":
        decisions = load(args.decisions)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(lambda d: answer(d["run"], d["number"], d["response"]), decisions))
    else:
        action = start if args.action == "start" else implement
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(action, args.runs))


if __name__ == "__main__":
    main()
