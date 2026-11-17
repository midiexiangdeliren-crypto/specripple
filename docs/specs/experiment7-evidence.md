# experiment7-evidence

实验七（断言来源梯度）把"判卷权"当作自变量：同一份产物由 5 套来源不同的断言集各判一次，
测假绿率与变异杀伤率。脚本、断言集、变异体与汇总是研究产物，不是产品运行时代码；但仓库
仍要把它们纳入可审计的变更面。2026-11-16 建立，开跑前冻结。

## SPEC-702 断言来源矩阵的输入、判定与汇总必须可复现

```spec
id: SPEC-702
status: active
owner: human
budget: 9000
scope:
  - docs/specs/experiment7-evidence.md
  - experiment7/PROTOCOL7.md
  - experiment7/DEVIATIONS7.md
  - experiment7/freeze7.py
  - experiment7/freeze7-run.json
  - experiment7/freeze7-judge.json
  - experiment7/run7.py
  - experiment7/judge7.py
  - experiment7/collect7.py
  - experiment7/mutants.json
  - experiment7/prompts/Bv.txt
  - experiment7/suites/S2/appendix_T1.py
  - experiment7/suites/S2/appendix_T2.py
  - experiment7/suites/S2/appendix_T3.py
  - experiment7/suites/S2/appendix_T4.py
  - experiment7/suites/S3/T1.py
  - experiment7/suites/S3/T2.py
  - experiment7/suites/S3/T3.py
  - experiment7/suites/S3/T4.py
  - experiment7/suites/S4/T1.py
  - experiment7/suites/S4/T2.py
  - experiment7/suites/S4/T3.py
  - experiment7/suites/S4/T4.py
  - experiment7/suites/S6/T1.py
  - experiment7/suites/S6/T2.py
  - experiment7/suites/S6/T3.py
  - experiment7/suites/S6/T4.py
  - experiment7/prompts/S6.txt
  - experiment7/make_s6.py
  - experiment7/results/s6-logs/T1-last.txt
  - experiment7/results/s6-logs/T2-last.txt
  - experiment7/results/s6-logs/T3-last.txt
  - experiment7/results/s6-logs/T4-last.txt
  - experiment7/results/order.json
  - experiment7/results/summary7.csv
  - experiment7/results/judgments.json
  - experiment7/results/REPORT7.md
  - experiment7/results/runs/T1-Bv-r1.json
  - experiment7/results/runs/T1-Bv-r2.json
  - experiment7/results/runs/T1-Bv-r3.json
  - experiment7/results/runs/T2-Bv-r1.json
  - experiment7/results/runs/T2-Bv-r2.json
  - experiment7/results/runs/T2-Bv-r3.json
  - experiment7/results/runs/T3-Bv-r1.json
  - experiment7/results/runs/T3-Bv-r2.json
  - experiment7/results/runs/T3-Bv-r3.json
  - experiment7/results/runs/T4-Bv-r1.json
  - experiment7/results/runs/T4-Bv-r2.json
  - experiment7/results/runs/T4-Bv-r3.json
accept:
  - id: A1
    cmd: python -m py_compile experiment7/run7.py experiment7/judge7.py experiment7/collect7.py experiment7/freeze7.py
    expect: rc0
  - id: A2
    cmd: python experiment7/run7.py --dry-run
    expect: rc0
  - id: A3
    cmd: python experiment7/freeze7.py --stage judge --check
    expect: rc0
```

`A1` 验证四个脚本语法可编译；`A2` 验证 12 次运行的顺序可按固定种子复现，且
`freeze7-run.json` 与当前输入一致；`A3` 单独核对判定段冻结（行尾归一为 LF 后哈希）。

冻结分两段：运行段覆盖协议、`run7.py`、`prompts/Bv.txt`、复用的任务提示词、
`experiment5/base` 与四份任务规格；判定段覆盖 `judge7.py` / `collect7.py`、`mutants.json`、
S1–S5 的实现与 `experiment5/hidden`。分段的理由见协议 §10：变异体需要一份真实产物作
宿主，只能在运行结束后确定；假设与判定规则仍在任何运行之前写定。

判定与汇总的原始记录：每个判定点保留 `artifact / suite / task / truth / verdict / seconds`，
汇总只从 `judgments.json` 派生，不允许手改 CSV。`summary7.csv` 至少 20 行（4 任务 ×
5 套断言集）。
