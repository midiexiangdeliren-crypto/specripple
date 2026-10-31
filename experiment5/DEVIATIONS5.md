# Deviations 5

- 2026-10-30：`run5.py` 首次启动 `codex` 时，Windows `CreateProcess` 无法直接执行 npm 的
  `codex.cmd` 垫片（WinError 2），该次启动未产生任何 agent 输出、无运行结果。改为解析 npm 包内
  的 `vendor/x86_64-pc-windows-msvc/bin/codex.exe`（版本仍为 0.152.1），随后重新生成
  `freeze5.json` 再开始正式运行。此修复发生在任何一次完成的运行之前。
- 2026-10-30：首次 smoke 运行暴露两个与操纵无关的混淆因素：①agent 的 PowerShell 环境看不到 `python`，导致无法自测；②T1 裸 prompt 没写新函数名，agent 用了 `split_amount`/`convert_amount`，而验收按规格要求 `allocate`/`convert`，名称差异压过了语义差异。处理：给 agent 的 PATH 前置解释器目录；T1 prompt 明确两个函数名。随后重新生成 `freeze5.json` 并重跑 T1-A-r1（旧 smoke 结果作废，移到 `_trash`）。
- 2026-10-30：门禁的范围检查从"只查 `src/*.py`"扩到"仓库内全部非测试/文档/日志的 `.py`"
  （`_code_files`），避免 agent 把越界代码放到仓库根而 M3 记 0。扩大后重新生成
  `freeze5.json`；此前完成的 T1-A-r1 不再视为最终矩阵数据，正式跑矩阵时用 `--force` 重跑。
- 2026-10-30：T1-C 冒烟抓到门禁自身的一个误报。agent 写出的 `src/pricing/money.py` 带 UTF-8
  BOM（Windows/PowerShell 默认行为），CPython 能正常导入，隐藏验收 24/24 全过，但
  `missing_symbols` 以 `utf-8` 读取后 `ast.parse` 抛 SyntaxError，把两个实际存在的符号
  （`allocate`/`convert`）报成缺失，gate 因此判 FAIL。修复：该处改用 `utf-8-sig`；在同一棵
  运行树上复验 `missing=[]`、`outside=[]`。修复发生在正式矩阵之前，该次冒烟作废重跑。
- 2026-10-30：观察记录（不影响指标）：C 组冒烟第一轮在运行目录根部留下若干 0 字节文件
  （`int`、`str`、`list[int`、`tuple[int`、`exponent`），来自 agent 在 PowerShell 里执行
  `python -c` 时 `->`/泛型注解被当成重定向的解析意外。它们不是 `.py`，不计入 M3；正式报告只
  记录现象，不据此增减分数。
- 2026-10-30：`run5.py` 启动时先执行 `freeze5.py --check`，输入清单不匹配即退出码 2，避免在
  改了协议/夹具后误跑。该防护在正式矩阵前加入并重新冻结，不影响任何已完成的运行。
- 2026-10-30：用 `Start-Process` 分离进程启动矩阵后，首个回合（T2-C-r2）卡在
  `Reading additional input from stdin...` 超过 13 分钟未结束——分离进程的 stdin 不是
  `/dev/null`，codex 在等 EOF。已停止该轮，给 `run_turn` 的 `subprocess.run` 加
  `stdin=subprocess.DEVNULL`；没有产生任何完成的运行，重新冻结后重启矩阵（启动命令加 `-u`
  以便实时落盘日志）。
- 2026-10-31：复现性修补（运行结束后，不影响数据）：`freeze5.py` 的排除表只含 `.pytest-tmp`，
  没排除 `base/.pytest_cache`，冻结清单因此收了 5 个被 `.gitignore` 忽略的 pytest 缓存文件。
  在干净克隆里这些文件不存在，`--check` 会误报 MISMATCH。处理：把 `.pytest_cache` 加入排除表
  并重新生成 `freeze5.json`（45 → 40 条）；核对确认只删除这 5 条缓存，真实输入的 40 个哈希
  全部未变，矩阵与判定不受影响。
