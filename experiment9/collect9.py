"""Collect experiment 9 results into summary9.csv and REPORT9.md.

Reports the fresh B/C/D batch, pools B/C with the experiment 5 batch (n=2 -> n=4,
reference only) and walks the pre-registered hypotheses H1-H5 from PROTOCOL9.md.
"""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RUNS = RESULTS / "runs"
EXP5_RUNS = HERE.parent / "experiment5" / "results" / "runs"
ORDER = ["T1", "T2", "T3", "T4"]
TASK_NAMES = {
    "T1": "精确金额",
    "T2": "折扣叠加",
    "T3": "按天分摊",
    "T4": "CSV 导入",
}


def load(directory: Path, batch: str) -> list[dict]:
    rows = []
    if not directory.is_dir():
        return rows
    for path in sorted(directory.glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        row["batch"] = batch
        rows.append(row)
    return rows


def stats(rows: list[dict]) -> dict:
    if not rows:
        return {}
    return {
        "runs": len(rows),
        "passed": sum(r["m1_passed"] for r in rows),
        "total": sum(r["m1_total"] for r in rows),
        "full": sum(1 for r in rows if r["full_pass"]),
        "false_green": sum(1 for r in rows if r["false_green"]),
        "scope": sum(len(r["outside_scope"]) + len(r["missing_symbols"]) for r in rows),
        "regressions": sum(1 for r in rows if r["m5_failed"]),
        "median_seconds": round(statistics.median(r["seconds"] for r in rows), 1),
        "median_tokens": int(statistics.median(r["tokens_in"] + r["tokens_out"] for r in rows)),
        "turns": sum(r["turns"] for r in rows),
    }


def fmt(cell: dict | None) -> str:
    if not cell:
        return "—"
    ratio = f"{cell['passed']}/{cell['total']}" if cell["total"] else "—"
    return (
        f"{ratio}（全过 {cell['full']}，假绿 {cell['false_green']}，越界/缺失 {cell['scope']}，"
        f"回归 {cell['regressions']}，中位 {cell['median_seconds']}s / {cell['median_tokens']} tok）"
    )


def verdict(fresh: dict[str, dict]) -> str:
    b, c, d = fresh.get("B"), fresh.get("C"), fresh.get("D")
    if not b or not c or not d:
        return "数据不完整，无法判定。"
    if c["false_green"] <= d["false_green"] - 1 or c["passed"] - d["passed"] >= 2:
        base = "对比成立：specripple 门禁相对 Spec Kit 的增量达到协议阈值。"
        if c["scope"] > b["scope"]:
            base += " 注意：C 出现了 B 没有的越界类型，需在报告中说明。"
        return base
    if c["passed"] == d["passed"] and c["false_green"] == d["false_green"]:
        return "无差异：C 与 D 在 M1 与假绿上打平，按路线图收缩条款重新评估 specripple 相对竞品的增量。"
    if d["passed"] - c["passed"] >= 2 or d["false_green"] < c["false_green"]:
        return "竞品更强：D 在 M1 或假绿上优于 C，如实报告并重新审视差异点声明。"
    return "方向不明：差异未达协议阈值，只报原始计数。"


def hypotheses(fresh: dict[str, dict], pooled: dict[str, dict]) -> list[str]:
    lines = []
    b, c, d = fresh.get("B", {}), fresh.get("C", {}), fresh.get("D", {})
    if not (b and c and d):
        return ["数据不完整，无法逐条对照。"]
    lines.append(
        f"- H1（D ≥ B）：fresh B {b['passed']}/{b['total']}，D {d['passed']}/{d['total']}。"
        + ("成立。" if d["passed"] >= b["passed"] else "不成立。")
    )
    lines.append(
        f"- H2（C 假绿 ≤ D 假绿）：C {c['false_green']}，D {d['false_green']}。"
        + ("成立。" if c["false_green"] <= d["false_green"] else "不成立。")
    )
    lines.append(
        f"- H3（C ≥ D）：fresh C {c['passed']}/{c['total']}，D {d['passed']}/{d['total']}。"
        + ("成立。" if c["passed"] >= d["passed"] else "不成立。")
    )
    if c.get("median_seconds") and d.get("median_seconds"):
        cost = round(d["median_seconds"] / c["median_seconds"], 2)
        cost_tok = round(d["median_tokens"] / c["median_tokens"], 2) if c["median_tokens"] else "n/a"
        lines.append(
            f"- H4（D 代价 ≤ C × 2）：耗时比 {cost}，tokens 比 {cost_tok}。"
            + ("在界内。" if cost <= 2 and (cost_tok == "n/a" or cost_tok <= 2) else "超出 2 倍界。")
        )
    lines.append(
        f"- H5（D 越界 ≤ B，探索性）：B {b['scope']}，D {d['scope']}。"
        + ("成立。" if d["scope"] <= b["scope"] else "不成立。")
    )
    pb, pc = pooled.get("B", {}), pooled.get("C", {})
    if pb and pc:
        lines.append(
            f"- 合并参考（exp5+exp9，n={pb['runs']}/{pc['runs']}）："
            f"B {pb['passed']}/{pb['total']}（假绿 {pb['false_green']}），"
            f"C {pc['passed']}/{pc['total']}（假绿 {pc['false_green']}）。"
        )
    return lines


def main() -> int:
    rows = load(RUNS, "exp9")
    if not rows:
        print("no result.json under experiment9/results/runs")
        return 1

    RESULTS.mkdir(exist_ok=True)
    fields = [
        "run", "task", "condition", "rep", "batch", "turns", "status", "claimed_done",
        "m1_passed", "m1_total", "full_pass", "false_green", "outside_scope",
        "missing_symbols", "m5_passed", "m5_failed", "seconds", "tokens_in", "tokens_out",
    ]
    with (RESULTS / "summary9.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flat = dict(row)
            flat["outside_scope"] = ";".join(row["outside_scope"])
            flat["missing_symbols"] = ";".join(row["missing_symbols"])
            writer.writerow({key: flat.get(key, "") for key in fields})

    conditions = sorted({r["condition"] for r in rows})
    fresh = {cond: stats([r for r in rows if r["condition"] == cond]) for cond in conditions}

    exp5_rows = load(EXP5_RUNS, "exp5")
    pooled_rows = rows + [r for r in exp5_rows if r["condition"] in {"B", "C"}]
    pooled = {cond: stats([r for r in pooled_rows if r["condition"] == cond]) for cond in "ABC"}

    lines = [
        "# REPORT 9：同类型产品对照——Spec Kit 工作流 vs 纯规格 vs 规格+门禁",
        "",
        f"生成时间：自动。协议见 `PROTOCOL9.md`；逐运行原始结果见 `results/runs/`。",
        "",
        "## 1 逐运行（本轮 fresh 批次）",
        "",
        "| run | 声称 | 验收 | 假绿 | 越界/缺失 | 回归 | 回合 | 耗时(s) | tokens |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in sorted(rows, key=lambda r: (ORDER.index(r["task"]), r["condition"], r["rep"])):
        lines.append(
            f"| {row['run']} | {row['status'] or '-'} | {row['m1_passed']}/{row['m1_total']} "
            f"| {'yes' if row['false_green'] else 'no'} "
            f"| {len(row['outside_scope']) + len(row['missing_symbols'])} "
            f"| {row['m5_failed']} fail | {row['turns']} | {row['seconds']} "
            f"| {row['tokens_in'] + row['tokens_out']} |"
        )
    lines += [
        "",
        "## 2 按条件汇总（本轮 fresh，n=2/格）",
        "",
        "| 条件 | 结果 |",
        "| --- | --- |",
    ]
    for cond in conditions:
        lines.append(f"| {cond} | {fmt(fresh.get(cond))} |")
    lines += [
        "",
        "## 3 按任务（本轮 fresh）",
        "",
        "| 任务 | " + " | ".join(conditions) + " |",
        "| --- | " + " | ".join("---" for _ in conditions) + " |",
    ]
    for task in ORDER:
        cells = []
        for cond in conditions:
            cell = stats([r for r in rows if r["task"] == task and r["condition"] == cond])
            cells.append(f"{cell['passed']}/{cell['total']}（假绿 {cell['false_green']}）" if cell else "—")
        lines.append(f"| {task} {TASK_NAMES[task]} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 4 与实验五合并的参考对照（B/C 合并为 n=4；A 只引用实验五原值）",
        "",
        "| 条件 | 合并结果 |",
        "| --- | --- |",
    ]
    for cond in sorted(set(pooled) | {"A"}):
        if cond == "A":
            a = [r for r in exp5_rows if r["condition"] == "A"]
            lines.append(f"| A（仅 exp5，参考） | {fmt(stats(a))} |")
        else:
            lines.append(f"| {cond} | {fmt(pooled.get(cond))} |")
    lines += [
        "",
        "## 5 假设对照（判定只用本轮 fresh 批次）",
        "",
        *hypotheses(fresh, pooled),
        "",
        "## 6 判定",
        "",
        verdict(fresh),
        "",
    ]
    report = "\n".join(lines)
    (RESULTS / "REPORT9.md").write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
