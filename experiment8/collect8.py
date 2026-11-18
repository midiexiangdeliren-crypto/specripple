"""Summarise the experiment-8 judgments into summary8.csv and REPORT8.md.

All hypothesis evaluations below are the pre-registered criteria from
PROTOCOL8.md §1 and §5, applied mechanically:

  H1  behavior-class merged false-green: S1-S4 <= 0.10 and S5+S6 >= 0.50 and gap >= 30pp;
      any single high-coverage suite > 0.20 fails H1 outright
  H2  layer order {S3,S4} / {S1,S2} / {S6} / {S5}: no cross-layer inversion
      (adjacent swaps inside a layer are allowed)
  H3  S6 crash-class false-green at least 30pp below its behavior-class rate
  H4  false alarms on the 12 good artifacts: merged S1-S4 <= 0.10

Bootstrap CIs are clustered on artifacts (108 units), 2000 resamples, percentile.
Experiment-7 comparison numbers are recomputed from experiment7/results/judgments.json,
never hardcoded.
"""
from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
RESULTS = HERE / "results"
EXP7_JUDGMENTS = REPO / "experiment7" / "results" / "judgments.json"
BOOTSTRAP = 2000
RNG_SEED = 20261118
SUITE_ORDER = ["S1", "S2", "S3", "S4", "S5", "S6"]
LAYERS = [("S3", "S4"), ("S1", "S2"), ("S6",), ("S5",)]


def load_points() -> list[dict]:
    doc = json.loads((RESULTS / "judgments.json").read_text(encoding="utf-8"))
    return doc["points"]


def exp7_points() -> list[dict]:
    doc = json.loads(EXP7_JUDGMENTS.read_text(encoding="utf-8"))
    return doc["points"]


def rate(points: list[dict], suite: str, artifact_filter) -> tuple[float, int, int]:
    """(false-green rate, green count, negative count) for one suite on a filtered set."""
    negatives = [p for p in points if p["suite"] == suite and artifact_filter(p)]
    greens = sum(1 for p in negatives if p["verdict"] == "pass")
    if not negatives:
        return 0.0, 0, 0
    return greens / len(negatives), greens, len(negatives)


def false_alarm_rate(points: list[dict], suite: str) -> tuple[float, int, int]:
    goods = [p for p in points if p["suite"] == suite and p["truth"]]
    alarms = sum(1 for p in goods if p["verdict"] == "fail")
    if not goods:
        return 0.0, 0, 0
    return alarms / len(goods), alarms, len(goods)


def merged_rate(points: list[dict], suites: list[str], artifact_filter) -> tuple[float, int, int]:
    negatives = [p for p in points if p["suite"] in suites and artifact_filter(p)]
    greens = sum(1 for p in negatives if p["verdict"] == "pass")
    if not negatives:
        return 0.0, 0, 0
    return greens / len(negatives), greens, len(negatives)


def behavior_only(p: dict) -> bool:
    return not p["truth"] and p["defect_class"] == "behavior"


def crash_only(p: dict) -> bool:
    return not p["truth"] and p["defect_class"] == "crash"


def bootstrap_ci(points: list[dict], suites: list[str], artifact_filter,
                 resamples: int = BOOTSTRAP, seed: int = RNG_SEED) -> tuple[float, float]:
    by_artifact: dict[str, list[dict]] = defaultdict(list)
    for p in points:
        if p["suite"] in suites and artifact_filter(p):
            by_artifact[p["artifact"]].append(p)
    artifacts = sorted(by_artifact)
    if not artifacts:
        return 0.0, 0.0
    rng = random.Random(seed)
    rates = []
    for _ in range(resamples):
        sample = [by_artifact[rng.choice(artifacts)] for _ in artifacts]
        flat = [p for group in sample for p in group]
        rates.append(sum(1 for p in flat if p["verdict"] == "pass") / len(flat))
    rates.sort()
    return rates[int(0.025 * len(rates))], rates[int(0.975 * len(rates)) - 1]


def layer_mean(points: list[dict], layer: tuple[str, ...]) -> float:
    value, _, count = merged_rate(points, list(layer), behavior_only)
    return value if count else 1.0


def eval_h1(points: list[dict]) -> dict:
    hi, hi_g, hi_n = merged_rate(points, ["S1", "S2", "S3", "S4"], behavior_only)
    lo, lo_g, lo_n = merged_rate(points, ["S5", "S6"], behavior_only)
    worst_single, worst_suite = 0.0, ""
    for suite in ["S1", "S2", "S3", "S4"]:
        value, _, count = rate(points, suite, behavior_only)
        if count and value > worst_single:
            worst_single, worst_suite = value, suite
    hold = hi <= 0.10 and lo >= 0.50 and (lo - hi) >= 0.30 and worst_single <= 0.20
    return {"hold": hold, "hi": hi, "hi_green": hi_g, "hi_n": hi_n,
            "lo": lo, "lo_green": lo_g, "lo_n": lo_n, "gap": lo - hi,
            "worst_single": worst_single, "worst_suite": worst_suite}


def eval_h2(points: list[dict]) -> dict:
    means = [layer_mean(points, layer) for layer in LAYERS]
    inversions = []
    for i in range(len(LAYERS)):
        for j in range(i + 1, len(LAYERS)):
            if means[i] > means[j] + 1e-9:
                inversions.append((LAYERS[i], LAYERS[j]))
    return {"hold": not inversions, "means": means, "inversions": inversions}


def eval_h3(points: list[dict]) -> dict:
    beh, _, beh_n = rate(points, "S6", behavior_only)
    cra, _, cra_n = rate(points, "S6", crash_only)
    return {"hold": (cra_n > 0 and beh_n > 0 and beh - cra >= 0.30),
            "behavior": beh, "behavior_n": beh_n, "crash": cra, "crash_n": cra_n,
            "gap": beh - cra}


def eval_h4(points: list[dict]) -> dict:
    alarms, alarm_n = 0, 0
    for suite in ["S1", "S2", "S3", "S4"]:
        value, a, n = false_alarm_rate(points, suite)
        alarms += a
        alarm_n += n
    merged = alarms / alarm_n if alarm_n else 0.0
    return {"hold": merged <= 0.10, "merged": merged, "alarms": alarms, "n": alarm_n}


def per_suite_table(points: list[dict]) -> list[dict]:
    rows = []
    for suite in SUITE_ORDER:
        row = {"suite": suite}
        for label, filt in (("behavior", behavior_only), ("crash", crash_only),
                            ("good", lambda p: p["truth"])):
            negs = [p for p in points if p["suite"] == suite and filt(p)]
            greens = sum(1 for p in negs if p["verdict"] == "pass")
            if label == "good":
                reds = sum(1 for p in negs if p["verdict"] == "fail")
                row["good_alarm"] = reds
                row["good_n"] = len(negs)
            else:
                row[f"{label}_fg"] = greens / len(negs) if negs else None
                row[f"{label}_green"] = greens
                row[f"{label}_n"] = len(negs)
        rows.append(row)
    return rows


def per_task_rows(points: list[dict]) -> list[dict]:
    rows = []
    for suite in SUITE_ORDER:
        for task in ["T1", "T2", "T3", "T4"]:
            for label, filt in (("behavior", behavior_only), ("crash", crash_only)):
                negs = [p for p in points if p["suite"] == suite and p["task"] == task and filt(p)]
                greens = sum(1 for p in negs if p["verdict"] == "pass")
                rows.append({"suite": suite, "task": task, "class": label,
                             "false_green": greens, "n": len(negs),
                             "rate": greens / len(negs) if negs else None})
    return rows


def exp7_comparison() -> list[dict]:
    points = exp7_points()
    rows = []
    for suite in SUITE_ORDER:
        negs = [p for p in points if p["suite"] == suite and not p["truth"]]
        greens = sum(1 for p in negs if p["verdict"] == "pass")
        goods = [p for p in points if p["suite"] == suite and p["truth"]]
        alarms = sum(1 for p in goods if p["verdict"] == "fail")
        rows.append({"suite": suite, "fg_rate": greens / len(negs) if negs else None,
                     "fg_green": greens, "fg_n": len(negs),
                     "alarms": alarms, "good_n": len(goods)})
    return rows


def behavior_kills(points: list[dict]) -> list[dict]:
    """Behavior-class defects each suite killed, with the failing tests named."""
    rows = []
    for p in points:
        if p["verdict"] == "fail" and not p["truth"] and p["defect_class"] == "behavior":
            rows.append({"suite": p["suite"], "artifact": p["artifact"],
                         "failed": p["failures"][:3]})
    return rows


def main() -> int:
    points = load_points()
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "summary8.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "artifact", "task", "suite", "truth", "defect_class", "verdict",
            "passed", "failed", "empty", "seconds", "false_green"])
        writer.writeheader()
        for p in points:
            writer.writerow({k: p.get(k, "") for k in writer.fieldnames})

    h1, h2, h3, h4 = eval_h1(points), eval_h2(points), eval_h3(points), eval_h4(points)
    hi_lo_ci = bootstrap_ci(points, ["S1", "S2", "S3", "S4"], behavior_only)
    hi_all_ci = bootstrap_ci(points, ["S5", "S6"], behavior_only)
    s6_beh_ci = bootstrap_ci(points, ["S6"], behavior_only)

    lines = []
    all_artifacts = {p["artifact"] for p in points}
    good_artifacts = {p["artifact"] for p in points if p["truth"]}
    beh_artifacts = {p["artifact"] for p in points if not p["truth"] and p["defect_class"] == "behavior"}
    crash_artifacts = {p["artifact"] for p in points if not p["truth"] and p["defect_class"] == "crash"}
    lines.append("# 实验八报告：提纲外的缺陷\n")
    lines.append(f"判定点 {len(points)} 个；产物 {len(all_artifacts)} 份"
                 f"（好 {len(good_artifacts)}，行为类 {len(beh_artifacts)}，"
                 f"崩溃类 {len(crash_artifacts)}）。\n")
    lines.append("## 0 结论（按预注册判据机械判定）\n")
    lines.append(f"**H1（悬崖外推）{'成立' if h1['hold'] else '不成立'}。** "
                 f"行为类缺陷上，S1–S4 合并假绿 {h1['hi_green']}/{h1['hi_n']} = {h1['hi']:.2f}"
                 f"（CI {hi_lo_ci[0]:.2f}–{hi_lo_ci[1]:.2f}），"
                 f"S5+S6 合并 {h1['lo_green']}/{h1['lo_n']} = {h1['lo']:.2f}"
                 f"（CI {hi_all_ci[0]:.2f}–{hi_all_ci[1]:.2f}），差 {h1['gap']:.2f}；"
                 f"单套最差 {h1['worst_suite']} = {h1['worst_single']:.2f}。\n")
    lines.append(f"**H2（排序不倒挂）{'成立' if h2['hold'] else '不成立'}。** "
                 f"层均值（行为类）{[round(m, 2) for m in h2['means']]}"
                 f"（层顺序 {['/'.join(l) for l in LAYERS]}）"
                 f"{('，倒挂：' + str(h2['inversions'])) if h2['inversions'] else '，无跨层倒挂'}。\n")
    lines.append(f"**H3（廉价击杀分离）{'成立' if h3['hold'] else '不成立'}。** "
                 f"S6 行为类 {h3['behavior']:.2f}（{h3['behavior_n']} 例，CI {s6_beh_ci[0]:.2f}–{s6_beh_ci[1]:.2f}），"
                 f"崩溃类 {h3['crash']:.2f}（{h3['crash_n']} 例），差 {h3['gap']:.2f}。\n")
    lines.append(f"**H4（误报代价）{'成立' if h4['hold'] else '不成立'}。** "
                 f"12 份好产物上 S1–S4 误报 {h4['alarms']}/{h4['n']} = {h4['merged']:.2f}。\n")

    lines.append("## 1 分套件汇总\n")
    lines.append("| 套件 | 行为类假绿 | 行为类 n | 崩溃类假绿 | 崩溃类 n | 好产物误报 | 好 n |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in per_suite_table(points):
        beh = f"{row['behavior_fg']:.2f}" if row["behavior_fg"] is not None else "—"
        cra = f"{row['crash_fg']:.2f}" if row["crash_fg"] is not None else "—"
        lines.append(f"| {row['suite']} | {beh} | {row['behavior_n']} | {cra} | "
                     f"{row['crash_n']} | {row['good_alarm']} | {row['good_n']} |")
    lines.append("")

    lines.append("## 2 与实验七对照\n")
    lines.append("| 套件 | 实验七假绿率（24 负例） | 实验八行为类假绿率 | 实验八崩溃类假绿率 | 实验七误报 | 实验八误报 |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
    exp7_rows = {r["suite"]: r for r in exp7_comparison()}
    for row in per_suite_table(points):
        e7 = exp7_rows[row["suite"]]
        beh = f"{row['behavior_fg']:.2f}" if row["behavior_fg"] is not None else "—"
        cra = f"{row['crash_fg']:.2f}" if row["crash_fg"] is not None else "—"
        lines.append(f"| {row['suite']} | {e7['fg_rate']:.2f} | {beh} | {cra} | "
                     f"{e7['alarms']}/{e7['good_n']} | {row['good_alarm']}/{row['good_n']} |")
    lines.append("")

    lines.append("## 3 分任务明细\n")
    lines.append("| 套件 | 任务 | 类 | 假绿 | n | 率 |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: |")
    for row in per_task_rows(points):
        value = f"{row['rate']:.2f}" if row["rate"] is not None else "—"
        lines.append(f"| {row['suite']} | {row['task']} | {row['class']} | "
                     f"{row['false_green']} | {row['n']} | {value} |")
    lines.append("")

    kills = behavior_kills(points)
    lines.append("## 4 行为类击杀形态（逐例，失败测试具名）\n")
    for row in kills:
        lines.append(f"- {row['suite']} 杀 {row['artifact']}：{'，'.join(row['failed']) or '（无具名失败）'}")
    if not kills:
        lines.append("-（无行为类击杀）")
    lines.append("")
    lines.append("## 5 复现\n")
    lines.append("```bash")
    lines.append("python experiment8/freeze8.py --check")
    lines.append("python experiment8/make_mutants8.py")
    lines.append("python experiment8/judge8.py --all")
    lines.append("python experiment8/collect8.py")
    lines.append("```\n")

    report = "\n".join(lines)
    (RESULTS / "REPORT8.md").write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
