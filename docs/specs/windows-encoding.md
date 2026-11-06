# windows-encoding

代码级条目层：只回答"这轮允许改哪段代码、怎么验"。与 `artifacts/REQ-*`
（决策与文档断言的历史）的分工见 `artifacts/rationale/RAT-005.md`。

主题背景：Windows 默认代码页 cp936，`subprocess.run(..., text=True)` 按 locale
解码。git 输出的是 UTF-8，于是带中文的 diff 变成乱码；hook 的 stdout 也按
cp936 写，宿主按 UTF-8 读管道就会崩。2026-10-28 修了四处解码点并给 hook 加了
流重配置，本轮把修复固定成可重跑的断言。

## SPEC-001 git 输出与 hook 决策不依赖宿主代码页

```spec
id: SPEC-001
status: active
owner: human
scope:
  - planctl/planctl.py#git_output
  - planctl/planctl.py#last_git_change
  - planctl/planctl.py#git_delta_loc
  - planctl/planctl.py#_hook_decide
  - planctl/planctl.py#cmd_hook
  - tools/planctl.py
  - planctl/tests/test_windows_encoding.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-001 planctl/tests/test_windows_encoding.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-001-r2 planctl/tests/test_windows_encoding.py
    expect: rc0
```

2026-11-02：P5.1 给 `_hook_decide` 增加了 accepted 配置参数，签名快照因此变化；本次用户明确要求
补 human-owned 规格并重新冻结，A2 固定这条回归面。

三处 git 调用显式 `encoding="utf-8"`；hook 在写任何字节前把 stdout/stderr 重配成
UTF-8，决策 JSON 用 `ensure_ascii=True`（纯 ASCII 按构造就是合法 UTF-8，任何宿主
locale 都读得动）。`tools/planctl.py` 是 `install-hooks` 生成的随仓库副本，必须与
`planctl/planctl.py` 逐字节一致，所以整文件纳入 scope。

断言的形状：`test_git_output_decodes_chinese_text` 只在非 UTF-8 宿主上会红，另外
两条跨平台可红——`test_git_output_pins_utf8_decoding_on_every_platform` 断言调用
本身带 `encoding="utf-8"`，`test_hook_decision_stays_ascii_when_the_reason_is_chinese`
让 deny 理由带上中文路径后要求 stdout 仍是纯 ASCII。三条都在修复前的 HEAD 版本上
实测过全红（cp936 管道的 `0xd6` 字节），修复后全绿。

## SPEC-002 v0.6.0 的版本与许可证事实一致

```spec
id: SPEC-002
status: active
owner: human
scope:
  - pyproject.toml
  - uv.lock
  - CHANGELOG.md
  - README.md
  - LICENSE
  - tests/test_release_state.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-002 tests/test_release_state.py -k license
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-002-a2 tests/test_release_state.py -k version
    expect: rc0
```

`uv.lock` 长期停在 0.2.0（工作区包版本），与 `pyproject.toml` 的 0.5.0 不一致，
任何测试都不看它，只有打开 lock 文件的人才看得见。CHANGELOG 的 v0.5.0 标题与
Fixed 段、README 的"状态"段同样是发版事实的一部分。`tests/test_release_state.py`
把三个版本号钉在一起：只改其中一处，accept 立刻红；README 与 CHANGELOG 的措辞
由本条目一并认领，避免"发版说明改了但没人审"。

2026-10-30 起许可证也是发版事实：根目录 `LICENSE` 为 MIT 全文，`pyproject.toml`
声明 `license = "MIT"`，README 指向它；测试同时断言三处都存在且一致。

2026-11-06 发布 v0.6.0：`pyproject.toml` 与 `uv.lock` 的工作区包版本一起从 0.5.0 改到 0.6.0，
CHANGELOG 顶部换成 `## v0.6.0 (2026-11-06)`，此前两个标着 unreleased 的段落改为
`bundled into v0.6.0`。同轮把一条 accept 拆成两条：A1 `-k license`、A2 `-k version`——
版本与许可证是两个独立事实，红了要能直接看出是哪一个。这样这次发布本身就是一次 exec 变更，
两个受保护文件（`pyproject.toml` / `uv.lock`）的改动因此有主，而不是靠"只是改文档"蒙混过去。

两个 accept 于 2026-10-28 起草并当场跑绿；冻结值与证据表分别见
`docs/specs/windows-encoding.lock.json` 与仓库根的 `REVIEW.md`。
