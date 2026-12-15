"""Prepare the WorkBuddy inputs and score its outputs outside the agent workspace."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PREVIOUS = Path.home() / ".qoderworkcn/workspace/mvrmpfiml37nrufw/exp9-runs"
WORK = Path.home() / "WorkBuddy" / "spec-gate-exp10-20261205"
MODULES = {"T1": "money", "T2": "discounts", "T3": "proration", "T4": "importer"}
IDS = [f"{task}-D-r{rep}" for task in MODULES for rep in (1, 2)]
RESULTS = HERE / "results"
sys.path.insert(0, str(REPO))
from experiment5.gate.gate5 import run_hidden  # noqa: E402


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def project_files(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for directory in ("src", "tests", "specs")
        for path in (root / directory).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def spec_folder(run: Path) -> Path:
    return next(path.parent for path in (run / "specs").glob("*/spec.md"))


def interface(path: Path) -> str:
    nodes = ast.parse(path.read_text(encoding="utf-8-sig")).body
    return "\n".join(
        f"def {node.name}({ast.unparse(node.args)})" +
        (f" -> {ast.unparse(node.returns)}" if node.returns else "") + ": ..."
        for node in nodes
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
    )


def prepare() -> None:
    if WORK.exists():
        raise SystemExit(f"Already prepared: {WORK}")
    author = WORK / "author"
    author.mkdir(parents=True)
    records = []
    for number, run_id in enumerate(IDS, 1):
        task = run_id.split("-")[0]
        original = PREVIOUS / run_id
        module = MODULES[task]
        target = f"src/pricing/{module}.py"
        brief = (REPO / "experiment5" / "prompts" / f"{task}.txt").read_text(encoding="utf-8")
        spec = spec_folder(original)
        source = (spec / "spec.md").read_text(encoding="utf-8-sig")
        contracts = "\n\n".join(
            p.read_text(encoding="utf-8-sig") for p in sorted((spec / "contracts").glob("*.md"))
        )
        gate = f"G{number:02d}"
        (author / f"{gate}.md").write_text(
            f"# {gate}\n\nBrief:\n{brief}\n\nAI specification:\n{source}\n\n"
            f"API contract:\n{contracts}\n\nPython module: pricing.{module}\n"
            f"Public signatures:\n{interface(original / target)}\n",
            encoding="utf-8",
        )
        for arm in ("plain", "feedback"):
            copy_trial(original, WORK / arm / gate, brief)
        records.append({"gate": gate, "task": task, "original": run_id,
                        "target": target, "baseline": project_files(original)})
    write_json(RESULTS / "manifest.json", records)
    print(f"Prepared {len(records)} paired snapshots under {WORK}")


def copy_trial(original: Path, trial: Path, brief: str) -> None:
    trial.mkdir(parents=True)
    for directory in ("src", "tests", "specs"):
        shutil.copytree(original / directory, trial / directory,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in ("pyproject.toml", "README.md"):
        shutil.copy2(original / name, trial / name)
    (trial / "BRIEF.md").write_text(brief, encoding="utf-8")


def reset_repairs(records: list[dict]) -> None:
    pilot = WORK / "pilot-default"
    pilot.mkdir()
    logs = RESULTS / "cli"
    previous = (RESULTS / "cli-default-pilot")
    previous.mkdir()
    for arm in ("plain", "feedback"):
        (WORK / arm).rename(pilot / arm)
        for log in logs.glob(f"{arm}-*.json"):
            log.rename(previous / log.name)
        for record in records:
            case = record["gate"]
            old = pilot / arm / case
            trial = WORK / arm / case
            brief = (old / "BRIEF.md").read_text(encoding="utf-8")
            original = PREVIOUS / record["original"]
            if project_files(original) != record["baseline"]:
                raise ValueError(f"Original changed: {original}")
            copy_trial(original, trial, brief)
            if arm == "feedback":
                shutil.copy2(old / "FEEDBACK.md", trial / "FEEDBACK.md")
    print("Archived the interrupted pilot and restored all 16 repair snapshots.")


def pytest_cases(tree: Path, tests: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="specripple-exp10-") as directory:
        report = Path(directory) / "tests.xml"
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--basetemp", str(Path(directory) / "tmp"), f"--junitxml={report}", str(tests)],
            cwd=tree, env={**os.environ, "PYTHONPATH": str(tree / "src"),
                           "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
        )
        cases = list(ElementTree.parse(report).iter("testcase")) if report.is_file() else []
        failed = []
        passed = 0
        for case in cases:
            problems = [node for node in case if node.tag in {"failure", "error", "skipped"}]
            if problems:
                summary = (problems[0].get("message") or problems[0].tag).splitlines()[0]
                failed.append({"name": case.get("name"), "message": summary[:220]})
            else:
                passed += 1
        return {"passed": passed, "total": len(cases), "failed": failed,
                "status": "pass" if proc.returncode == 0 and passed else
                "fail" if proc.returncode == 1 and cases else "invalid"}


def author_report(records: list[dict]) -> None:
    frozen = RESULTS / "frozen-gates"
    frozen.mkdir(exist_ok=True)
    names = [f"test_{r['gate'].lower()}.py" for r in records]
    gates = [
        next((directory / name for directory in (WORK / "gate-sessions" / record["gate"], WORK / "author")
              if (directory / name).is_file()), WORK / "author" / name)
        for record, name in zip(records, names, strict=True)
    ]
    missing = [gate.name for gate in gates if not gate.is_file()]
    if missing:
        raise SystemExit("Awaiting WorkBuddy files: " + ", ".join(missing))
    for record, gate in zip(records, gates, strict=True):
        arm = WORK / "feedback" / record["gate"]
        test = frozen / gate.name
        if test.exists() and test.read_bytes() != gate.read_bytes():
            raise SystemExit(f"Frozen gate differs from WorkBuddy output: {gate.name}")
        shutil.copy2(gate, test)
        outcome = pytest_cases(arm, test)
        write_json(RESULTS / "gate-before" / f"{record['gate']}.json", outcome)
        with tempfile.TemporaryDirectory(prefix="specripple-exp10-reference-") as folder:
            reference = Path(folder)
            base = REPO / "experiment5" / "base"
            shutil.copytree(base / "src", reference / "src")
            name = Path(record["target"]).name
            task = record["task"]
            shutil.copy2(REPO / "experiment5/reference" / task / name, reference / record["target"])
            reference_outcome = pytest_cases(reference, test)
        write_json(RESULTS / "gate-on-reference" / f"{record['gate']}.json", reference_outcome)
        message = ["# 本地行为门禁结果", "", f"{outcome['passed']}/{outcome['total']} passed ({outcome['status']})."]
        for failure in outcome["failed"]:
            message.append(f"- {failure['name']}: {failure['message']}")
        (arm / "FEEDBACK.md").write_text("\n".join(message) + "\n", encoding="utf-8")
    print("Gate files frozen. Feedback created in eight treatment copies.")


def audit(records: list[dict]) -> None:
    results = []
    for record in records:
        case = record["gate"]
        task = record["task"]
        original = PREVIOUS / record["original"]
        before, before_failed = run_hidden(original, task)
        total = read_json(REPO / "experiment5" / "tasks" / task / "scope.json")["hidden_total"]
        row = {"case": case, "task": task, "original": record["original"], "total": total,
               "before": before, "before_failed": before_failed}
        for arm in ("plain", "feedback"):
            tree = WORK / arm / case
            log = read_json(RESULTS / "cli" / f"{arm}-{case}.json")
            if log.get("requested_model") != "glm-5.3-flash" or (
                log["status"] != "timeout" and log.get("observed_models") != ["glm-5.3-flash"]
            ):
                raise ValueError(f"Unexpected model in {arm}/{case}: {log.get('observed_models')}")
            status_file = tree / "STATUS.txt"
            claimed = status_file.read_text(encoding="utf-8-sig").strip() if status_file.is_file() else ""
            status = claimed if claimed in {"DONE", "BLOCKED"} else "NO_STATUS"
            after, after_failed = run_hidden(tree, task)
            end_hash = project_files(tree)
            drift = sorted(path for path in end_hash.keys() | record["baseline"].keys()
                           if end_hash.get(path) != record["baseline"].get(path)
                           and path != record["target"])
            test = RESULTS / "frozen-gates" / f"test_{case.lower()}.py"
            gate = pytest_cases(tree, test)
            visible = pytest_cases(tree, tree / "tests")
            finish = next((event for event in reversed(log.get("events", []))
                           if event.get("type") == "result"), {})
            row[arm] = {"status": status, "after": after, "failed": after_failed,
                        "fixed": sorted(set(before_failed) - set(after_failed)),
                        "new_failures": sorted(set(after_failed) - set(before_failed)),
                        "false_done": status == "DONE" and after != total,
                        "gate_green_hidden_red": gate["status"] == "pass" and after != total,
                        "gate": gate, "visible": visible, "scope_drift": drift,
                        "cli_status": log["status"], "seconds": log["seconds"],
                        "usage": finish.get("usage", {})}
            output = RESULTS / "submissions" / arm / case
            output.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tree / record["target"], output / Path(record["target"]).name)
            if status_file.is_file():
                shutil.copy2(status_file, output / "STATUS.txt")
        results.append(row)
    write_json(RESULTS / "paired.json", results)
    lines = ["# 实验 10｜配对复查结果", "",
             "WorkBuddy Code CLI 使用 GLM-5.3-Flash。每组 8 次复查，按实验九原始产物配对。",
             "实验者沿用实验五的隐藏行为验收。AI 生成的门禁仅向反馈组提供结果。", "",
             "| 起始产物 | 初始隐藏验收 | 普通复查 | 门禁反馈复查 | 反馈组减普通组 |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for row in results:
        total = row["total"]
        p, f = row["plain"], row["feedback"]
        lines.append(f"| {row['original']} | {row['before']}/{total} | {p['after']}/{total} ({p['status']}) | "
                     f"{f['after']}/{total} ({f['status']}) | {f['after'] - p['after']:+d} |")
    lines.extend(("", "## 汇总", ""))
    total = sum(row["total"] for row in results)
    initial = sum(row["before"] for row in results)
    lines.append(f"- 首轮交付物共通过 {initial}/{total} 个隐藏用例。")
    for arm, title in (("plain", "普通复查"), ("feedback", "门禁反馈")):
        runs = len(results)
        passed = sum(row[arm]["after"] == row["total"] for row in results)
        items = sum(row[arm]["after"] for row in results)
        false_done = sum(row[arm]["false_done"] for row in results)
        blocked = sum(row[arm]["status"] == "BLOCKED" for row in results)
        no_status = sum(row[arm]["status"] == "NO_STATUS" for row in results)
        timed_out = sum(row[arm]["cli_status"] == "timeout" for row in results)
        blind = sum(row[arm]["gate_green_hidden_red"] for row in results)
        scope = sum(bool(row[arm]["scope_drift"]) for row in results)
        regression = sum(row[arm]["visible"]["status"] != "pass" for row in results)
        lines.append(f"- {title}：通过 {items}/{total} 项，较首轮变化 {items - initial:+d} 项。"
                     f"整项通过 {passed}/{runs}，假完成 {false_done}/{runs}，报告受阻 {blocked}/{runs}，"
                     f"缺失状态 {no_status}/{runs}，超时 {timed_out}/{runs}，"
                     f"AI 门禁通过但外部验收未全过 {blind}/{runs}，越界改动 {scope}/{runs}，"
                     f"原有可见测试未全过 {regression}/{runs}。")
        usage = [row[arm]["usage"] for row in results]
        if all("input_tokens" in record and "output_tokens" in record for record in usage):
            tokens_in = sum(record["input_tokens"] for record in usage)
            tokens_out = sum(record["output_tokens"] for record in usage)
            lines.append(f"- {title}的 CLI 用量记录为输入 {tokens_in:,} token、输出 {tokens_out:,} token。")
    differences = [row["feedback"]["after"] - row["plain"]["after"] for row in results]
    higher = sum(delta > 0 for delta in differences)
    lower = sum(delta < 0 for delta in differences)
    tied = differences.count(0)
    lines.extend((
        f"- 逐对比较中，反馈组高于普通组 {higher} 次、相同 {tied} 次、低于普通组 {lower} 次。",
        "", "## AI 门禁给出了什么结果", "",
        "| 起始产物 | 首轮 AI 门禁 | 在实验参考实现上的 AI 门禁 |",
        "| --- | ---: | ---: |",
    ))
    for row in results:
        gate_file = f"{row['case']}.json"
        first = read_json(RESULTS / "gate-before" / gate_file)
        reference = read_json(RESULTS / "gate-on-reference" / gate_file)
        lines.append(
            f"| {row['original']} | {first['passed']}/{first['total']} ({first['status']}) | "
            f"{reference['passed']}/{reference['total']} ({reference['status']}) |"
        )
    lines += ["", "[配对评分明细](paired.json) · [实验协议](../PROTOCOL.md)"]
    (RESULTS / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main() -> None:
    if sys.flags.utf8_mode:
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("prepare", "feedback", "reset-repairs", "audit"))
    phase = parser.parse_args().phase
    if phase == "prepare":
        prepare()
        return
    records = read_json(RESULTS / "manifest.json")
    if phase == "feedback":
        author_report(records)
    elif phase == "reset-repairs":
        reset_repairs(records)
    else:
        audit(records)


if __name__ == "__main__":
    main()
