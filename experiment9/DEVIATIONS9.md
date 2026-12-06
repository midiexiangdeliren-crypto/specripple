# Deviations 9

| # | 时间 | 偏离 | 处置 |
| --- | --- | --- | --- |
| D1 | 2026-12-02 | 冒烟运行 T3-D-r1（第一批）作废：spec-kit 技能按正文指示调用 `apply_patch`，该工具在本机沙箱下被拒（"Access is denied"），agent 无法创建 `specs/` 目录，验收 0/11。根因是环境缺陷而非产品行为——shell 写文件正常，实验五批次因 agent 自行选用 shell 写入而未触发。 | 运行树已移入隔离根 `_trash/`；`run9.py` 对全部条件统一加 `-c include_apply_patch_tool=false`（协议 §7 F8），`D-noninteractive.txt` 补一句"apply_patch 不可用，用 shell 写文件"。重新冻结后重跑冒烟。 |
| D2 | 2026-12-02 | `run9.py` 未复用 `run5.run_turn`，而是复制其实现并加上述 flag。原因：`experiment5/run5.py` 被 `freeze5.json` 冻结，不允许修改；复制的 `run_turn` 除新增 `-c include_apply_patch_tool=false` 外与原实现逐行相同。 | `freeze9.json` 覆盖 `experiment9/run9.py` 与 `experiment5/run5.py` 两份文件，两侧漂移都能被 `--check` 拦下。 |
| D3 | 2026-12-02 | 第二次冒烟 T3-D-r1（重跑）作废，两个独立问题：①harness 误用无 pytest 的解释器启动，`gate5.py` 的隐藏验收全部 "No module named pytest"，0/11 是门禁崩溃而非产物缺陷（agent 实际已写出实现）；②协议 §5 预判"脚手架不含 .py"有误——`.specify/scripts/powershell/markdown_sections.py` 是 spec-kit 产品自带文件，被误报为越界。 | 处置：harness 解释器固定为仓库 `.venv`（带 pytest），`main()` 加前置守卫；M3 对全部条件机械排除 `.specify/`、`.agents/` 前缀（协议 §5 已改写为预先声明口径）。重新冻结后第三次冒烟。 |
