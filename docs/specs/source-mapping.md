# source-mapping

条目声明自己治理哪些代码与测试文件，`impact` 才能把影响集落成文件清单（v0.6，2026-11-03）。

背景：`impact` 原来只回答"哪些条目受影响"，不回答"要动哪些文件"。于是"影响集是候选集"这句产品主张在
落地时仍是半句——使用者拿到 `[REQ-003] depth 2 via ...` 之后还得自己去找代码，候选集无法复核。第 2 条
承诺的是 **impact 输出文件路径与证据**，证据指"这个文件被哪些条目声明为来源"，不是模型的推测。

设计全文见 `docs/development-plan.md` §3.1。

## SPEC-601 条目来源声明驱动 impact 的文件清单

```spec
id: SPEC-601
status: active
owner: human
budget: 400
scope:
  - src/specripple/models.py
  - src/specripple/detect.py
  - src/specripple/impact.py
  - src/specripple/index_build.py
  - tests/test_sources.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-601 tests/test_sources.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-601-a2 tests/test_sources.py tests/test_index.py tests/test_detect.py
    expect: rc0
```

每条验收各带独立 `--basetemp`：`review` 默认并发跑 accept，共用 `pytest.ini` 的固定 basetemp 会互相踩
（本条目第一次冻结时就是这么红的：串行 `freeze` 通过，并发 `review` 报 2 个 setup error）。

`sources` 是可选字段，写仓库根相对路径，重复声明去重并保留作者顺序。它是**声明**而非发现：工具不做
"这个文件实现了哪个条目"的推断，也不接受 glob（glob 会把文件清单变成一次检索结果，`via` 的证据
强度随之消失）。`impact` 的 JSON 增加每个节点的 `sources` 与顶层 `files`（`{path, via}`，范围是 root
与全部 impact 节点的并集），人读输出追加 `files (n)` 段。

两条诊断只作用于显式声明：

- **D7 `SOURCE_MISSING`（MEDIUM）**：声明的文件不存在。这是"文档过期"，人可以补。
- **D8 `SOURCE_OUT_OF_ROOT`（HIGH）**：绝对路径、盘符、`~` 或任何 `..` 段。声明逃出仓库根时，影响集
  在不同机器上指向不同内容，无法复核，因此直接拒绝解析而不是规范化。

边界：`sources` 不接进 `verify`（断言仍只认 `assertions.yaml` 与规格条目）；没有 `sources` 的项目
行为不变，`index.json` 仅多出空 `sources` 键。八条回归在 `tests/test_sources.py`，其中"无来源项目
输出不变"与"D8 不再重复报 D7"两条是负向用例。

**2026-11-03 调整**：`src/specripple/cli.py` 从本条目移出。SPEC-602 在同一轮给 CLI 增加
`candidates` / `report`，而 E10 要求一个文件只有一个 owner；本轮把命令面整体交给 SPEC-602，
本条目只保留它真正拥有解析与影响计算的五个文件。`impact` 的 `--record` 参数属于命令面，随之下移。
