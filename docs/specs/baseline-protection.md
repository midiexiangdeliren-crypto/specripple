# baseline-protection

断言集本身也要被冻结，否则"删掉一条断言"与"没有失败的断言"无法区分（v0.6，2026-11-03）。

背景：`verify` 每次都按*当前* `assertions.yaml` 判定。删掉一条断言、或把 `file_contains` 改松成
`file_exists`，verify 依然全绿——它回答的是"有没有失败"，不是"有没有被削弱"。第 4 条承诺的是后者
的可审查差异。设计全文见 `docs/development-plan.md` §3.3。

## SPEC-603 断言集冻结与弱化阻断

```spec
id: SPEC-603
status: active
owner: human
budget: 400
scope:
  - src/specripple/baseline.py
  - src/specripple/verify.py
  - src/specripple/report.py
  - tests/test_baseline.py
  - assertions.yaml
  - .specmap/assertions-baseline.json
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-603 tests/test_baseline.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-603-a2 tests/test_baseline.py tests/test_cli.py
    expect: rc0
```

每条验收各带独立 `--basetemp`：`review` 并发跑 accept，共用固定 basetemp 会互相踩。

验收只跑自己那份测试，不跑整个 `tests/`：`freeze` 会把 accept 收集到的测试文件登记成 witness，
一条"跑全量测试"的验收等于把整个测试目录冻进这条规格，之后任何测试改动都会要求人重新 `freeze`
一次（SPEC-601 最初的 A2 就撞了这个，E14 直接点名）。全量回归由 CI 与本仓库的 `--native-tests` 负责。

**基线**：`.specmap/assertions-baseline.json`，随仓库提交，含 `frozen_at` / `reason` 与两组断言。
身份是规范化字段元组（`checker/file/text/pattern/command/timeout`），不是行号——重排不算改。

**比对**：`added` 只打印；`removed` 与 `modified` 阻断并退出 1，打印旧值 → 新值。同一文件上把
`file_contains` 改松成 `file_exists` 会显示为一条 `modified`，而不是"删一条 + 加一条"——后者会掩盖
意图。唯一出口是 `verify --freeze-baseline --reason "…"`，理由写进基线。

**无基线**：不阻断（老项目继续能用），但打印 `pass_to_pass` 未受保护，`report` 判
`evidence-insufficient`。**基线损坏**：退出 2，不静默当作"没有基线"——损坏正是被改动过的样子。

**边界**：不判断断言强弱（工具无法知道语义）；不哈希断言指向的文件内容（那是执行断言的职责）；
不在 CI 自动重写基线（每次放宽都应是一条人写的提交）。

七条回归在 `tests/test_baseline.py`，覆盖未变/删除/改松/新增/重新冻结/无基线/损坏七种情形。

**2026-11-06 v0.6.0 发版**：`assertions.yaml` 里两条断言把版本号钉死成 `0.5.0`（CHANGELOG 标题与
`pyproject.toml` 的 `version`），发版时必然要改——那等于每次发版都用"发布"去削弱一次基线。
两条改为 semver 形状（`\d+\.\d+\.\d+`）：版本值本身不是要冻结的真值，"三处一致"才是，后者由
`tests/test_release_state.py` 钉住。改完 `verify` 立刻报 `modified` 并打印旧值 → 新值，用
`--freeze-baseline --reason "…"` 显式接受——这条路径第一次在真实发版上走通，而不是只在测试里。

同轮把 `assertions.yaml` 也纳入本条目的 scope：它是被冻结的对象本身，不能"改了但没有任何条目认领"。

**2026-11-03 归属调整**：`src/specripple/cli.py`、`src/specripple/report.py` 与 `tests/test_candidates.py`
从 SPEC-602 移交本条目。E10 要求一个文件只有一个 owner，而这两个文件在本轮才增加"基线漂移"的判定
分支；按"命令面与统一报告由最近一次修改它的条目拥有"处理，SPEC-602 只留下它真正拥有的状态模块。
先试过符号级 scope（`cli.py#verify` 之类），E11 会同时把 import 行和新增 helper 判成越界，
比整文件移交更容易藏东西，因此没有采用。

同日稍晚 `src/specripple/cli.py` 又移交给 SPEC-604（`changes` 与 `impact --since` 落在命令面上）。
本条目保留 `baseline.py` / `verify.py` / `report.py` / 基线文件——它们才是"断言集冻结"这件事本身。
