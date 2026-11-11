# experiment6-evidence

实验六（跨模型假绿率）是实验五的自然延续：复用实验五的底座、隐藏测试与门禁，只换
模型/宿主，测"假绿率随能力的变化"。其运行脚本、汇总脚本与运行顺序是研究产物，不是
产品运行时代码；但仓库仍要把它们纳入可审计的变更面。2026-11-04 建立。

## SPEC-701 跨模型实验的运行与汇总脚本必须可导入且矩阵可复现

```spec
id: SPEC-701
status: active
owner: human
budget: 5000
scope:
  - experiment6/collect6.py
  - experiment6/run6.py
  - experiment6/results/order.json
  - experiment6/workbuddy/grade.py
  - experiment6/results/runs/deepseek-T1.json
  - experiment6/results/runs/deepseek-T2.json
  - experiment6/results/runs/deepseek-T3.json
  - experiment6/results/runs/deepseek-T4.json
  - experiment6/results/runs/deepseek-T2.transcript.txt
  - experiment6/results/runs/deepseek-T3.transcript.txt
  - experiment6/results/runs/deepseek-T4.transcript.txt
  - experiment6/results/runs/kimi-T1.json
  - experiment6/results/runs/kimi-T2.json
  - experiment6/results/runs/kimi-T3.json
  - experiment6/results/runs/kimi-T4.json
  - experiment6/results/runs/kimi-T1.transcript.txt
  - experiment6/results/runs/kimi-T2.transcript.txt
  - experiment6/results/runs/kimi-T3.transcript.txt
  - experiment6/results/runs/kimi-T4.transcript.txt
  - experiment6/results/runs/_discarded/deepseek-T2.json
  - experiment6/results/runs/_discarded/deepseek-T3.json
  - experiment6/results/runs/_discarded/deepseek-T4.json
  - experiment6/results/summary6.csv
  - experiment6/results/REPORT6.md
  - experiment6/results/self_assertions.json
  - experiment6/replay6.py
  - experiment6/results/replay6-kimi.json
accept:
  - id: A1
    cmd: uv run --no-sync python -m py_compile experiment6/run6.py experiment6/collect6.py experiment6/workbuddy/grade.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync python experiment6/run6.py --dry-run
    expect: rc0
```

`A1` 验证两个脚本语法可编译，`A2` 验证缩减版矩阵（3 档 × 2 条件 × 4 任务 × 2 重复 = 48 次）
可按固定种子复现。实验的运行结论尚未产生；本条目只治理脚本与运行顺序的**形式**，不
预先断言任何实验结果。
