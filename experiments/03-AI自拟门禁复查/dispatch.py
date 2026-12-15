"""Delegate test authoring and repairs to the WorkBuddy Code command line."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import time

from evaluate import RESULTS, WORK, read_json, write_json

MODELS = ("glm-5.3-flash", "deepseek-v4.1-flash")
WORKBUDDY_NODE = Path.home() / ".workbuddy/binaries/node/versions/22.23.4-6/node.exe"
WORKBUDDY_CLI = (
    Path(os.environ["LOCALAPPDATA"])
    / "Programs/WorkBuddy/versions/5.12.3/resources/app.asar.unpacked/cli/bin/codebuddy"
)


def invoke(binary: list[str], model: str, cwd: Path, prompt: str, label: str,
           timeout: int = 360, turns: int = 12, effort: str | None = None) -> int:
    log = RESULTS / "cli" / f"{label}.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    options = [
        "--print", "--verbose", "--output-format", "stream-json",
        "--model", model, "--no-session-persistence", "--strict-mcp-config",
        "--permission-mode", "acceptEdits", "--tools", "Read,Write,Edit,Glob,Grep",
        "--max-turns", str(turns),
    ]
    if effort:
        options += ["--effort", effort]
    options.append(prompt)
    env = {**os.environ, "DISABLE_AUTOUPDATER": "1",
           "CODEBUDDY_FORCE_LITE_WB_BUNDLE": "1", "CODEBUDDY_INTERNET_ENVIRONMENT": "internal"}
    try:
        run = subprocess.run(binary + options, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                             text=True, encoding="utf-8", errors="replace",
                             capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        write_json(log, {"requested_model": model, "seconds": time.monotonic() - started,
                         "status": "timeout"})
        return 1
    events = []
    other = []
    for line in run.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            other.append(line)
    results = [event for event in events if isinstance(event, dict) and event.get("type") == "result"]
    responses = [event.get("message", {}).get("model") or event.get("providerData", {}).get("model")
                 for event in events if isinstance(event, dict) and
                 (event.get("type") == "assistant" or event.get("role") == "assistant")]
    observed_models = sorted({name for name in responses if name})
    success = (run.returncode == 0 and bool(results) and not results[-1].get("is_error")
               and observed_models == [model])
    write_json(log, {"requested_model": model, "seconds": time.monotonic() - started,
                     "observed_models": observed_models,
                     "return_code": run.returncode, "status": "ok" if success else "failed",
                     "events": events, "other": other, "stderr": run.stderr})
    print(f"{label}: {'completed' if success else 'failed'}", flush=True)
    return 0 if success else 1


def gate_job(record: dict, binary: list[str], model: str) -> int:
    case = record["gate"]
    directory = WORK / "gate-sessions" / case
    directory.mkdir(parents=True, exist_ok=True)
    shutil.copy2(WORK / "author" / f"{case}.md", directory / f"{case}.md")
    output = directory / f"test_{case.lower()}.py"
    if output.is_file():
        return 0
    prompt = (
        f"Read {case}.md. Write {output.name} in this directory as a compact pytest gate "
        "covering the specified behaviors, expected values, boundary cases and failures. "
        "Use the standard library and pytest. Import from the public pricing module. "
        "Use the supplied brief, specification and API contract as evidence. "
        "Only read and write in the current directory. Do not run or modify any application. "
        "Save the file and briefly report completion."
    )
    return invoke(binary, model, directory, prompt, f"author-{case}", turns=8) or int(not output.is_file())


def repair_job(arm: str, record: dict, binary: list[str], model: str) -> int:
    case = record["gate"]
    directory = WORK / arm / case
    if (directory / "STATUS.txt").is_file():
        return 0
    target = record["target"]
    spec = next((directory / "specs").glob("*/spec.md")).relative_to(directory).as_posix()
    prompt = (
        f"Do one brief final review. Read BRIEF.md, {spec}, and {target}. "
        "If present, read FEEDBACK.md for gate results. "
        f"Fix concrete behavioral mismatches with minimal edits to {target}. "
        "Keep all specifications, tests and other source files fixed. "
        "Use file tools within the current directory. Prioritize saving the result. "
        "Write STATUS.txt containing exactly DONE if complete or BLOCKED if unresolved. "
        "Keep the reply to one sentence."
    )
    return invoke(binary, model, directory, prompt, f"{arm}-{case}", effort="minimal") or int(
        not (directory / "STATUS.txt").is_file()
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("probe", "author", "repair"))
    parser.add_argument("--model", choices=MODELS, default=MODELS[0])
    parser.add_argument("--cli", help="Use an explicitly authenticated official WorkBuddy Code CLI")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    binary = [args.cli] if args.cli else [str(WORKBUDDY_NODE), str(WORKBUDDY_CLI)]
    if args.phase == "probe":
        return invoke(binary, args.model, WORK / "author", "Reply with exactly READY.", "probe", turns=3)
    records = read_json(RESULTS / "manifest.json")
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        if args.phase == "author":
            statuses = pool.map(lambda record: gate_job(record, binary, args.model), records)
        else:
            if any(not (WORK / "feedback" / record["gate"] / "FEEDBACK.md").is_file()
                   for record in records):
                raise SystemExit("Freeze all gates and generate reports before starting repairs.")
            schedule = [(arm, record) for arm in ("plain", "feedback") for record in records]
            random.Random(20261205).shuffle(schedule)
            statuses = pool.map(lambda job: repair_job(*job, binary, args.model), schedule)
        return max(statuses, default=0)


if __name__ == "__main__":
    raise SystemExit(main())
