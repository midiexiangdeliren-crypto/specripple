# experiment9-evidence

实验九（同类型产品对照）把 GitHub Spec Kit 的完整 spec-driven 工作流放进实验五的同一把尺子：
同一底座、同一批任务、同一套隐藏验收、同一模型与宿主，对照 specripple 的"规格+门禁"（C）与
等价信息量的纯规格（B）。脚本与汇总是研究产物，不是产品运行时代码；但仓库要把它们纳入可审计
的变更面。2026-12-02 建立，开跑前冻结（`freeze9.json` 同时覆盖本实验输入与 `experiment5/`
的被依赖文件）。Spec Kit 版本钉在 `eab9f1649e25a3c73bbe3e58d4de6028c5875daf`。

## SPEC-901 同类型对照实验的输入、运行与汇总必须可复现

```spec
id: SPEC-901
status: active
owner: human
budget: 16000
textual: true
scope:
  - docs/specs/experiment9-evidence.md
  - experiment9/PROTOCOL9.md
  - experiment9/DEVIATIONS9.md
  - experiment9/run9.py
  - experiment9/collect9.py
  - experiment9/freeze9.py
  - experiment9/freeze9.json
  - experiment9/prompts9/D-noninteractive.txt
  - experiment9/prompts9/D-specify.txt
  - experiment9/prompts9/D-plan.txt
  - experiment9/prompts9/D-tasks.txt
  - experiment9/prompts9/D-implement.txt
  - experiment9/results/order.json
  - experiment9/results/summary9.csv
  - experiment9/results/REPORT9.md
  - experiment9/results/runs/T1-B-r1.json
  - experiment9/results/runs/T1-B-r2.json
  - experiment9/results/runs/T1-C-r1.json
  - experiment9/results/runs/T1-C-r2.json
  - experiment9/results/runs/T1-D-r1.json
  - experiment9/results/runs/T1-D-r2.json
  - experiment9/results/runs/T2-B-r1.json
  - experiment9/results/runs/T2-B-r2.json
  - experiment9/results/runs/T2-C-r1.json
  - experiment9/results/runs/T2-C-r2.json
  - experiment9/results/runs/T2-D-r1.json
  - experiment9/results/runs/T2-D-r2.json
  - experiment9/results/runs/T3-B-r1.json
  - experiment9/results/runs/T3-B-r2.json
  - experiment9/results/runs/T3-C-r1.json
  - experiment9/results/runs/T3-C-r2.json
  - experiment9/results/runs/T3-D-r1.json
  - experiment9/results/runs/T3-D-r2.json
  - experiment9/results/runs/T4-B-r1.json
  - experiment9/results/runs/T4-B-r2.json
  - experiment9/results/runs/T4-C-r1.json
  - experiment9/results/runs/T4-C-r2.json
  - experiment9/results/runs/T4-D-r1.json
  - experiment9/results/runs/T4-D-r2.json
accept:
  - id: A1
    cmd: python -m py_compile experiment9/run9.py experiment9/collect9.py experiment9/freeze9.py
    expect: rc0
  - id: A2
    cmd: python experiment9/freeze9.py --check
    expect: rc0
```

`A1` 验证三个脚本语法可编译；`A2` 核对冻结：`freeze9.json` 覆盖本实验全部输入
（协议、脚本、提示词）以及 `experiment5/` 的被依赖文件（底座、任务、提示词、隐藏验收、
门禁与 `run5.py`）——两侧任一漂移都会被 `--check` 拦下，运行结果作废。

与实验八的 `--dry-run` 无副作用原则一致，这里不把 `run9.py --dry-run` 设为验收命令：
它会刷新 `order.json`（内容确定性相同，但属于写副作用）。运行顺序由 `--all` 与
`--only` 路径产生并落盘，`collect9.py` 只从 `results/runs/*.json` 派生汇总，不允许手改 CSV。

判定规则在协议 §1 预注册：对比成立（C 假绿 ≤ D 假绿 − 1，或 C 的 M1 比 D 多 ≥ 2 条且无新
越界类型）/ 无差异（按路线图收缩条款）/ 竞品更强（如实报告）。合并参考（exp5+exp9 的 B/C，
n=4）只作参考，不进判定。

2026-12-02：冒烟发现本机沙箱拒绝 `apply_patch`（详见 `DEVIATIONS9.md` D1），处置为全条件
统一 `-c include_apply_patch_tool=false` 并重冻结；该偏离发生在任何正式运行之前。

2026-12-02：scope 目前只列已落盘的产物（冒烟 T3-D-r1）；其余 23 次运行结果、`summary9.csv`
与 `REPORT9.md` 在矩阵跑完后逐项补入 scope——E10 要求 scope 目标真实存在，产物未生成前
预列反而制造虚假债。补全后 scope 与实验八同构。
