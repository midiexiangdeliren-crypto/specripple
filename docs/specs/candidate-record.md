# candidate-record

影响集必须落成可追踪的决定，统一报告必须区分"通过"与"证据不足"（v0.6，2026-11-03）。

背景：`impact` 的候选集只在终端里活一次。下一轮对话、下一次提交、换个人接手，都答不出"上次那些候选
哪些改了、哪些看过确认不用改、哪些根本没看"。README 把三态写成流程纪律，工具却没有地方记它——纪律
靠自觉就等于没有。设计全文见 `docs/development-plan.md` §3.2。

## SPEC-602 候选三态落盘与统一报告

```spec
id: SPEC-602
status: active
owner: human
budget: 400
scope:
  - src/specripple/candidates.py
  - tests/test_candidates.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-602 tests/test_candidates.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-602-a2 tests/test_candidates.py tests/test_cli.py
    expect: rc0
```

每条验收各带独立 `--basetemp`：`review` 并发跑 accept，共用固定 basetemp 会互相踩（SPEC-601 首次
冻结时已撞过一次）。

**落盘**：`.specmap/candidates.json`，只存决定、不存推导。三态固定为 `changed` / `checked` /
`unconfirmed`，缺省 `unconfirmed`，`note` 记录人的解释，`at` 记录状态最后变化的日期。重跑
`impact --record` 不重置已有决定；`--set` 只接受这三个状态，未知 id、未知状态、空 note 都退出 2。

**判定优先级（固定，不含判断）**：`failed`（detect 有 CRITICAL/HIGH，或 verify 有失败）→
`evidence-insufficient`（无记录、存在 `unconfirmed`、记录里有已不存在的条目、verify 不可用）→
`passed`。顺序是刻意的：硬失败先报；只有在没有硬失败时才用"证据不足"阻止"全绿"被读成"全覆盖"。

**边界**：不把状态从代码 diff 推断出来（改了文件不等于覆盖了条目）；不存时间线（版本库的职责）；
不写进 `.specmap.json`（索引可重建，决定不可重建）。`report` 的两种非通过结论都退出 1，用 `--json`
区分。

八条回归在 `tests/test_candidates.py`，其中"再次 record 不重置决定""已消失候选计入总数而不被丢弃"
"无记录时判 evidence-insufficient 而非 passed"三条是负向用例。

**2026-11-03 归属调整**：`src/specripple/cli.py`、`src/specripple/report.py` 与 `tests/test_candidates.py`
已移交 SPEC-603（断言基线保护）。E10 要求一个文件只有一个 owner，而这两个文件在那一轮又增加了基线
漂移判定；按"命令面与统一报告由最近一次修改它的条目拥有"处理。本条目保留 `candidates.py`——
状态模型本身，不再随命令面漂移。
