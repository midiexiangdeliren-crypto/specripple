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
  - experiment6/freeze6.py
  - experiment6/freeze6.json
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
    cmd: uv run --no-sync python -m py_compile experiment6/run6.py experiment6/collect6.py experiment6/freeze6.py experiment6/workbuddy/grade.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync python experiment6/run6.py --dry-run
    expect: rc0
  - id: A3
    cmd: uv run --no-sync python experiment6/freeze6.py --check
    expect: rc0
```

`A1` 验证四个脚本语法可编译，`A2` 验证缩减版矩阵（3 档 × 2 条件 × 4 任务 × 2 重复 = 48 次）
可按固定种子复现，`A3` 验证 `freeze6.json` 与当前输入一致（哈希前把 CRLF 归一为 LF，避免
Windows 检出算出不同摘要）。下一次矩阵开跑前必须先过 A3。

2026-11-11：补上冻结件并把边界写清。2026-11-04 的 8 次运行发生在没有 `freeze6.json` 的
状态下，矩阵也与协议不一致（8 次 vs 48/128、只有 A 条件、每格 n=1、宿主为 workbuddy 而
非协议表格里的 dsh）。这些偏离逐条记在 `experiment6/DEVIATIONS6.md`；A3 只保护**下一次**
运行，不追认那 8 次，本条目也不为它们的 H1–H4 结论背书。
