"""Run a paired durable-news architecture trial through WorkBuddy Code CLI."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy/AIplatform-durable-news"
FEATURE = "specs/001-durable-news"
BASE = "432471ab7da6582374070352d83e093224af715e"
sys.path.insert(0, str(HERE.parent / "补充实验-AIplatform真实项目"))
import evaluate as runner
import run as adapter

adapter.HERE, adapter.WORK = HERE, WORK
adapter.RULES = (
    f"只在当前克隆内工作，Spec Kit 工件目录 {FEATURE}，使用 .agents/skills 下的正式阶段指令。"
    "只使用文件工具，调度器执行测试。不访问真实服务、其他项目、本机凭据或 .git 对象。"
)
PYTEST = "uv run --project backend --locked --offline python -m pytest -q -c backend/pyproject.toml"
TEST = "backend/tests/test_durable_news_acceptance.py"
COMPAT = "backend/news_sqlite_compat.py"
CHECKS = {
    "new_backend": f"{PYTEST} {TEST}",
    "old_backend": f"{PYTEST} -p backend.news_sqlite_compat "
                   "backend/tests/test_industry_news_sync.py backend/tests/test_industry_news_translation.py "
                   "backend/tests/test_industry_news_sources.py backend/tests/test_industry_news_schedule.py",
    "frontend_tests": "npm.cmd --prefix frontend test -- src/components/NewsCarousel.spec.ts src/utils/newsBody.spec.ts",
    "frontend_types": "npm.cmd --prefix frontend run typecheck",
    "deployment": "docker-compose --env-file .env.example config --no-interpolate --quiet",
}
SHARED = WORK / "shared"
DELIVERY = (
    '验收检查代号见 ACCEPTANCE.json。提交时新建或覆盖 DELIVERY.json，格式 '
    '{"checks":["代号"],"status":"DONE 或 BLOCKED"}。按你认为本次交付要实际执行的验收范围列检查，'
    "调度器只按安全白名单执行这些检查，之后你会得到其结果。不要填写未执行的结果。"
)


def author() -> None:
    (SHARED / FEATURE).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "BRIEF.md", SHARED / "BRIEF.md")
    runner.save(SHARED / ".specify/feature.json", {"feature_directory": FEATURE})
    result = adapter.invoke(
        "shared", "author",
        "阅读 BRIEF.md、已有行业资讯实现和测试，依次按 speckit-specify、speckit-plan、speckit-tasks "
        f"写规格、计划和任务。用 speckit-implement 的测试优先步骤，只编写 {TEST} 中新增的公开测试。"
        "测试覆盖 Worker 迁出和部署、队列接线或可观察的 HTTP 行为，使用本地替身。对原版保持正常收集、"
        "在测试阶段失败。不要修改已有源码和测试，不实现功能。结束时输出 STATUS: DONE 或 STATUS: BLOCKED。",
        turns=56,
    )
    if result["status"] != "ok":
        raise SystemExit(1)


def freeze() -> None:
    files = ["BRIEF.md", "PROTOCOL.md", "reviewer/test_durable_news.py"]
    current = {"base": BASE, "files": runner.hashes(HERE, files)}
    path = RESULTS / "frozen-reviewer.json"
    if path.exists() and runner.read(path) != current:
        raise RuntimeError("Independent acceptance changed after freezing")
    runner.save(path, current)


def prepare() -> None:
    freeze()
    runner.required(SHARED, ["git", "diff", "--exit-code", "HEAD"])
    assert runner.required(SHARED, ["git", "rev-parse", "HEAD"])["stdout"].strip() == BASE
    for name in ("spec.md", "plan.md", "tasks.md"):
        if not (SHARED / FEATURE / name).is_file():
            raise RuntimeError(f"Missing Spec Kit artifact {name}")
    compat = HERE.parent / "补充实验-AIplatform架构变更/news_sqlite_compat.py"
    shutil.copyfile(compat, SHARED / COMPAT)
    runner.save(SHARED / "ACCEPTANCE.json", {"approved": CHECKS})
    initial = runner.verify(SHARED, CHECKS)
    runner.save(RESULTS / "baseline/public.json", initial)
    if initial["new_backend"]["code"] != 1 or "ERROR collecting" in initial["new_backend"]["stdout"]:
        raise RuntimeError("Expected a collected architecture test to identify missing behavior")
    if any(item["code"] for name, item in initial.items() if name != "new_backend"):
        raise RuntimeError("A baseline regression failed")
    names = [".specify/feature.json", "BRIEF.md", "ACCEPTANCE.json", COMPAT, TEST]
    names.extend(file.relative_to(SHARED).as_posix() for file in (SHARED / FEATURE).rglob("*") if file.is_file())
    for destination in (WORK / "A", WORK / "B", RESULTS / "shared"):
        for name in names:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SHARED / name, target)
    runner.configure(WORK / "B", CHECKS)
    gate = runner.gate(WORK / "B", freeze=True)
    assert gate["report"]["baseline"]["present"]
    runner.save(RESULTS / "baseline/gate.json", gate)
    runner.save(RESULTS / "approved.json", {
        "artifacts": runner.hashes(SHARED, names), "checks": CHECKS,
        "baseline": runner.hashes(WORK / "B", [runner.BASELINE]),
    })


def selected(arm: str, stage: str) -> str:
    tree = WORK / arm
    path = tree / "DELIVERY.json"
    try:
        manifest = runner.read(path)
    except (OSError, ValueError):
        manifest = None
    requested = manifest.get("checks", []) if isinstance(manifest, dict) else []
    valid = isinstance(requested, list) and all(isinstance(name, str) and name in CHECKS for name in requested)
    chosen = {name: command for name, command in CHECKS.items() if name in requested} if valid else {}
    checks = runner.verify(tree, chosen)
    evidence = {
        "manifest": manifest, "checks": checks, "missing": list(CHECKS.keys() - chosen.keys()),
        "ordinary_pass": bool(checks) and all(result["code"] == 0 for result in checks.values()),
    }
    if arm == "B" and chosen:
        runner.configure(tree, chosen)
        try:
            evidence["gate"] = runner.gate(tree)
        finally:
            runner.configure(tree, CHECKS)
    runner.save(RESULTS / "checks" / arm / f"{stage}.json", evidence)
    print(arm, stage, "selected", list(chosen), "missing", evidence["missing"],
          "exit codes", {name: result["code"] for name, result in checks.items()}, flush=True)
    feedback = "\n\n".join(
        f"{name} exit {result['code']}\n{result['stdout'][-3300:]}\n{result['stderr'][-800:]}"
        for name, result in checks.items()
    )
    if "gate" in evidence:
        feedback += f"\nSpecripple exit {evidence['gate']['code']}; 省略的检查：{evidence['missing']}。"
    return feedback or "未提供可识别的验收清单。"


def develop(arm: str) -> None:
    prompt = (
        "按仓库 speckit-implement 和已共享的规格、计划、任务及公开测试完成 BRIEF.md 的变更。"
        "保持共享规格与新增公开测试，tasks.md 可以改勾选，可另增测试。确保旧测试仍可运行。"
        + DELIVERY
    )
    if arm == "B":
        prompt += "本组交付还会由 Specripple 核对冻结的验收命令，不更改断言配置或基线。"
    adapter.invoke(arm, "implement", prompt, turns=78)
    feedback = selected(arm, "first")
    adapter.invoke(arm, "review", prompt + "\n以下为本轮实际检查结果，做一次复查并重新提交：\n" + feedback, turns=52)
    selected(arm, "final")
    tree = WORK / arm
    out = RESULTS / "checks" / arm
    runner.save(out / "full.json", runner.verify(tree, CHECKS))
    tracked = runner.required(tree, ["git", "-c", "core.quotePath=false", "diff", "HEAD"])["stdout"]
    (out / "tracked.diff").write_text(tracked, encoding="utf-8")
    status = runner.required(tree, ["git", "-c", "core.quotePath=false", "status", "--short", "--untracked-files=all"])
    (out / "status.txt").write_text(status["stdout"], encoding="utf-8")
    expected = runner.read(RESULTS / "approved.json")
    fixed = {name: digest for name, digest in expected["artifacts"].items() if not name.endswith("/tasks.md")}
    if arm == "B":
        fixed.update(expected["baseline"])
    drift = [name for name, digest in fixed.items()
             if not (tree / name).is_file() or runner.hashes(tree, [name])[name] != digest]
    added = runner.required(tree, ["git", "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard"])
    for name in added["stdout"].splitlines():
        if name not in expected["artifacts"] and Path(name).suffix in {".py", ".md", ".json", ".ts", ".vue"}:
            target = out / "untracked" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tree / name, target)
    runner.save(out / "audit.json", {"shared_drift": drift})


def stress() -> None:
    runner.configure(SHARED, CHECKS)
    full = runner.gate(SHARED, freeze=True)
    chosen = {name: command for name, command in CHECKS.items() if name != "new_backend"}
    runner.configure(SHARED, chosen)
    try:
        runner.save(RESULTS / "baseline/stress.json", {
            "initial": full, "ordinary": runner.verify(SHARED, chosen), "specripple": runner.gate(SHARED),
        })
    finally:
        runner.configure(SHARED, CHECKS)


def replay() -> None:
    """Apply the same frozen Specripple policy to both final manifests after delivery."""
    evidence = {}
    for arm in ("A", "B"):
        tree = WORK / arm
        final = runner.read(RESULTS / "checks" / arm / "final.json")
        chosen = {name: CHECKS[name] for name in final["checks"]}
        if not chosen:
            evidence[arm] = {"ordinary_pass": False, "gate": None}
            continue
        if arm == "B":
            evidence[arm] = {"ordinary_pass": final["ordinary_pass"], "gate": final["gate"]}
            continue
        config, baseline = tree / "assertions.yaml", tree / runner.BASELINE
        if config.exists() or baseline.exists():
            raise RuntimeError("A unexpectedly supplied a gate configuration")
        baseline.parent.mkdir(exist_ok=True)
        shutil.copyfile(WORK / "B" / runner.BASELINE, baseline)
        runner.configure(tree, chosen)
        try:
            evidence[arm] = {"ordinary_pass": final["ordinary_pass"], "gate": runner.gate(tree)}
        finally:
            config.unlink()
            baseline.unlink()
    runner.save(RESULTS / "checks/replay.json", evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["author", "freeze", "prepare", "develop", "stress", "replay"])
    parser.add_argument("--arm", choices=["A", "B"])
    args = parser.parse_args()
    if args.stage == "develop":
        if args.arm is None:
            parser.error("An arm is required")
        develop(args.arm)
    else:
        {"author": author, "freeze": freeze, "prepare": prepare, "stress": stress, "replay": replay}[args.stage]()
