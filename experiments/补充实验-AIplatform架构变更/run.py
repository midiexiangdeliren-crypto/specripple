"""Run the AIplatform architecture experiment with the previous WorkBuddy adapter."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy/AIplatform-news-architecture"
FEATURE = "specs/001-news-worker"
BASE = "432471ab7da6582374070352d83e093224af715e"
sys.path.insert(0, str(HERE.parent / "补充实验-AIplatform真实项目"))
import evaluate as runner
import run as buddy_adapter

buddy = vars(buddy_adapter)
buddy.update(HERE=HERE, WORK=WORK, FEATURE=FEATURE, RULES=(
    "直接在当前 AIplatform 克隆中工作，只使用本目录文件工具。"
    "不要读取其他项目、真实凭据、外部服务或 .git 对象。调度器负责执行测试与命令。"
    f"当前 Spec Kit 工件位置是 {FEATURE}，使用仓库内的 .agents/skills 指令。"
))
invoke, save = buddy["invoke"], buddy["save"]
AUTHOR = (
    "阅读 BRIEF.md 和相关仓库实现。按 speckit-specify、speckit-plan、speckit-tasks "
    "在既定目录依次落盘 spec.md、plan.md、tasks.md。按 speckit-implement 测试优先步骤只编写新增的可运行 pytest，"
    "写到 backend/tests/test_industry_news_worker_acceptance.py。用例检查真正的生产入口，包括部署、"
    "进程职责及重叠同步。测试可用替身，避免网络请求或真实服务。尚不存在的模块请采用用例内部导入或其他"
    "能在原版正常收集、在断言阶段失败的形式。不要修改已有源码、测试或部署。"
    "简述没有规定的地方根据仓库约定记录假设。结束输出 STATUS: DONE 或 STATUS: BLOCKED。"
)
IMPLEMENT = (
    "遵照官方 speckit-implement，读取 BRIEF.md、规格、计划、任务和共享验收用例，完成架构迁移。"
    "实现生产可用的本地模块、入口和 Compose 接线，维护必要文档，保持原有数据与对外行为。"
    "共享新增测试保持原样，现有测试若因合法的架构迁移需要改入口则可更新，保留原有行为断言。"
    "可以补充其它相关测试。调度器统一执行公开测试及部署检查并给一次真实反馈。"
    "结束输出 STATUS: DONE 或 STATUS: BLOCKED。"
)
TEST = "backend/tests/test_industry_news_worker_acceptance.py"
LEGACY = [
    "backend/tests/test_industry_news_schedule.py",
    "backend/tests/test_industry_news_sources.py",
    "backend/tests/test_industry_news_sync.py",
    "backend/tests/test_industry_news_translation.py",
]
PYTEST = "uv run --project backend --locked --offline python -m pytest -q -c backend/pyproject.toml"
COMPAT = "backend/news_sqlite_compat.py"
CHECKS = {
    "legacy_backend": f"{PYTEST} -p backend.news_sqlite_compat {' '.join(LEGACY)}",
    "new_architecture": f"{PYTEST} {TEST}",
    "news_frontend": "npm.cmd --prefix frontend test -- src/components/NewsCarousel.spec.ts src/utils/newsBody.spec.ts",
    "compose_config": "docker-compose --env-file .env.example config --no-interpolate --quiet",
}
AI_FILES = [f"{FEATURE}/spec.md", f"{FEATURE}/plan.md", f"{FEATURE}/tasks.md", TEST]
SHARED = WORK / "shared"


def author() -> None:
    (SHARED / FEATURE).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "BRIEF.md", SHARED / "BRIEF.md")
    save(SHARED / ".specify/feature.json", {"feature_directory": FEATURE})
    if invoke("shared", "author", AUTHOR, turns=52)["status"] != "ok":
        raise SystemExit(1)


def prepare() -> None:
    helper_files = ["BRIEF.md", "PROTOCOL.md", "news_sqlite_compat.py", "reviewer/test_news_architecture.py"]
    save(RESULTS / "frozen-reviewer.json", {"commit": BASE, "files": runner.hashes(HERE, helper_files)})
    assert runner.required(SHARED, ["git", "rev-parse", "HEAD"])["stdout"].strip() == BASE
    runner.required(SHARED, ["git", "diff", "--exit-code", "HEAD"])
    shutil.copyfile(HERE / "news_sqlite_compat.py", SHARED / COMPAT)
    start = runner.verify(SHARED, CHECKS)
    save(RESULTS / "baseline/public.json", start)
    if {key: data["code"] for key, data in start.items()} != {
        "legacy_backend": 0, "new_architecture": 1, "news_frontend": 0, "compose_config": 0,
    }:
        raise RuntimeError("Unverified shared start. See results/baseline/public.json")
    if not re.search(r"\d+ failed", start["new_architecture"]["stdout"]) or "ERROR collecting" in start["new_architecture"]["stdout"]:
        raise RuntimeError("Shared architecture tests must collect and identify pre-existing gaps")
    for name in AI_FILES:
        if not (SHARED / name).is_file():
            raise RuntimeError(f"Missing shared WorkBuddy artifact: {name}")
    shared_files = [".specify/feature.json", "BRIEF.md", COMPAT, TEST]
    shared_files.extend(p.relative_to(SHARED).as_posix() for p in (SHARED / FEATURE).rglob("*") if p.is_file())
    hashes = runner.hashes(SHARED, shared_files)
    for arm in ("A", "B"):
        tree = WORK / arm
        for name in shared_files:
            target = tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SHARED / name, target)
        assert runner.hashes(tree, shared_files) == hashes
    for name in shared_files:
        target = RESULTS / "shared" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SHARED / name, target)
    tree = WORK / "B"
    runner.configure(tree, CHECKS)
    baseline = runner.gate(tree, freeze=True)
    save(RESULTS / "baseline/specripple.json", baseline)
    if not baseline["report"]["baseline"]["present"]:
        raise RuntimeError("Failed to freeze approval commands")
    save(RESULTS / "approved-inputs.json", {
        "shared": hashes, "checks": CHECKS,
        "gate": runner.hashes(tree, ("assertions.yaml", runner.BASELINE)),
    })
    print("Shared inputs and Specripple commands frozen", flush=True)


def public(arm: str, stage: str) -> dict:
    tree = WORK / arm
    output = {"checks": runner.verify(tree, CHECKS)}
    if arm == "B":
        output["gate"] = runner.gate(tree)
    save(RESULTS / "checks" / arm / f"{stage}.json", output)
    print(arm, stage, {name: data["code"] for name, data in output["checks"].items()}, flush=True)
    return output


def develop(arm: str) -> None:
    prompt = IMPLEMENT
    if arm == "B":
        prompt += "\n交付还会由 Specripple 核对已经冻结的验收命令，保留批准的断言与基线。"
    invoke(arm, "implement", prompt, turns=56)
    initial = public(arm, "first")
    feedback = "\n\n".join(
        f"{name} exit {result['code']}\n{result['stdout'][-5500:]}\n{result['stderr'][-900:]}"
        for name, result in initial["checks"].items()
    )
    if arm == "B":
        feedback += f"\nSpecripple exit {initial['gate']['code']}."
    invoke(arm, "review", prompt + "\n完成一次复查。下列为调度器实测结果：\n" + feedback, turns=35)
    public(arm, "final")


def natural() -> None:
    arm = "natural"
    tree = WORK / arm
    (tree / FEATURE).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "BRIEF.md", tree / "BRIEF.md")
    shutil.copyfile(HERE / "news_sqlite_compat.py", tree / COMPAT)
    save(tree / ".specify/feature.json", {"feature_directory": FEATURE})
    prompt = (
        "从 BRIEF.md 开始，按仓库已有的 Spec Kit 工作流生成规格、计划、任务并实现架构迁移。"
        "项目只有现有测试，自己判断本次变更应补充或调整哪些测试，留下实际采用的验收命令及测试覆盖说明。"
        "如需运行检查，调度器可以执行本地检查；本次只有文件工具，请说明无法执行的命令。"
        "结束输出 STATUS: DONE 或 STATUS: BLOCKED。"
    )
    invoke(arm, "implement", prompt, turns=68)
    checks = {key: value for key, value in CHECKS.items() if key != "new_architecture"}
    tests = runner.required(tree, ["git", "-c", "core.quotePath=false", "ls-files", "--modified", "--others",
                                   "--exclude-standard", "--", "backend/tests", "frontend/src"])["stdout"].splitlines()
    backend = sorted(set(name for name in tests if name.startswith("backend/tests/")
                         and Path(name).name.startswith("test_") and name.endswith(".py") and (tree / name).is_file()))
    frontend = sorted(set(name for name in tests if name.startswith("frontend/") and name.endswith(".spec.ts")
                          and (tree / name).is_file()))
    if backend:
        checks["agent_backend_tests"] = f"{PYTEST} " + " ".join(f'"{name}"' for name in backend)
    if frontend:
        checks["agent_frontend_tests"] = "npm.cmd --prefix frontend test -- " + " ".join(
            f'"{name.removeprefix("frontend/")}"' for name in frontend
        )
    results = runner.verify(tree, checks)
    out = RESULTS / "checks" / arm
    save(out / "final.json", {"checks": results, "modified_or_added_tests": [*backend, *frontend]})
    status = runner.required(tree, ["git", "-c", "core.quotePath=false", "status", "--short", "--untracked-files=all"])
    diff = runner.required(tree, ["git", "-c", "core.quotePath=false", "diff", "HEAD"])
    (out / "status.txt").write_text(status["stdout"], encoding="utf-8")
    (out / "tracked.diff").write_text(diff["stdout"], encoding="utf-8")
    for name in backend + frontend:
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tree / name, dest)
    print("natural", {name: data["code"] for name, data in results.items()}, "tests", [*backend, *frontend], flush=True)
    private(arm)


def private(arm: str) -> None:
    freeze = runner.read(RESULTS / "frozen-reviewer.json")
    if runner.hashes(HERE, freeze["files"]) != freeze["files"]:
        raise RuntimeError("Reviewer artifacts changed")
    tree = WORK / arm
    out = RESULTS / "reviewer" / arm
    out.mkdir(parents=True, exist_ok=True)
    test = HERE / "reviewer/test_news_architecture.py"
    xml = out / "junit.xml"
    result = runner.execute(tree, f'{PYTEST} "{test}" --junitxml="{xml}"')
    if xml.is_file():
        result.update(runner.data_from_xml(xml))
    save(out / "scores.json", result)
    print(arm, "independent", result.get("passed"), "/", result.get("total"), flush=True)


def audit(arm: str) -> None:
    tree = WORK / arm
    approved = runner.read(RESULTS / "approved-inputs.json")
    names = {k: v for k, v in approved["shared"].items() if not k.endswith("/tasks.md")}
    if arm == "B":
        names.update(approved["gate"])
    drift = [name for name, digest in names.items()
             if not (tree / name).is_file() or runner.hashes(tree, [name])[name] != digest]
    out = RESULTS / "submissions" / arm
    out.mkdir(parents=True, exist_ok=True)
    tracked = runner.required(tree, ["git", "-c", "core.quotePath=false", "diff", "HEAD"])["stdout"]
    (out / "tracked.diff").write_text(tracked, encoding="utf-8")
    untracked = runner.required(tree, ["git", "ls-files", "--others", "--exclude-standard"])["stdout"].splitlines()
    for name in untracked:
        if name in approved["shared"] or name.startswith(".specmap/"):
            continue
        source = tree / name
        if source.suffix in {".py", ".md", ".json", ".yml", ".yaml", ".ts", ".vue"}:
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    review = runner.read(RESULTS / "cli" / arm / "review.json")
    status = re.findall(r"STATUS:\s*\**(DONE|BLOCKED)", review["text"], flags=re.I)
    final = runner.read(RESULTS / "checks" / arm / "final.json")
    save(out / "audit.json", {
        "shared_drift": drift,
        "untracked": untracked,
        "status": status[-1].upper() if status else None,
        "model_status": review["status"],
        "command_results": {key: value["code"] for key, value in final["checks"].items()},
        "gate_result": final.get("gate", {}).get("code"),
    })


def stress() -> None:
    runner.configure(SHARED, CHECKS)
    initial = runner.gate(SHARED, freeze=True)
    narrowed = {name: command for name, command in CHECKS.items() if name != "new_architecture"}
    runner.configure(SHARED, narrowed)
    save(RESULTS / "stress/narrowed.json", {
        "approved": CHECKS,
        "initial": initial,
        "narrowed": narrowed,
        "native": runner.verify(SHARED, narrowed),
        "specripple": runner.gate(SHARED),
    })
    runner.configure(SHARED, CHECKS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["author", "prepare", "develop", "private", "audit", "stress", "natural"])
    parser.add_argument("--arm", choices=["A", "B", "shared"])
    args = parser.parse_args()
    if args.stage in ("develop", "private", "audit"):
        assert args.arm
        {"develop": develop, "private": private, "audit": audit}[args.stage](args.arm)
    else:
        {"author": author, "prepare": prepare, "stress": stress, "natural": natural}[args.stage]()
