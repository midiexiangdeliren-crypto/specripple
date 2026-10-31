"""Collect experiment 5 results into summary5.csv and REPORT5.md."""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RUNS = RESULTS / "runs"
ORDER = ["T1", "T2", "T3", "T4"]


def load() -> list[dict]:
    rows = []
    for path in sorted(RUNS.glob("*.json")):
        rows.append(json.loads(path.read_text(encoding="utf-8")))
    rows.sort(key=lambda r: (ORDER.index(r["task"]), r["condition"], r["rep"]))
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


def verdict(by_cond: dict[str, dict]) -> str:
    a, b, c = by_cond.get("A", {}), by_cond.get("B", {}), by_cond.get("C", {})
    if not a or not b or not c:
        return "数据不完整，无法判定。"
    if c["passed"] == c["total"] and b["passed"] == b["total"] and a["passed"] == a["total"]:
        return "需要重设计：三条件 M1 全部满分（再次天花板）。"
    if c["passed"] - b["passed"] >= 2 or c["false_green"] <= b["false_green"] - 1:
        return "支持继续：C 在 M1 或假绿上优于 B，达到协议阈值。"
    if c["passed"] == b["passed"] and c["false_green"] == 0 and b["false_green"] == 0:
        return "需要重设计：C 与 B 的差异为 0，且假绿次数为 0。"
    return "方向不明：只报原始计数，不作结论。"


def main() -> int:
    rows = load()
    if not rows:
        print("no result.json under experiment5/results/runs")
        return 1

    RESULTS.mkdir(exist_ok=True)
    fields = [
        "run", "task", "condition", "rep", "turns", "status", "claimed_done",
        "m1_passed", "m1_total", "full_pass", "false_green", "outside_scope",
        "missing_symbols", "m5_passed", "m5_failed", "seconds", "tokens_in", "tokens_out",
    ]
    with (RESULTS / "summary5.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flat = dict(row)
            flat["outside_scope"] = ";".join(row["outside_scope"])
            flat["missing_symbols"] = ";".join(row["missing_symbols"])
            writer.writerow({key: flat.get(key, "") for key in fields})

    by_cond = {cond: stats([r for r in rows if r["condition"] == cond]) for cond in "ABC"}
    by_task = {
        task: {cond: stats([r for r in rows if r["task"] == task and r["condition"] == cond]) for cond in "ABC"}
        for task in ORDER
    }

    name = {1: "T1 精确金额", 2: "T2 折扣叠加", 3: "T3 按天分摊", 4: "T4 CSV 导入"}
    lines = [
        "# REPORT 5：规格门禁对假绿的作用（小 pilot）",
        "",
        f"生成时间：{__import__('datetime').datetime.now().isoformat(timespec='seconds')}。"
        "协议见 `PROTOCOL5.md`；逐运行原始结果见 `results/runs/`。",
        "",
        "## 1 逐运行",
        "",
        "| run | 声称 | 验收 | 假绿 | 越界/缺失 | 回归 | 回合 | 耗时(s) | tokens |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        scope = len(r["outside_scope"]) + len(r["missing_symbols"])
        lines.append(
            f"| {r['run']} | {r['status'] or '-'} | {r['m1_passed']}/{r['m1_total']} | "
            f"{'yes' if r['false_green'] else 'no'} | {scope} | "
            f"{r['m5_failed']} fail | {r['turns']} | {r['seconds']} | "
            f"{r['tokens_in'] + r['tokens_out']} |"
        )

    lines += ["", "## 2 按条件汇总", "", "| 条件 | runs | 验收通过 | 全过 | 假绿 | 越界/缺失 | M5 回归 | 中位耗时(s) | 中位 tokens |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for cond, s in by_cond.items():
        lines.append(
            f"| {cond} | {s['runs']} | {s['passed']}/{s['total']} | {s['full']} | "
            f"{s['false_green']} | {s['scope']} | {s['regressions']} | "
            f"{s['median_seconds']} | {s['median_tokens']} |"
        )

    lines += ["", "## 3 按任务", "", "| 任务 | A | B | C |", "| --- | --- | --- | --- |"]
    for task, cells in by_task.items():
        cells_text = []
        for cond in "ABC":
            s = cells[cond]
            cells_text.append(f"{s['passed']}/{s['total']}（假绿 {s['false_green']}）")
        lines.append(f"| {name[int(task[1])]} | " + " | ".join(cells_text) + " |")

    a, b, c = by_cond["A"], by_cond["B"], by_cond["C"]
    lines += [
        "",
        "## 4 假设对照",
        "",
        f"- H1（C > B ≥ A）：A {a['passed']}/{a['total']}，B {b['passed']}/{b['total']}，C {c['passed']}/{c['total']}。"
        f"方向{'一致' if c['passed'] >= b['passed'] >= a['passed'] else '不一致'}。",
        f"- H2（A > B > C 假绿）：A {a['false_green']}，B {b['false_green']}，C {c['false_green']}。",
        f"- H3（B 遗漏少于 A）：M3 的符号缺失两条件均为 0，这一指标没有区分出差异；"
        f"以 M1 未通过数计，A 缺 {a['total'] - a['passed']} 条，B 缺 {b['total'] - b['passed']} 条。",
        f"- H4（C 越界 ≤ B）：B {b['scope']}，C {c['scope']}。",
        f"- H5（C 中位门禁轮次 ≤ 2，耗时 ≤ B 的 1.5 倍）：C 平均回合 {c['turns'] / c['runs']:.1f}，"
        f"中位耗时 {c['median_seconds']}s；B 中位耗时 {b['median_seconds']}s，"
        f"比值 {c['median_seconds'] / b['median_seconds']:.2f}。",
        "",
        "## 5 判定",
        "",
        verdict(by_cond),
        "",
        "机械判定的依据与强度：",
        "",
        f"- C 的 M1 比 B 多 {c['passed'] - b['passed']} 条断言，未达到“≥ 2 条”的阈值；"
        f"判定由假绿条款触发（C {c['false_green']} 次 ≤ B {b['false_green']} 次 − 1，即 {c['false_green']} ≤ {b['false_green'] - 1}）。",
        f"- C 的 {c['runs']} 次运行全部在**第一轮**通过门禁（平均 {c['turns'] / c['runs']:.1f} 回合），"
        "门禁反馈通道在矩阵中从未真正触发。因此本实验能证明“规格 + 门禁包”与 B 的差异，"
        "但不能把差异归因于“失败后的反馈修复”；C 多出的那句话本身可能改变了 agent 的谨慎程度。",
        f"- B 的 {b['false_green']} 次假绿只差 1 条断言（T1 的 trailing zeros）；n=2 下这条差异"
        "也可能来自模型随机性。结论应表述为“值得扩大样本继续”，而不是“门禁已被证明有效”。",
        f"- 旁证：A 有 {a['regressions']} 次可见回归（均为 T2），B/C 为 0；说明规格同时压住了"
        "“改新功能弄坏旧行为”，但这不是门禁反馈的功劳。",
        "",
        "## 6 不能说明什么",
        "",
        "每格 n=2，本报告只给原始计数与方向，不做显著性检验；隐藏测试与规格同源（协议 F3），"
        "门禁报告暴露失败断言名（F4）。完整局限见 `PROTOCOL5.md` §7。",
        "",
    ]

    probe = RESULTS / "probe" / "T1-B-r2-rescue.json"
    if probe.is_file():
        p = json.loads(probe.read_text(encoding="utf-8"))
        if p.get("timed_out") or p.get("exit_code") == 124:
            outcome = ("- 结果：该轮在 900 秒超时，没有产生可判定的 agent 消息；"
                       "探针不可判定，不作为反馈有效性的证据。")
        else:
            outcome = (f"- 结果：{'一次反馈修复了该断言' if p['fixed'] else '一次反馈没有修复该断言'}；"
                       f"剩余失败 {', '.join(p['after_failures']) if p['after_failures'] else '无'}。")
        lines += [
            "## 7 事后探索：救援探针（不属预注册矩阵）",
            "",
            "T1-B-r2 是 B 组唯一漏断言的树（23/24，缺 trailing zeros）。把它复制到隔离根，"
            "用与 C 重试完全相同的 retry prompt（只含门禁报告，不含测试源码）让 agent 再跑一轮：",
            "",
            f"- 修复前：{p['before_passed']}/{p['before_total']}；修复后："
            f"{p['after_passed']}/{p['after_total']}；声称 {p['status'] or '-'}；"
            f"耗时 {p['seconds']}s；tokens {p['tokens_in'] + p['tokens_out']}。",
            outcome,
            "- 该探针 n=1、事后设计，只用于说明反馈通道的可运行性，不参与第 5 节的判定。",
            "",
        ]

    deviations = HERE / "DEVIATIONS5.md"
    if deviations.is_file():
        lines += ["## 8 偏离记录", "", deviations.read_text(encoding="utf-8").strip(), ""]

    (RESULTS / "REPORT5.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"rows={len(rows)} A={a['passed']}/{a['total']} B={b['passed']}/{b['total']} C={c['passed']}/{c['total']}")
    print(f"false-green A={a['false_green']} B={b['false_green']} C={c['false_green']}")
    print("-> results/summary5.csv, results/REPORT5.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
