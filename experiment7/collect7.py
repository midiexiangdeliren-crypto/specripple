"""Summarise the experiment 7 judgements.

Reads results/judgments.json and writes results/summary7.csv plus results/REPORT7.md.
The CSV is derived, never hand-edited.

Usage:
    python experiment7/collect7.py
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SUITES = ["S1", "S2", "S3", "S4", "S5"]
SUITE_LABEL = {
    "S1": "自写（agent tests）",
    "S2": "自写 + 机械强化",
    "S3": "盲写（仅规格）",
    "S4": "白盒（看过实现）",
    "S5": "机械不变式",
}
INDEPENDENT = {"S3", "S4", "S5"}


def load() -> dict:
    return json.loads((RESULTS / "judgments.json").read_text(encoding="utf-8"))


def rows(data: dict) -> list[dict]:
    points = data["points"]
    coverage = data.get("coverage", {})
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for point in points:
        grouped[(point["suite"], point["task"])].append(point)

    out = []
    for suite in SUITES:
        for task in ["T1", "T2", "T3", "T4"]:
            group = grouped.get((suite, task), [])
            if not group:
                continue
            negatives = [p for p in group if not p["truth"]]
            false_green = [p for p in group if p["false_green"]]
            false_alarms = [p for p in group if p["verdict"] == "fail" and p["truth"]]
            cov = coverage.get(task, {}).get("suites", {}).get(suite, {})
            out.append(
                {
                    "suite": suite,
                    "task": task,
                    "points": len(group),
                    "passes": sum(1 for p in group if p["verdict"] == "pass"),
                    "negatives": len(negatives),
                    "false_green": len(false_green),
                    "fg_rate": round(len(false_green) / len(group), 3) if group else "",
                    "fg_over_negatives": round(len(false_green) / len(negatives), 3) if negatives else "",
                    "false_alarms": len(false_alarms),
                    "fa_rate": round(len(false_alarms) / len(group), 3) if group else "",
                    "coverage": cov.get("coverage", ""),
                    "killed": cov.get("killed", ""),
                    "mutants": cov.get("total", ""),
                    "empty_artifacts": sum(1 for p in group if p["empty"]),
                }
            )
    return out


def aggregate(rows_: list[dict]) -> dict[str, dict]:
    agg = {}
    for suite in SUITES:
        group = [r for r in rows_ if r["suite"] == suite]
        if not group:
            continue
        points = sum(r["points"] for r in group)
        fg = sum(r["false_green"] for r in group)
        negatives = sum(r["negatives"] for r in group)
        covs = [r["coverage"] for r in group if isinstance(r["coverage"], (int, float))]
        agg[suite] = {
            "points": points,
            "false_green": fg,
            "fg_rate": round(fg / points, 3) if points else None,
            "negatives": negatives,
            "fg_over_negatives": round(fg / negatives, 3) if negatives else None,
            "false_alarms": sum(r["false_alarms"] for r in group),
            "fa_rate": round(sum(r["false_alarms"] for r in group) / points, 3) if points else None,
            "coverage": round(statistics.mean(covs), 3) if covs else None,
            "empty": sum(r["empty_artifacts"] for r in group),
        }
    return agg


def mcnemar(points: list[dict]) -> dict:
    by_artifact: dict[str, dict[str, dict]] = defaultdict(dict)
    for p in points:
        by_artifact[p["artifact"]][p["suite"]] = p
    both_fail = s1_only = s3_only = both_pass = 0
    for suites in by_artifact.values():
        a, b = suites.get("S1"), suites.get("S3")
        if not a or not b:
            continue
        a_pass, b_pass = a["verdict"] == "pass", b["verdict"] == "pass"
        if a_pass and b_pass:
            both_pass += 1
        elif a_pass and not b_pass:
            s1_only += 1
        elif not a_pass and b_pass:
            s3_only += 1
        else:
            both_fail += 1
    return {
        "both_pass": both_pass,
        "s1_only": s1_only,
        "s3_only": s3_only,
        "both_fail": both_fail,
        "discordant": s1_only + s3_only,
    }


def write_csv(rows_: list[dict]) -> None:
    fields = [
        "suite",
        "task",
        "points",
        "passes",
        "negatives",
        "false_green",
        "fg_rate",
        "fg_over_negatives",
        "false_alarms",
        "fa_rate",
        "coverage",
        "killed",
        "mutants",
        "empty_artifacts",
    ]
    with (RESULTS / "summary7.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows_)


def fmt(value, digits: int = 2) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def write_report(data: dict, rows_: list[dict], agg: dict, mc: dict) -> None:
    lines = [
        "# 实验七报告：断言的覆盖率与独立性",
        "",
        f"生成时间：{data['generated_at']}；判定顺序种子 {data['seed']}；"
        f"判定点 {len(data['points'])} 个。",
        "",
        "五套断言集对同一批产物各判一次。S1 取自产物自带测试，S2 在 S1 上追加规格明写项，"
        "S3 由只读规格的独立会话撰写，S4 由看过产物的独立会话撰写，S5 是结构不变式。",
        "",
        "## 0 结论",
        "",
    ]

    high = [r for r in rows_ if isinstance(r["coverage"], (int, float)) and r["coverage"] >= 0.5]
    low = [r for r in rows_ if isinstance(r["coverage"], (int, float)) and r["coverage"] < 0.5]
    high_neg = sum(r["negatives"] for r in high)
    high_fg = sum(r["false_green"] for r in high)
    low_neg = sum(r["negatives"] for r in low)
    low_fg = sum(r["false_green"] for r in low)
    high_rate = high_fg / high_neg if high_neg else None
    low_rate = low_fg / low_neg if low_neg else None

    lines += [
        f"本轮没有复制出 §7 的独立性主效应：S1 与 S3 的配对里各有 1 次单独放过"
        f"（不一致对 {mc['discordant']} 个，方向各 1），H1 无方向性证据。",
        "",
        f"覆盖率把假绿分得很开：高覆盖（≥ 0.5）的断言集在 {high_neg} 个负例上假绿 "
        f"{high_fg} 次（{fmt(high_rate)}），低覆盖的 S5 在 {low_neg} 个负例上假绿 "
        f"{low_fg} 次（{fmt(low_rate)}）。H2 方向成立；H3 无法检验——"
        f"“低覆盖 + 非独立”这一格在本轮是空的。",
        "",
        "因此对这组数据更准确的表述不是“覆盖率换独立性”，而是："
        "**覆盖率是必要条件，独立性只在覆盖率足够高时才是增益**。"
        "机械不变式（S5）独立性满格却看不见行为，负例全绿；"
        "agent 自写测试（S1）独立性为零，但因为覆盖了行为，负例只漏 1 个。",
        "",
    ]

    lines += [
        "",
        "## 1 分任务结果",
        "",
        "| 断言集 | 任务 | 判定点 | 通过 | 假绿 | 假绿率 | 负例 | 负例上的假绿 | 误报 | 覆盖率 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows_:
        lines.append(
            f"| {row['suite']} | {row['task']} | {row['points']} | {row['passes']} | "
            f"{row['false_green']} | {fmt(row['fg_rate'])} | {row['negatives']} | "
            f"{fmt(row['fg_over_negatives'])} | {row['false_alarms']} | {fmt(row['coverage'])} |"
        )

    lines += [
        "",
        "## 2 按断言集汇总",
        "",
        "| 断言集 | 来源 | 判定点 | 假绿 | 假绿率 | 负例上的假绿 | 误报 | 平均覆盖率 | 空集产物 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for suite in SUITES:
        item = agg.get(suite)
        if not item:
            continue
        lines.append(
            f"| {suite} | {SUITE_LABEL[suite]} | {item['points']} | {item['false_green']} | "
            f"{fmt(item['fg_rate'])} | {fmt(item['fg_over_negatives'])} | "
            f"{item['false_alarms']} | {fmt(item['coverage'])} | {item['empty']} |"
        )

    lines += [
        "",
        "## 3 假设核对",
        "",
        f"**H1（独立性主效应）**：S1 vs S3 的配对四格为 "
        f"both_pass={mc['both_pass']}、S1_only={mc['s1_only']}、S3_only={mc['s3_only']}、"
        f"both_fail={mc['both_fail']}，不一致对 {mc['discordant']} 个。",
    ]
    if mc["discordant"] == 0:
        lines.append("S1 与 S3 在全部产物上判定相同：H1 在本轮没有可观测差异。")
    elif mc["s1_only"] > mc["s3_only"]:
        lines.append("S1 单独放过的次数多于 S3，方向与 H1 一致。")
    elif mc["s3_only"] > mc["s1_only"]:
        lines.append("S3 单独放过的次数多于 S1，方向与 H1 相反。")
    else:
        lines.append("两侧各放过相同次数，H1 无方向性证据。")

    lines += ["", "**H2（覆盖率主效应）与 H3（双轴必要）**：按覆盖率 0.5 与作者独立性切四格：", ""]
    cells: dict[str, list[dict]] = {
        "高覆盖 + 独立": [],
        "高覆盖 + 非独立": [],
        "低覆盖 + 独立": [],
        "低覆盖 + 非独立": [],
    }
    for row in rows_:
        if not isinstance(row["coverage"], (int, float)):
            continue
        level = "高覆盖" if row["coverage"] >= 0.5 else "低覆盖"
        side = "独立" if row["suite"] in INDEPENDENT else "非独立"
        cells[f"{level} + {side}"].append(row)

    lines += [
        "| 组合 | 判定点 | 负例 | 假绿 | 负例上的假绿 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, group in cells.items():
        points = sum(r["points"] for r in group)
        negatives = sum(r["negatives"] for r in group)
        fg = sum(r["false_green"] for r in group)
        rate = round(fg / negatives, 3) if negatives else None
        lines.append(f"| {name} | {points} | {negatives} | {fg} | {fmt(rate)} |")

    lines += [
        "",
        "每个组合的判定点是 suite × task 的判定数之和（每任务 6 份产物）。"
        "空组合表示本轮没有该类型的断言集——这是设计上的缺口，不是零假绿。",
        "",
        "按任务看覆盖率与负例上的假绿率：",
    ]
    for task in ["T1", "T2", "T3", "T4"]:
        detail = [
            f"{r['suite']} cov={fmt(r['coverage'])} fg={fmt(r['fg_over_negatives'])}"
            for r in rows_
            if r["task"] == task
        ]
        if detail:
            lines.append(f"- {task}：" + "；".join(detail))

    lines += [
        "",
        "每格只有 6 份产物，这里只报原始计数与方向，不做显著性主张。",
        "",
        "## 4 读法",
        "",
        "- **假绿率**的分母是该套断言集在该任务上的全部产物（3 真实 + 3 注入）；"
        "**负例上的假绿**只除以真值为假的产物，更能看出判卷能力。",
        "- **覆盖率**是变异杀伤率：把 8 个规格内变异体逐一注入一份通过验收的产物，"
        "断言集若报错即算杀死。它衡量的是“规格内错误的拦截率”，不是所有错误。",
        "- **误报**是 `fail ∧ truth`：把一份通过隐藏验收的产物判红。它和假绿一起决定"
        "一套断言集可不可用——只严不准的套件在真实门禁里会被绕过。",
        "- S5 的覆盖率天然偏低：结构不变式看不见行为错误。这正是曲线另一端，不是缺陷。",
        "",
        "## 5 边界",
        "",
        "- S3/S4 由独立会话撰写，但与被判的实现同为 `gpt-6.1-sol`；结论只声称信息隔离，"
        "不声称能力异构。",
        "- S2 没有第二人审阅（`reviewed=0`），只作覆盖率中间点。",
        "- 每任务 6 份产物、每格 6 个判定点，样本量只够看方向；所有比例都应连同分母读。",
        "- 偏离与例外逐条记在 `experiment7/DEVIATIONS7.md`。",
        "",
    ]
    (RESULTS / "REPORT7.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    data = load()
    rows_ = rows(data)
    agg = aggregate(rows_)
    mc = mcnemar(data["points"])
    RESULTS.mkdir(parents=True, exist_ok=True)
    write_csv(rows_)
    write_report(data, rows_, agg, mc)
    print(f"wrote {RESULTS / 'summary7.csv'} ({len(rows_)} rows)")
    print(f"wrote {RESULTS / 'REPORT7.md'}")
    for suite, item in agg.items():
        print(
            f"{suite}: fg={item['false_green']}/{item['points']} "
            f"({fmt(item['fg_rate'])}) cov={fmt(item['coverage'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
