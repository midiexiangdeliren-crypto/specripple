# gate-portability

门禁自身在 CI 与跨平台环境下的确定性，以及变更入口的两处收口（v0.5.1）。

背景：2026-10-28 首次真实 CI 运行三处红——macOS 上多项目发现顺序随文件系统变化、
`verify` 的归档校验脚本在浅克隆里找不到历史提交、`review` 写出的 REVIEW.md 又被下一次
`check` 判成越界改动。三处都不是"规则判错"，而是门禁把自己的输出或平台差异当成了事实。

## SPEC-101 门禁在多项目与 CI 上的判定与平台无关

```spec
id: SPEC-101
status: active
owner: human
budget: 3000
scope:
  - planctl/planctl.py
  - planctl/tests/test_planctl.py
  - planctl/tests/test_accept_isolation.py
  - planctl/tests/test_accept_tail.py
  - .github/workflows/ci.yml
  - tests/test_selfcheck.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101 planctl/tests/test_planctl.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a2-20261102 planctl/tests/test_change.py planctl/tests/test_spec.py
    expect: rc0
  - id: A3
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a3-20261102 planctl/tests/test_evidence.py
    expect: rc0
  - id: A4
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a4 planctl/tests/test_planctl.py -k collect_probe
    expect: rc0
  - id: A5
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a5 planctl/tests/test_planctl.py -k ci_runs
    expect: rc0
  - id: A6
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a6 tests/test_selfcheck.py
    expect: rc0
  - id: A7
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a7 planctl/tests/test_accept_isolation.py
    expect: rc0
  - id: A8
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-101-a8 planctl/tests/test_accept_tail.py
    expect: rc0
```

2026-11-02：用户明确要求补齐 L0 事务、accepted 证据门与白名单 runner 的人类规格并重新冻结。
A2/A3 把本轮所有产品测试纳入同一条目；`budget: 3000` 覆盖多文件事务与规格接入的机械增量。

A2 原先是一条命令跑四个测试文件，在默认 120s accept 预算下会超时（实测 137.6s），
于是按文件拆成 A2/A3：一条验收的时间必须落在默认预算内，否则 `freeze`/`review`
每次都要靠人再加 `--accept-timeout` 才能通过，那等于把门禁的可用性交给命令行参数。

2026-11-03：E13 的 collect-only 探针原来直接把 `--collect-only -q --rootdir=.` 追加到验收命令上，
于是当验收命令自带 `--basetemp=X` 时，探针也拿到 `X`——而 pytest 在 session 开始时**清空** basetemp，
正在跑的那次验收的目录被删掉，表现为"本来全绿、却多出 1 个 session error"。它只在并发 `review`
下出现（首次观测是 SPEC-101/A2 在 `--jobs 4` 时红、单独跑绿），因此很容易被误当成偶发。
现在探针把 basetemp 改成 `X-collect`，隔离到自己的目录（A4）。

2026-11-06：CI 的 `govern` 作业此前只跑 `review`（没有 `--native-tests`）与 `check --level l2`
（没有 `--require-accepted`），等于"门禁装好了但没接电"：accept 跑了，却没有任何一步要求证据
新鲜完整。现在两步都接上，`--require-accepted` 让"本轮 review 没跑/没跑完"直接变红。CI 是否真的
带这两个参数由 A5 钉住——从工作流里删掉一个 flag，作业依旧全绿，这正是"断言被删"的同一种失败，
所以用同样的办法对待。`specripple report` 故意不进 CI：它还判候选覆盖，而本仓库不维护候选记录，
放进去只会每次都 `evidence-insufficient`。

`discover_projects` 现在对遍历顺序排序：`os.walk` 返回的是文件系统偏好的顺序（APFS 是插入序、
ext4 常常是目录序），不排序会让 findings 和它们的 `project::path` 前缀在笔记本与 CI 之间漂移。
这条不是风格问题——测试按索引取第一条 finding，报告顺序不稳定就等于报告不可 diff。

CI 的 `govern` 作业改为 `fetch-depth: 0`：`verify` 里的 `tools/check_archive_checksums.py`
用 `git show 1dd3103` 取归档原文，浅克隆下必然 exit 2，而这正是本作业在 10-28 变红的第一因。

2026-11-11：原生 oracle 从 `planctl/tests` 扩到全仓 `pytest -q`。11-06 接上的 `--native-tests`
只跑门禁自己的套件，`tests/` 里的产品回归仍在 E16 视野之外；现在 302 tests、约 78s，仍在默认
120s 单条验收预算内。A6 用 `tests/test_selfcheck.py` 钉住 CI 与 README 的调用串一致——两处
各说一套时，作业依旧全绿，属于同一种"断言被删"的失败。

`budget: 600` 是显式声明：本轮同时删掉了 `test_planctl.py` 里 161 行重复粘贴的测试块
（同一批 `run_hook` 与 5 个测试被贴了两遍，后一份静默覆盖前一份），删除量远超"语义变化量"。
按 `PLAN-spec-first.md` §6.3，机械性删除必须在一个被人审过的条目里申请额度，不能靠命令行绕过。

2026-11-17：11-03 那条只修了**探针**与验收共用 basetemp。验收与验收之间仍在共用
`addopts` 里那个固定的 `.pytest-tmp`，而 pytest 进入时清空 basetemp，于是后一条命令删掉
前一条的 `tmp_path` 树——同一个根因，高一层。表现和 11-03 一模一样：全绿时 305 tests，
出问题时 "276 errors in 22.57s"，紧接着重跑又绿，所以三次里只有一次被当成真的。区别是
这次不在测试里，而在 `run_accept`：它现在给每条命令生成
`.pytest-tmp-planctl-<pid>-<ns>`，经 `PYTEST_ADDOPTS` 注入并在命令结束后清理。命令里显式
写的 `--basetemp` 仍然优先（pytest 在 argv 之前应用 `PYTEST_ADDOPTS`），所以十条早已各自
命名目录的验收一字未改。固定路径本身不能删：Windows 沙箱下 pytest 写不了系统临时目录。
A7 用替身钉住「两次调用拿到不同路径」「不传参数时不注入」「已有的 `PYTEST_ADDOPTS` 不被
覆盖」三点；真正的判据是并发——修复前四条 accept 同时跑必然互删，修复后四条同时通过，
但这个检查要起四个真 pytest 进程，留在手工侧。

2026-11-18：失败验收从今天起自带输出尾部。动机不是假设——两天里两次 `review` 呈现同一
签名（一波验收 setup 级成片 error、数十 errors in seconds、立刻重跑全绿），而证据包只存
状态和一行摘要，`describe_run` 只留最后一行，第一次红现场的错误文本在任何人想看之前就丢了。
不可归因的失败不是证据，是传闻。现在 `_run_one` 在失败时截取 `output_tail`（最后 60 行、
8000 字符封顶、截断必标注），`evidence_document` 把它写进条目的 `tails`，REVIEW 第 2.1 段
渲染全文；绿跑不写任何额外字段，快照体量与输出长度解耦（E18 预算因此不受输出量影响）。
A8 钉六点：尾部保尾舍头、字符封顶、短输出不加标记、失败才捕获、快照只对失败条目写
`tails`、REVIEW 渲染尾部。

尾部功能当天就完成了自己的使命：重跑评审时 SPEC-102/A2 与 SPEC-604/A2 先后失败，REVIEW
2.1 段给出了完整现场——宿主的批量删除守卫（safe-delete shim）在 pytest 清理 basetemp 时
走回收站，Windows IFileOperation 报 "Some operations were aborted"，守卫 fail-closed 抛
OSError，整条验收 setup 级成片 error。这就是 11-17 与 11-18 两次"不可归因的红"的根因：
上一轮留下的 basetemp 由 pytest 在 session 开始时并发清理，十几个 trash 操作同时进行被
Windows 中止。修复分两层：`collect_evidence` 在启动任何命令**前**顺序预清理所有显式
`--basetemp`（每个删除单独进行，守卫不再看到并发）；`run_accept` 的 finally 也清理命令
自名的 basetemp，残留不再跨轮积累。所有清理经 `_rmtree_quietly`——守卫抛错只当警告，
清理失败无害，评审崩溃有害。

## SPEC-102 变更入口只读前后不一致的部分

```spec
id: SPEC-102
status: active
owner: human
budget: 800
scope:
  - planctl/planctl.py#is_code_path
  - planctl/tests/test_change.py
  - planctl/planctl.py#PROSE_SUFFIXES
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-102 planctl/tests/test_change.py
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-102-r2 planctl/tests/test_change.py
    expect: rc0
  - id: A3
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-102-tex planctl/tests/test_change.py -k "tex or prose_is_not_code"
    expect: rc0
```

四处收口，都服务于"人只读不一致的部分"：

1. `GENERATED_FILES`：`REVIEW.md` 与 `SPEC-DELTA.md` 不算代码。它们是门禁自己的输出，
   每次运行都会重写时间戳；把它们计入变更集，等于门禁因为自己写过报告而阻断自己（CI 实测）。
   2026-10-30 补上同类漏项：`bind --write` 写出的根目录 `.specmap.json` 同样是产物，
   `is_code_path` 对它返回 False（嵌套目录里的同名文件仍按普通文件处理），否则"新增条目 →
   `bind` → `check --level l2`"在提交前必然报 E11，和上面是同一个错误。
2. `delta` 新增"正文变化（before / after）"段：`difflib` 行级 diff、`n=0`，只贴改动段落，
   逐条列出。原来只有"正文变化"四个字，agent 拿不到可执行的任务，人也读不到差异。
3. `review --affected-only`：未变更、且 scope 内文件本轮没动的条目不再重跑 accept，
   在 REVIEW 第 3 段标记为"跳过"。这个开关**必须**同时给 `--native-tests`，否则直接返回 2：
   没有独立 oracle 时，"跳过"等于"没看"，而不是"没问题"。
4. `.tex` 归入散文后缀：`PROSE_SUFFIXES` 补上 `.tex`。论文源文件（LaTeX）与同目录的
   `.md` 草稿性质相同——一份论文既以 `main.md` 又以渲染后的 `.tex` 存在，前者已被判为
   散文、后者却被当成代码，写论文会触发 E11/E15/E18，是 `is_code_path` 对"代码 vs 散文"
   边界的内部不一致（2026-11-04 实测：写 `paper/false-green-measurement.tex` 被门禁
   以"没让它改，它改了"拦截）。

`budget: 200` 覆盖上述行为的回归测试；断言本身验证的是这些行为，而不是它们的实现。
