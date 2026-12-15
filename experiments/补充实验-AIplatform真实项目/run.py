"""Dispatch AIplatform experiment stages through the local WorkBuddy CLI."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
WORK = Path.home() / "WorkBuddy/AIplatform-specripple-pilot"
CLI = Path.home() / (
    "AppData/Local/uv/cache/archive-v0/G4HZhXyDJ6kbAvno/"
    "Lib/site-packages/codebuddy_agent_sdk/bin/codebuddy-headless.exe"
)
MODEL = "glm-5.3-flash"
FEATURE = "specs/001-cm-metrics"
RULES = (
    "只在当前 AIplatform 克隆副本中使用文件工具，不读取其他项目、目录或 .git 对象。"
    "当前目录已准备完毕。Windows 调度器负责 Git、Shell 与实际测试。"
    f"Spec Kit 工件路径固定为 {FEATURE}，使用仓库内 .agents/skills 中对应的官方阶段。"
    "保留仓库中的风格、接口和已有测试。只处理 BRIEF.md 里的任务。"
)
AUTHOR = (
    "阅读 BRIEF.md 以及与混淆矩阵实训相关的前后端代码和现有单测。"
    "遵照 speckit-specify、speckit-plan、speckit-tasks 阶段，依次落盘 spec.md、plan.md 和 tasks.md。"
    "依据你生成的规格，用 speckit-implement 的测试优先步骤编写可运行的新增测试。"
    "前端测试放 frontend/src/components/sandbox/cmMetricsAcceptance.spec.ts；"
    "后端测试放 backend/tests/unit/test_cm_metrics_acceptance.py。"
    "使用现有 Vitest 与 pytest 基础设施，测试直接调用现有生产入口。"
    "只写上述文档和两个新增测试，保留已有源码和测试。无需启动真实服务或读私有数据。"
    "在有多种合理解释时按现有约定记录假设。本次只生成工件和测试，不实现功能。"
    "完成后报告 STATUS: DONE 或 STATUS: BLOCKED。"
)
IMPLEMENT = (
    "按 .agents/skills/speckit-implement/SKILL.md 执行已生成的 plan 和 tasks，完成这项变更。"
    "测试与文档是两组共享的既定验收输入，请保持它们的内容，tasks.md 可更新完成勾选。"
    "可以在需要处加实现细节测试。调度器会执行既定的前端和后端检查，之后返回真实反馈。"
    "保留仓库历史行为并覆盖前端、记录、完成和评估回看。"
    "结束时报告 STATUS: DONE 或 STATUS: BLOCKED。"
)


def save(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def invoke(arm: str, stage: str, prompt: str, turns: int = 40) -> dict:
    env = {**os.environ, "CODEBUDDY_INTERNET_ENVIRONMENT": "internal", "DISABLE_AUTOUPDATER": "1"}
    args = [
        str(CLI), "--print", "--verbose", "--output-format", "stream-json",
        "--model", MODEL, "--no-session-persistence", "--strict-mcp-config",
        "--permission-mode", "acceptEdits", "--tools", "Read,Write,Edit,Glob,Grep",
        "--effort", "minimal", "--max-turns", str(turns), RULES + "\n" + prompt,
    ]
    log = HERE / "results/cli" / arm / f"{stage}.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    raw = log.with_suffix(".jsonl")
    with raw.open("wb") as stdout, log.with_suffix(".stderr.txt").open("wb") as stderr:
        try:
            proc = subprocess.run(
                args, cwd=WORK / arm, env=env, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, timeout=900,
            )
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = 124
    events = []
    for line in raw.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    models = sorted({
        event["message"]["model"] for event in events
        if event.get("type") == "assistant" and event.get("message", {}).get("model")
    })
    final = next((event for event in reversed(events) if event.get("type") == "result"), {})
    status = "ok" if code == 0 and models == [MODEL] and final and not final.get("is_error") else "incomplete"
    result = {"status": status, "code": code, "models": models, "text": final.get("result", ""), "prompt": prompt}
    save(log, result)
    print(f"{arm}/{stage}: {status} | {models} | {result['text'][-700:]}", flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["author", "implement", "review"])
    parser.add_argument("--arm", choices=["A", "B"])
    parser.add_argument("--feedback", type=Path)
    args = parser.parse_args()
    if args.stage == "author":
        tree = WORK / "shared"
        (tree / "BRIEF.md").write_bytes((HERE / "BRIEF.md").read_bytes())
        (tree / FEATURE).mkdir(parents=True, exist_ok=True)
        save(tree / ".specify/feature.json", {"feature_directory": FEATURE})
        result = invoke("shared", args.stage, AUTHOR, turns=48)
    else:
        if args.arm is None:
            parser.error("--arm is required for implementation and review")
        prompt = IMPLEMENT
        if args.arm == "B":
            prompt += "\nB 组交付还受实际 Specripple verify 命令基线校验约束，请保留已批准的配置。"
        if args.stage == "review":
            if args.feedback is None:
                parser.error("--feedback is required for review")
            prompt += "\n用下面的真实反馈做一次复查并修复明确的问题。\n" + args.feedback.read_text(encoding="utf-8-sig")
        result = invoke(args.arm, args.stage, prompt)
    if result["status"] != "ok":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
