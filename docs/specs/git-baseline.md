# git-baseline

"这轮哪些条目真的变了"与"删掉的条目还被谁指着"，都要从一个版本取（v0.6，2026-11-03）。

背景：所有命令都只读工作树。于是"哪些条目被改过"要靠人记；条目一旦删除，`impact` 直接报
`unknown artifact id`——而恰恰是删除，最需要知道谁还依赖它。设计全文见 `docs/development-plan.md` §3.4。

## SPEC-604 条目级差异与删除条目的旧图影响

```spec
id: SPEC-604
status: active
owner: human
budget: 400
scope:
  - src/specripple/gitbase.py
  - src/specripple/repo.py
  - src/specripple/cli.py
  - tests/test_gitbase.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-604 tests/test_gitbase.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-604-a2 tests/test_gitbase.py tests/test_cli.py
    expect: rc0
```

每条验收各带独立 `--basetemp`，且只跑自己那份测试：跑全量会把整个测试目录登记成 witness。

**`changes [--since REV]`**：`git diff --name-status REV -- artifacts` 映射回条目 id，分
`added` / `modified` / `deleted`。新增条目通常是 untracked，`git diff` 不会提它，因此并上
`git ls-files --others --exclude-standard -- artifacts`——漏掉"加了一条"会让这个命令在最常见的情形
上给出错误答案。`R`（rename）按"删一条 + 加一条"报，因为读者需要知道哪个 id 不再存在于旧路径。

**`impact <ID> --since REV`**：当前图里没有该 id 时，从 `REV` 取回原文，与当前条目一起送进
`compute_impact`。两半都是必需的：下游走旧条目的 `links`，上游走当前条目里 `depends-on` 它的反向边。
人读输出标注 `(deleted at REV; impact uses the baseline entry)`，JSON 增加
`"historical": {"rev": ..., "deleted": true}`；未删除时不出现该字段。

**边界**：不解析代码差异（那是 planctl 的变更集，两套不互相冒充）；不把 rename 当单一事件；
非 git 目录里 `changes` 退出 2（配置错误），`impact` 对存在的 id 行为不变。

八条回归在 `tests/test_gitbase.py`，其中"未改动树报空""删除后仍能算出上下游""非 git 目录退出 2"
三条是负向用例。

**2026-11-03 归属调整**：`src/specripple/cli.py` 从 SPEC-603 移交本条目（E10 一个文件一个 owner，
本轮 `changes` 与 `impact --since` 都落在命令面上）。按"命令面由最近一次修改它的条目拥有"处理。
