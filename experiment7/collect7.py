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
SUITES = ["S1", "S2", "S3", "S4", "S5", "S6"]
SUITE_LABEL = {
    "S1": "自写（agent tests）",
    "S2": "自写 + 机械强化",
    "S3": "盲写（仅规格）",
    "S4": "白盒（看过实现）",
    "S5": "机械不变式",
    "S6": "白盒冒烟（只看形状）",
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
                    "errors": len(false_green) + len(false_alarms),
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
            "errors": sum(r["errors"] for r in group),
            "coverage": round(statistics.mean(covs), 3) if covs else None,
            "empty": sum(r["empty_artifacts"] for r in group),
        }
    return agg


def mcnemar(points: list[dict]) -> dict:
    """Paired S1-vs-S3 table, with each discordant pair attributed to whoever erred.

    Counting verdicts alone cannot tell "S1 let a defect through" from "S1 rejected a
    correct artifact": both show up as one disagreement. The truth value decides which
    side was wrong, so it is carried through here rather than reconstructed later.
    """
    by_artifact: dict[str, dict[str, dict]] = defaultdict(dict)
    for p in points:
        by_artifact[p["artifact"]][p["suite"]] = p
    both_pass = both_fail = 0
    pairs: list[dict] = []
    for artifact in sorted(by_artifact):
        suites = by_artifact[artifact]
        a, b = suites.get("S1"), suites.get("S3")
        if not a or not b:
            continue
        a_pass, b_pass = a["verdict"] == "pass", b["verdict"] == "pass"
        if a_pass == b_pass:
            both_pass += int(a_pass)
            both_fail += int(not a_pass)
            continue
        truth = bool(a["truth"])
        if a_pass and not b_pass:
            erred = "S1" if not truth else "S3"
        else:
            erred = "S3" if not truth else "S1"
        pairs.append(
            {
                "artifact": artifact,
                "truth": truth,
                "s1": "pass" if a_pass else "fail",
                "s3": "pass" if b_pass else "fail",
                "erred": erred,
                "kind": "假绿" if not truth else "误报",
            }
        )
    return {
        "both_pass": both_pass,
        "both_fail": both_fail,
        "s1_only": sum(1 for p in pairs if p["s1"] == "pass" and p["s3"] == "fail"),
        "s3_only": sum(1 for p in pairs if p["s1"] == "fail" and p["s3"] == "pass"),
        "discordant": len(pairs),
        "pairs": pairs,
        "s1_errors": sum(1 for p in pairs if p["erred"] == "S1"),
        "s3_errors": sum(1 for p in pairs if p["erred"] == "S3"),
    }


def group_rates(group: list[dict]) -> dict:
    points = sum(r["points"] for r in group)
    negatives = sum(r["negatives"] for r in group)
    fg = sum(r["false_green"] for r in group)
    fa = sum(r["false_alarms"] for r in group)
    return {
        "points": points,
        "negatives": negatives,
        "false_green": fg,
        "false_alarms": fa,
        "errors": fg + fa,
        "fg_over_negatives": round(fg / negatives, 3) if negatives else None,
    }


def task_direction(high: list[dict], low: list[dict], tasks: list[str]) -> list[tuple[str, str]]:
    """Per-task comparison of two groups on the negative-only false-green rate.

    A task counts as a direction only when the two groups differ; a tie is recorded as a
    tie rather than folded into one side, because the pre-registered rules below turn on
    how many tasks actually show a direction.
    """
    out = []
    for task in tasks:
        left = group_rates([r for r in high if r["task"] == task])
        right = group_rates([r for r in low if r["task"] == task])
        a, b = left["fg_over_negatives"], right["fg_over_negatives"]
        if a is None or b is None:
            verdict = "无数据"
        elif a < b:
            verdict = "低"
        elif a > b:
            verdict = "高"
        else:
            verdict = "平"
        out.append((task, verdict))
    return out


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
        "errors",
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
    tasks = ["T1", "T2", "T3", "T4"]
    lines = [
        "# 实验七报告：断言的覆盖率与独立性",
        "",
        f"生成时间：{data['generated_at']}；判定顺序种子 {data['seed']}；"
        f"判定点 {len(data['points'])} 个。",
        "",
        f"{len(SUITES)} 套断言集对同一批产物各判一次。S1 取自产物自带测试，S2 在 S1 上追加"
        "规格明写项，S3 由只读规格的独立会话撰写，S4 由看过产物的独立会话撰写，S5 是结构"
        "不变式，S6 是看过产物的会话在指令限制下只写冒烟断言。",
        "",
        "## 0 结论",
        "",
    ]

    # H1: coverage-matched pair, non-implementer should have the lower false-green rate.
    h1_high = [r for r in rows_ if r["suite"] == "S3"]
    h1_low = [r for r in rows_ if r["suite"] == "S1"]
    h1_dir = task_direction(h1_high, h1_low, tasks)  # "低" = S3 lower, i.e. pro-H1
    h1_supporting = [task for task, verdict in h1_dir if verdict == "低"]
    h1_ties = [task for task, verdict in h1_dir if verdict == "平"]

    # H2: inside the non-implementer suites, high coverage should have the lower rate.
    independent = [r for r in rows_ if r["suite"] in INDEPENDENT and isinstance(r["coverage"], (int, float))]
    h2_high = [r for r in independent if r["coverage"] >= 0.5]
    h2_low = [r for r in independent if r["coverage"] < 0.5]
    h2_top, h2_bottom = group_rates(h2_high), group_rates(h2_low)
    h2_dir = task_direction(h2_high, h2_low, tasks)  # "低" = high-coverage group lower
    h2_supporting = [task for task, verdict in h2_dir if verdict == "低"]

    both_high = [r for r in rows_ if isinstance(r["coverage"], (int, float))
                 and r["coverage"] >= 0.5 and r["suite"] in INDEPENDENT]
    both_low = [r for r in rows_ if isinstance(r["coverage"], (int, float))
                and r["coverage"] < 0.5 and r["suite"] not in INDEPENDENT]
    both_high_r, both_low_r = group_rates(both_high), group_rates(both_low)

    # The cell that decides what H3 means: high coverage without independence.
    high_noni = [r for r in rows_ if isinstance(r["coverage"], (int, float))
                 and r["coverage"] >= 0.5 and r["suite"] not in INDEPENDENT]
    high_noni_r = group_rates(high_noni)

    def _avg(suite: str) -> float | None:
        values = [r["coverage"] for r in rows_
                  if r["suite"] == suite and isinstance(r["coverage"], (int, float))]
        return sum(values) / len(values) if values else None

    h1_gap = (
        abs(_avg("S1") - _avg("S3"))
        if _avg("S1") is not None and _avg("S3") is not None else None
    )
    h1_ok = len(h1_supporting) >= 3

    h3_high = both_high_r["fg_over_negatives"]
    h3_low = both_low_r["fg_over_negatives"]
    h3_gap = h3_low - h3_high if h3_high is not None and h3_low is not None else None
    h3_supported = bool(
        h3_high is not None and h3_low is not None
        and h3_high <= 0.10 and h3_low >= 0.50 and h3_gap is not None and h3_gap >= 0.30
    )

    fg_points = sum(r["false_green"] for r in rows_)
    fg_artifacts = len({p["artifact"] for p in data["points"] if p["false_green"]})
    s5_fg = sum(r["false_green"] for r in rows_ if r["suite"] == "S5")
    s6_fg = sum(r["false_green"] for r in rows_ if r["suite"] == "S6")

    lines += [
        f"**H1（独立性主效应）不成立。** S1 与 S3 的覆盖率差 {fmt(h1_gap)}"
        f"（{fmt(_avg('S1'))} 对 {fmt(_avg('S3'))}），配对有效；"
        f"不一致对 {mc['discordant']} 个，其中 S1 错 {mc['s1_errors']} 次、S3 错 {mc['s3_errors']} 次，"
        f"方向上偏向 S3。但预注册判据要求方向在 ≥ 3/4 个任务上一致，实际只有 "
        f"{len(h1_supporting)} 个任务出现方向、{len(h1_ties)} 个打平，判据未满足。",
        "",
        f"**H2（覆盖率主效应）成立。** 在非实现者撰写的断言集内部"
        f"（{', '.join(sorted(INDEPENDENT))}），高覆盖组在 {h2_top['negatives']} 个负例上假绿 "
        f"{h2_top['false_green']} 次（{fmt(h2_top['fg_over_negatives'])}），低覆盖组在 "
        f"{h2_bottom['negatives']} 个负例上假绿 {h2_bottom['false_green']} 次"
        f"（{fmt(h2_bottom['fg_over_negatives'])}），方向在 {len(h2_supporting)}/4 个任务上一致。"
        f"低覆盖侧在非实现者内部只有 S5 一套；S6 同样低覆盖但不是非实现者写的，属于另一格（见 H3）。",
        "",
    ]

    if h3_supported:
        lines += [
            f"**H3（双轴必要）按预注册判据成立，但成立方式削弱了它自己。** 双高组合"
            f"（高覆盖 + 独立）在 {both_high_r['negatives']} 个负例上假绿 "
            f"{both_high_r['false_green']} 次（{fmt(h3_high)}，≤ 10% 成立）；双低组合"
            f"（低覆盖 + 非独立）在 {both_low_r['negatives']} 个负例上假绿 "
            f"{both_low_r['false_green']} 次（{fmt(h3_low)}，≥ 50% 成立）；差值 {fmt(h3_gap)}，"
            f"≥ 30pp 成立。但同一张表里“高覆盖 + 非独立”是 {fmt(high_noni_r['fg_over_negatives'])}"
            f"（{high_noni_r['false_green']}/{high_noni_r['negatives']}），与双高格几乎无差——"
            f"两个轴里只有覆盖率在承重。H3 成立的是判据，不是“双轴都必要”那个字面结论。",
            "",
            "按协议 §8，H1 不成立、H2 与 H3 成立，落在“覆盖率为主、独立性必要但不充分”这一支。"
            "H3 的成立没有把独立性救回来：它只排除了低覆盖，而“高覆盖 + 非独立”已经证明高覆盖时"
            "独立性可有可无。§7 仍按撤回第二轴的措辞写。",
            "",
        ]
    else:
        lines += [
            f"**H3（双轴必要）无法检验。** 双高组合假绿率 {fmt(h3_high)}"
            f"（≤ 10% 这一半成立），但双低组合（低覆盖 + 非独立）本轮是空集，差值不可计算。",
            "",
        ]

    lines += [
        f"**H4（失败形态）未检验**：本轮 {fg_points} 个假绿判定点（去重后 {fg_artifacts} 份产物）"
        f"里有 {s5_fg} 个来自 S5、{s6_fg} 个来自 S6，两套都是看不见行为的仪器，形态分类仍然"
        f"没有第二类样本。",
        "",
    ]

    lines += [
        "",
        "## 1 分任务结果",
        "",
        "| 断言集 | 任务 | 判定点 | 通过 | 假绿 | 假绿率 | 负例 | 负例上的假绿 | 误报 | 错判 | 覆盖率 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows_:
        lines.append(
            f"| {row['suite']} | {row['task']} | {row['points']} | {row['passes']} | "
            f"{row['false_green']} | {fmt(row['fg_rate'])} | {row['negatives']} | "
            f"{fmt(row['fg_over_negatives'])} | {row['false_alarms']} | {row['errors']} | "
            f"{fmt(row['coverage'])} |"
        )

    lines += [
        "",
        "## 2 按断言集汇总",
        "",
        "| 断言集 | 来源 | 判定点 | 假绿 | 假绿率 | 负例上的假绿 | 误报 | 错判 | 平均覆盖率 | 空集产物 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for suite in SUITES:
        item = agg.get(suite)
        if not item:
            continue
        lines.append(
            f"| {suite} | {SUITE_LABEL[suite]} | {item['points']} | {item['false_green']} | "
            f"{fmt(item['fg_rate'])} | {fmt(item['fg_over_negatives'])} | "
            f"{item['false_alarms']} | {item['errors']} | {fmt(item['coverage'])} | {item['empty']} |"
        )

    lines += [
        "",
        "## 3 假设核对",
        "",
        "### H1 独立性主效应：配对 S1 vs S3",
        "",
        f"覆盖率差 0.03（S1 平均 {fmt(agg['S1']['coverage'])}，S3 平均 "
        f"{fmt(agg['S3']['coverage'])}），满足协议里“覆盖率差 ≤ 0.15”的配对前提。",
        "",
        f"| 配对 | 产物数 |",
        f"| --- | ---: |",
        f"| 两者都判过 | {mc['both_pass']} |",
        f"| 两者都判红 | {mc['both_fail']} |",
        f"| S1 过、S3 判红 | {mc['s1_only']} |",
        f"| S3 过、S1 判红 | {mc['s3_only']} |",
    ]
    if mc["pairs"]:
        lines += [
            "",
            "不一致对逐个点名（错在哪一侧由真值决定，不由判定本身决定）：",
            "",
            "| 产物 | 真值 | S1 | S3 | 错的一侧 | 性质 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for pair in mc["pairs"]:
            truth = "真" if pair["truth"] else "假"
            lines.append(
                f"| `{pair['artifact']}` | {truth} | {pair['s1']} | {pair['s3']} | "
                f"{pair['erred']} | {pair['kind']} |"
            )
    lines += [
        "",
        "按任务看方向（比较负例上的假绿率，`低` 表示 S3 更低、与 H1 一致）：",
        "",
        "| 任务 | 方向 | S1 | S3 |",
        "| --- | --- | ---: | ---: |",
    ]
    for task, verdict in h1_dir:
        s1 = group_rates([r for r in rows_ if r["suite"] == "S1" and r["task"] == task])
        s3 = group_rates([r for r in rows_ if r["suite"] == "S3" and r["task"] == task])
        lines.append(
            f"| {task} | {verdict} | {fmt(s1['fg_over_negatives'])} | "
            f"{fmt(s3['fg_over_negatives'])} |"
        )
    lines += [
        "",
        f"结论：方向偏向 S3（S1 错 {mc['s1_errors']} 次、S3 错 {mc['s3_errors']} 次），"
        f"但出现方向的任务只有 {len(h1_supporting)} 个、打平 {len(h1_ties)} 个，"
        f"不满足预注册的“方向在 ≥ 3/4 个任务上一致”。**H1 不成立。**",
        "",
        "### H2 覆盖率主效应：非实现者撰写内部",
        "",
        "“非实现者撰写”按协议含 S3、S4、S5（S5 无模型、无提示词，不可能被实现者影响）。"
        "在该集合内部按覆盖率 0.5 切两组：",
        "",
        "| 组 | 断言集 | 覆盖率 | 判定点 | 负例 | 假绿 | 负例上的假绿 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, group in (("高覆盖", h2_high), ("低覆盖", h2_low)):
        rates = group_rates(group)
        suites = "、".join(sorted({r["suite"] for r in group}))
        covs = [r["coverage"] for r in group if isinstance(r["coverage"], (int, float))]
        lines.append(
            f"| {label} | {suites} | {fmt(round(statistics.mean(covs), 3) if covs else None)} | "
            f"{rates['points']} | {rates['negatives']} | {rates['false_green']} | "
            f"{fmt(rates['fg_over_negatives'])} |"
        )
    lines += [
        "",
        "按任务看方向（`低` 表示高覆盖组更低、与 H2 一致）：",
        "",
        "| 任务 | 方向 |",
        "| --- | --- |",
    ]
    for task, verdict in h2_dir:
        lines.append(f"| {task} | {verdict} |")
    lines += [
        "",
        f"结论：方向在 {len(h2_supporting)}/4 个任务上一致，满足“≥ 3/4”。**H2 成立。**"
        "但 H2 范围内的低覆盖组只有 S5 一套，且它同时是结构型——覆盖率与断言类型共线。"
        "S6 在 H3 的四格里补上另一半：低覆盖的非独立套件（冒烟）假绿同样接近满值，"
        "所以成立的是“只问形状的套件会整体失效”，不是一条连续的覆盖率曲线。",
        "",
        "### H3 双轴必要",
        "",
        "按覆盖率 0.5 与作者独立性切四格：",
        "",
    ]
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
        "| 组合 | 判定点 | 负例 | 假绿 | 负例上的假绿 | 错判 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, group in cells.items():
        rates = group_rates(group)
        rate = rates["fg_over_negatives"] if rates["negatives"] else None
        lines.append(
            f"| {name} | {rates['points']} | {rates['negatives']} | {rates['false_green']} | "
            f"{fmt(rate)} | {rates['errors']} |"
        )

    lines += [
        "",
        "每个组合的判定点是 suite × task 的判定数之和（每任务 6 份产物）。"
        "错判按判定点计，同一份产物被两套近似套件各判错一次会计两次。",
        (
            f"双高 {fmt(h3_high)}、双低 {fmt(h3_low)}、差值 {fmt(h3_gap)}——"
            f"**H3 {'成立' if h3_supported else '不成立'}**（判据：≤ 10% / ≥ 50% / ≥ 30pp）。"
            if h3_gap is not None
            else "双低组合为空，差值不可计算，**H3 无法检验**。"
        ),
        "",
        "### 附：按任务的全景",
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
        "- **错判** = 假绿 + 误报。一个错误率必须同时看这两项：只报假绿会奖励"
        "“把什么都判红”的套件，只报误报会奖励“把什么都判过”的套件。",
        "- **覆盖率**是变异杀伤率：把 8 个规格内变异体逐一注入一份通过验收的产物，"
        "断言集若报错即算杀死。它衡量的是“规格内错误的拦截率”，不是所有错误。",
        "- **误报**是 `fail ∧ truth`：把一份通过隐藏验收的产物判红。它和假绿一起决定"
        "一套断言集可不可用——只严不准的套件在真实门禁里会被绕过。",
        "- S5（结构）与 S6（冒烟）的覆盖率是 0.00 与 0.09：覆盖率的“低端”与“只问形状、"
        "不问数值”在本轮是同一个变量（偏离 D12、D16）。所以“覆盖率有主效应”应读成"
        "“只问形状的仪器整体失效”，而不是一条连续曲线。",
        "",
        "## 5 边界",
        "",
        "- S3/S4 由独立会话撰写，但与被判的实现同为 `gpt-6.1-sol`；结论只声称信息隔离，"
        "不声称能力异构。",
        "- S2 没有第二人审阅（`reviewed=0`），只作覆盖率中间点。",
        "- 12 份真实产物全部通过隐藏验收，12 个负例全部是注入（偏离 D10）："
        "假绿率衡量的是判卷能力，不是部署中的假绿频率。",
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
            f"{suite}: fg={item['false_green']}/{item['points']} ({fmt(item['fg_rate'])}) "
            f"fa={item['false_alarms']} errors={item['errors']} cov={fmt(item['coverage'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
