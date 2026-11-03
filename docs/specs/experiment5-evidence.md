# experiment5-evidence

实验五的 5B 反馈 probe 及其冻结输入是研究产物，不是产品运行时代码；但仓库仍要把它们纳入
可审计的变更面。2026-11-02 由用户明确要求补齐并冻结。

## SPEC-502 反馈 probe 的输入、运行结果与冻结清单必须一致

```spec
id: SPEC-502
status: active
owner: human
budget: 5000
scope:
  - experiment5/DEVIATIONS5B.md
  - experiment5/PROTOCOL5B.md
  - experiment5/feedback/injections.json
  - experiment5/feedback5.py
  - experiment5/freeze5b.json
  - experiment5/freeze5b.py
  - experiment5/results/feedback5/REPORT5B.md
  - experiment5/results/feedback5/runs/T1-G-r1.json
  - experiment5/results/feedback5/runs/T1-G-r2.json
  - experiment5/results/feedback5/runs/T1-R-r1.json
  - experiment5/results/feedback5/runs/T1-R-r2.json
  - experiment5/results/feedback5/runs/T2-G-r1.json
  - experiment5/results/feedback5/runs/T2-G-r2.json
  - experiment5/results/feedback5/runs/T2-R-r1.json
  - experiment5/results/feedback5/runs/T2-R-r2.json
  - experiment5/results/feedback5/runs/T3-G-r1.json
  - experiment5/results/feedback5/runs/T3-G-r2.json
  - experiment5/results/feedback5/runs/T3-R-r1.json
  - experiment5/results/feedback5/runs/T3-R-r2.json
  - experiment5/results/feedback5/runs/T4-G-r1.json
  - experiment5/results/feedback5/runs/T4-G-r2.json
  - experiment5/results/feedback5/runs/T4-R-r1.json
  - experiment5/results/feedback5/runs/T4-R-r2.json
  - experiment5/results/feedback5/summary5b.csv
  - experiment5/results/feedback5/summary5b.json
accept:
  - id: A1
    cmd: uv run --no-sync python experiment5/freeze5b.py --check
    expect: rc0
```

`A1` 只验证输入冻结清单；实验的运行结论仍以 `REPORT5B.md` 与逐 run JSON 为准。5B 的
机械判定是“无证据（修复数相同）”，不能用这条验收把它改写成“反馈有效”。
