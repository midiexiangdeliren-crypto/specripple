# experiment8-evidence

实验八（提纲外的缺陷）检验实验七核心结论的外推性：把"出题权"从人工挑选的 8 变异体/任务
换成语义无关的随机变异器 + 差分探针，同一套 S1–S6 盲评判卷。脚本、探针、变异体与汇总
是研究产物，不是产品运行时代码；但仓库仍要把它们纳入可审计的变更面。2026-11-18 建立，
开跑前冻结（运行段先于生成、判定段先于判卷）。

## SPEC-801 提纲外缺陷池的输入、判定与汇总必须可复现

```spec
id: SPEC-801
status: active
owner: human
budget: 16000
textual: true
scope:
  - docs/specs/experiment8-evidence.md
  - experiment8/PROTOCOL8.md
  - experiment8/DEVIATIONS8.md
  - experiment8/freeze8.py
  - experiment8/freeze8-run.json
  - experiment8/freeze8-judge.json
  - experiment8/probes.json
  - experiment8/probe_runner.py
  - experiment8/make_mutants8.py
  - experiment8/judge8.py
  - experiment8/collect8.py
  - experiment8/mutants8.json
  - experiment8/results/order8.json
  - experiment8/results/summary8.csv
  - experiment8/results/judgments.json
  - experiment8/results/REPORT8.md
accept:
  - id: A1
    cmd: python -m py_compile experiment8/make_mutants8.py experiment8/probe_runner.py experiment8/judge8.py experiment8/collect8.py experiment8/freeze8.py
    expect: rc0
  - id: A2
    cmd: python experiment8/freeze8.py --stage run --check
    expect: rc0
  - id: A3
    cmd: python experiment8/freeze8.py --stage judge --check
    expect: rc0
  - id: A4
    cmd: python experiment8/make_mutants8.py --task T3 --quota-behavior 6 --quota-crash 2 --max-attempts 19 --dry-run
    expect: rc0
```

`A1` 验证五个脚本语法可编译；`A2`/`A3` 分别核对运行段与判定段冻结（行尾归一为 LF 后
哈希）；`A4` 验证变异生成的确定性：固定种子下重算 T3 的池（配额取池内实际数量，T3 池
耗尽于 6 行为 + 2 崩溃），必须与 `mutants8.json` 的记录一致。`--dry-run` 模式不写任何
文件——验收命令不允许有写副作用，否则 `mutants8.json` 的摘要在每轮评审间漂移。

探针是仪器不是判卷：`probes.json` 只含输入，真值 = 金标准产物的探针输出（生成时记录）。
它不属于 S1–S6 的任何一套，也不进入判卷，差分结论只用于缺陷分类（行为/崩溃/等价）。
报错信息文本不进比较——六套与规格都不钉报错文本，纯文案变异按等价剔除（D2）。

判定与汇总的原始记录：480 个判定点（12 好 + 68 注入 × 6 套）保留
`artifact / task / suite / truth / defect_class / verdict / failures`，汇总只从
`judgments.json` 派生，不允许手改 CSV。`summary8.csv` 每行一个判定点。

2026-11-18：偏离记录的编号断档（D5 跳到 D7）被修复为连续编号 D6/D7；文中无外部引用，
属于纯文档更正。冻结章随此规格变化重盖，判卷数据（`judgments.json`）与报告不受影响。

2026-11-18：偏离记录的编号断档（D5 跳到 D7）被修复为连续编号 D6/D7；文中无外部引用，
属于纯文档更正。冻结章随此规格变化重盖，判卷数据（`judgments.json`）与报告不受影响。
