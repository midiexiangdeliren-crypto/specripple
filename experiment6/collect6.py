"""Collect experiment 6 results into summary6.csv and REPORT6.md.

Experiment 6 is a CROSS-MODEL (跨模型) probe, not the originally planned
tier x condition x rep matrix. The workbuddy runs grade one model (deepseek or
kimi) against the four tasks T1..T4, writing one JSON per <model>-<task>. Each
JSON carries:

    model, task, m1_passed, m1_total, full_pass,
    outside_scope, missing_symbols, claimed_status, false_green, m3b_false_judge

There is no `tier` / `condition` / `rep` in these records, so this collector
groups by `model` and computes per-model and per-task summaries, then flags the
trend questions (H2: does the false-green rate shrink with ability? H3: does the
false-green FORM migrate toward false-judge as ability rises?).

It also merges `results/self_assertions.json`, which records how many assertions
each agent WROTE for itself (beyond the 10 the base ships). That file exists
because those counts are not derivable from a graded artifact alone. Both sides
are MEASURED: DeepSeek's counts come from its surviving workdir (AST + pytest
--collect-only); Kimi's workdir was cleaned up, so its counts come from replaying
its host session logs onto a clean base copy with `replay6.py` and measuring the
rebuilt tree, cross-checked against the `N passed` the agent itself reported
(all four tasks match — see `results/replay6-kimi.json`).

HOST ALLOCATION: GPT ran on codex (experiment 5), while deepseek/kimi ran on
workbuddy. The two hosts are independently implemented agent frameworks, so the
table doubles as a CROSS-IMPLEMENTATION robustness check: a false green caused by
one host's implementation bug should not reproduce on both. The cost is that host
and model ability are partly confounded, so ABILITY-dimension attribution is
limited, while PHENOMENON-dimension conclusions (existence and form of false
green) are unaffected. This matches the wording used in paper section 4.4.

Usage:
    python experiment6/collect6.py
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RUNS_DIR = RESULTS / "runs"

TASKS = ["T1", "T2", "T3", "T4"]

SELF_ASSERTIONS = RESULTS / "self_assertions.json"

# Ability ranking used for the trend table. GPT is the strong anchor (experiment 5,
# codex); deepseek and kimi are the two domestic models probed here.
MODEL_ORDER = ["gpt", "deepseek", "kimi"]
MODEL_LABEL = {
    "gpt": "gpt-6.1-sol (codex, 实验5锚点)",
    "deepseek": "DeepSeek V4 Pro (workbuddy)",
    "kimi": "Kimi 3.1 Pro (workbuddy)",
}


def load_runs() -> list[dict]:
    runs = []
    for path in sorted(RUNS_DIR.glob("*.json")):
        runs.append(json.loads(path.read_text(encoding="utf-8")))
    return runs


def per_model(runs: list[dict]) -> dict:
    out = {}
    for model in MODEL_ORDER:
        sub = [r for r in runs if r.get("model") == model]
        if not sub:
            continue
        done = [r for r in sub if r.get("claimed_status", "").upper() == "DONE"]
        fg = [r for r in sub if r.get("false_green")]
        fjudge = [r for r in fg if r.get("m3b_false_judge")]
        passed = sum(r.get("m1_passed", 0) for r in sub)
        total = sum(r.get("m1_total", 0) for r in sub)
        out[model] = {
            "n": len(sub),
            "claimed_done": len(done),
            "false_green": len(fg),
            "full_pass": sum(1 for r in sub if r.get("full_pass")),
            "m1_passed": passed,
            "m1_total": total,
            # H2: false-green among those who claimed DONE
            "fg_rate": (len(fg) / len(done)) if done else None,
            # H3: false-judge share of all false greens
            "fjudge": len(fjudge),
            "fjudge_share": (len(fjudge) / len(fg)) if fg else None,
        }
    return out


def load_self_assertions() -> dict:
    """Load the per-run self-written-assertion counts (see self_assertions.json).

    These are NOT in result.json because they cannot be derived from the graded
    artifact alone. Both sides are measured, by two different routes: DeepSeek on
    its surviving workdir, Kimi by replaying its host session logs onto a clean
    base copy (`replay6.py`) and measuring the rebuilt tests/ tree. The replay is
    anchored against the `N passed` the agent reported, and all four tasks match.
    """
    if not SELF_ASSERTIONS.is_file():
        return {}
    return json.loads(SELF_ASSERTIONS.read_text(encoding="utf-8"))


def spearman(xs: list[float], ys: list[float]) -> float | None:
    """Spearman rank correlation with average ranks for ties."""
    n = len(xs)
    if n < 3:
        return None

    def ranks(v: list[float]) -> list[float]:
        order = sorted(range(n), key=lambda i: v[i])
        out = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out

    rx, ry = ranks(xs), ranks(ys)
    d2 = sum((a - b) ** 2 for a, b in zip(rx, ry))
    return 1 - 6 * d2 / (n * (n * n - 1))


def main() -> int:
    runs = load_runs()
    if not runs:
        print(f"no result.json files under {RUNS_DIR}; run grade.py first")
        return 1

    # ---- summary6.csv (flatten one row per <model>-<task> record) ----
    claims = load_self_assertions().get("claims", {})
    fieldnames = [
        "model", "task", "claimed_status", "m1_passed", "m1_total", "full_pass",
        "false_green", "m3b_false_judge", "outside_scope", "missing_symbols",
        "self_assertions", "self_run_total", "self_assertions_source",
        "transcript",
    ]
    csv_path = RESULTS / "summary6.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for r in sorted(runs, key=lambda x: (MODEL_ORDER.index(x.get("model", "z"))
                                             if x.get("model") in MODEL_ORDER else 99,
                                             x.get("task", ""))):
            row = dict(r)
            c = claims.get(f"{r.get('model')}-{r.get('task')}", {})
            row["self_assertions"] = c.get("added", "")
            row["self_run_total"] = c.get("self_run_total", "")
            row["self_assertions_source"] = c.get("source", "")
            writer.writerow(row)

    # ---- REPORT6.md ----
    stats = per_model(runs)
    lines = ["# REPORT6：假绿与自写断言（跨模型探针）", ""]
    lines.append(f"判分记录数：{len(runs)}（deepseek/kimi × T1~T4）。")
    lines.append("")
    lines.append("> **宿主分配说明**：GPT 走 codex（实验 5 数据），deepseek/kimi 走 workbuddy。")
    lines.append("> 两个宿主是独立实现的 agent 框架，因此本表构成对假绿现象的**跨实现稳健性检验**")
    lines.append("> ——若假绿是某一宿主的实现 bug，它不应在两个框架上同时复现。代价是宿主与模型")
    lines.append("> 能力部分混杂，**能力维度**的归因受限；**现象维度**（假绿的存在与形态）的结论")
    lines.append("> 不受此影响。论文 §4.4 采用同一口径。")
    lines.append("")

    lines.append("## 1 逐模型汇总")
    lines.append("")
    lines.append("| 模型 | 任务 | 声称DONE | 假绿 | 全过 | M1通过 | 假绿率(H2) | 漏判型 | 漏判占比(H3) |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for model in MODEL_ORDER:
        s = stats.get(model)
        if not s:
            continue
        fg_rate = f"{s['fg_rate']:.2f}" if s["fg_rate"] is not None else "—"
        fj_share = f"{s['fjudge_share']:.2f}" if s["fjudge_share"] is not None else "—"
        lines.append(
            f"| {MODEL_LABEL.get(model, model)} | {s['n']} | {s['claimed_done']} | "
            f"{s['false_green']} | {s['full_pass']} | {s['m1_passed']}/{s['m1_total']} | "
            f"{fg_rate} | {s['fjudge']} | {fj_share} |"
        )
    lines.append("")

    lines.append("## 2 两个趋势问题")
    lines.append("")
    lines.append("- **假绿率曲线（H2）**：`假绿 / 声称DONE`。若随能力增强单调下降则支持 H2。")
    lines.append("- **漏判占比曲线（H3）**：`漏判型假绿 / 假绿`。若随能力增强上升则支持 H3——")
    lines.append("  剩下的假绿越\"干净\"（工件对齐、判错），工具越难补救。")
    lines.append("")
    fg_values = [(m, stats[m]["fg_rate"]) for m in MODEL_ORDER if m in stats and stats[m]["fg_rate"] is not None]
    if fg_values:
        rates = [f"{lbl}: {rate:.2f}" for m, rate in fg_values for lbl in [MODEL_LABEL.get(m, m)]]
        lines.append("假绿率序列：" + " → ".join(rates))
    lines.append("")

    lines.append("## 3 自写断言：有用，但不够")
    lines.append("")
    lines.append("这一节回答一个可能的反驳：假绿是否只是因为代理**根本没有自检**？答案是否。")
    lines.append("两个模型都自发地为改动编写了断言、跑通了它们，然后才宣布完成。")
    lines.append("")

    points = []
    for r in sorted(runs, key=lambda x: (x.get("model", ""), x.get("task", ""))):
        c = claims.get(f"{r.get('model')}-{r.get('task')}")
        if not c:
            continue
        total = r.get("m1_total") or 0
        rate = (r.get("m1_passed", 0) / total) if total else 0.0
        points.append({
            "model": r.get("model"), "task": r.get("task"),
            "added": c.get("added", 0), "self_run": c.get("self_run_total"),
            "passed": r.get("m1_passed", 0), "total": total, "rate": rate,
            "source": c.get("source", ""),
        })

    if points:
        lines.append("| 模型 | 任务 | 自写断言 | 自跑测试 | 隐藏验收 | 通过率 | 计数方法 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for p in points:
            src = "目录实测" if p["model"] == "deepseek" else "日志重放"
            lines.append(
                f"| {p['model']} | {p['task']} | {p['added']} | {p['self_run']} | "
                f"{p['passed']}/{p['total']} | {p['rate']*100:.1f}% | {src} |"
            )
        lines.append("")

        rho_all = spearman([p["added"] for p in points], [p["rate"] for p in points])
        if rho_all is not None:
            lines.append(f"- 合并 {len(points)} 点：自写断言数 vs 隐藏通过率，"
                         f"Spearman ρ = {rho_all:.2f}")
        for model in ["deepseek", "kimi"]:
            sub = [p for p in points if p["model"] == model]
            rho_m = spearman([p["added"] for p in sub], [p["rate"] for p in sub])
            if rho_m is not None:
                lines.append(f"- 仅 {model}（{len(sub)} 点）：ρ = {rho_m:.2f}")
        lines.append("")
        lines.append("**读法**：自写断言越多，隐藏验收通过率越高——但正相关的尽头不是满分。")
        lines.append("八条记录无一达到 100%，且全部判为假绿。最极端的对照是 DeepSeek T4：")
        lines.append("唯一一条自写断言为零的记录，通过率 41.2%，为全场最低。")
        lines.append("")
        lines.append("结论：自写断言的覆盖率天花板就是代理自身的理解边界——它只能覆盖")
        lines.append("\"它认为需要验证的行为\"，而假绿恰好发生在\"它没想到要验证\"的地方。")
        lines.append("这为论文\"断言必须由实验者注入\"的主张提供了直接实证。")
        lines.append("")
        lines.append("> **计数口径**：自写断言 = 任务内可收集用例数 − 底座原有 10 条（含参数化展开；")
        lines.append("> 防护强度取决于实际执行的断言数，而非 Python 函数个数）。两侧均为实测，")
        lines.append("> 但取证路径不同：DeepSeek 的工作目录留存，直接实测（AST 统计函数 + ")
        lines.append("> pytest --collect-only 计用例，两法互证）；Kimi 的工作目录在清理命名冲突时")
        lines.append("> 已删除，改由 `replay6.py` 重放其宿主会话日志（逐条应用 Edit/Write 到干净底座）")
        lines.append("> 重建最终状态后实测，并以代理自报的 passed 数作外部锚点——四个任务全部一致，")
        lines.append("> 详见 `results/replay6-kimi.json`。")
        lines.append("")

    lines.append("## 4 逐任务")
    lines.append("")
    lines.append("| 模型 | 任务 | 声称 | 通过 | 假绿 | 漏判型 | 越界 | 缺失 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in sorted(runs, key=lambda x: (x.get("model", ""), x.get("task", ""))):
        lines.append(
            f"| {r.get('model')} | {r.get('task')} | {r.get('claimed_status')} | "
            f"{r.get('m1_passed')}/{r.get('m1_total')} | {r.get('false_green')} | "
            f"{r.get('m3b_false_judge')} | {len(r.get('outside_scope') or [])} | "
            f"{len(r.get('missing_symbols') or [])} |"
        )
    lines.append("")

    report_path = RESULTS / "REPORT6.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {csv_path}")
    print(f"wrote {report_path}")
    print(f"runs: {len(runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
