# planctl

管住 agent 写出来的计划文档：**每个主题只有一份算数的，旧的必须进 archive 并留下"被谁取代"的指针，提交前机械校验。**

v2 加了可选的第二层：`docs/specs/` 里的**规格条目**能声明自己绑定的代码符号与验收命令，门禁据此判断
**"这次改动该不该发生"**（E15：没让它改它改了）、**"改没改到不该改的地方"**（E11）、
**"验收到底跑过没有、跑的时候读没读那段代码、断言有没有被改宽"**（E13/E14）。
仓库没有 `docs/specs/` 时，第二层完全不存在，行为与 v1 逐字节一致。

单文件、零依赖（只用标准库）、Python 3.10+。

```bash
python planctl.py init
python planctl.py check
```

## 为什么需要它

agent 每执行一次就写一份计划，效果不好就再写一份，旧的不删——三周后同一个主题躺着五份互相矛盾的计划，代码注释还指着其中最旧的一份。删掉又不行：你不知道哪些决定是深思熟虑后放弃的。

`planctl` 不给"多写文档"下禁令，而是让文档**有状态**：

| 关心的问题 | planctl 的回答 |
| --- | --- |
| 这个主题现在以哪份为准？ | `docs/plans/<topic>.md`，`status: active`，全局唯一 |
| 旧的那份哪去了？ | `docs/plans/archive/`，带 `superseded_by` 指针 |
| 还有谁在引用旧文档？ | `check` 的 E6/E7/E8，扫 md/py/ts/yaml/sha256 里的路径引用（含相对路径），报到具体行号。隐藏目录不算活文件；项目根 `.planctlignore` 声明的根相对前缀跳过（只影响扫描与项目发现，`docs/plans`、`docs/specs` 永远加载） |
| 文档是不是已经和代码脱节了？ | `check` 的 W2，用 `git log` 比对 `updated` 与 target 文件变更时间 |
| 有没有人开了计划不收口？ | `check` 的 W1，open 超过 14 天的任务计划报警 |
| 有些引用必须保留旧路径怎么办？ | 行内写 `planctl:allow <理由>`，只豁免该行 |
| 怎么保证每次开发完真的会对齐？ | `install-hooks`：接进 Stop / SubagentStop，一致性不达成就不让 agent 收工 |
| "已全部验证"这句话能信吗？ | `review`：每条 active 条目的 accept 真跑一遍，报了绿但没碰过 scope 的标 `unverified`，被改过的断言报 E14 |

## 目录约定

```
docs/plans/
  refund.md                     ← 主题文档（唯一 active，文件名 = topic）
  tasks/T-2026-10-18-x.md       ← 任务计划（一次性，收工必须 close）
  archive/                      ← 被取代/已结束的文档，只读

docs/specs/                     ← 可选，有它才启用 v2
  refund.md                     ← 规格条目（## REQ-001 + ```spec 块）
  refund.lock.json              ← 冻结的断言摘要，必须提交
```

### 根目录没有 docs/plans 时

一个工作区里常常有多个互不相干的项目（monorepo、以及一堆参考仓库）。如果只扫根目录，结果是 `E0: nothing to govern`——**装了等于没装**，又回到"看起来配好了、实际永远不跑"。

所以规则是：

| 根目录 | 行为 |
|---|---|
| 自己有 `docs/plans` | 它就是唯一的项目，下面的目录不再单独扫（行为与之前完全一致） |
| 自己没有 | 向下找到所有 `docs/plans`（深度 ≤ 6，跳过隐藏目录与构建产物），每个独立检查 |

多项目模式下每条结果的 `where` 会带项目前缀，例如 `beta::README.md:42`；同名 topic 出现在两个项目里不算冲突。

**引用按各自项目解析**：`beta/README.md` 里写 `docs/plans/x.md`，指的是 `beta/docs/plans/x.md`，不会因为根目录没有 `docs/plans` 就误判成断链。

## 命令

| 命令 | 作用 |
| --- | --- |
| `init` | 建 `docs/plans/{,tasks,archive}` 与说明文件 |
| `new-topic --topic <t> [--targets …]` | 新建主题文档（同 topic 已存在则拒绝） |
| `new-task --topic <t> [--task <id>] [--targets …]` | 新建任务计划 |
| `close --task <id> --outcome merged\|abandoned [--summary …]` | 收口：merged 要求结论已写（缺段、为空、仍是模板占位符会被拒；标点不限），会 bump 版本、写变更记录、归档任务；abandoned 只归档 |
| `adopt --file <p> --topic <t> --disposition keep\|superseded [--superseded-by <p>]` | 迁移遗留文档：留一份当权威，其余归档并指向它；**已在 archive 目录里的文件会被拒绝搬动** |
| `check [--json] [--strict] [--stale-days N] [--no-drift] [--level l0\|l1\|l2\|l3] [--since <ref>] [--loc-budget N]` | 机械门禁：错误 rc=1；`--strict` 时警告也 rc=1。`l2`（默认）含 E11/E15/E17/E18，`l3` 才执行验收命令 |
| `list` | 列出所有文档及其状态 |
| `install-hooks [--uninstall] [--python <解释器>]` | 把门禁接进 agent 生命周期（Stop / SubagentStop），并随附 vendored 副本到 `tools/planctl.py` |
| `baseline [--reset] [--json]` | 查看/重置基线：哪些问题是历史遗留、哪些会拦人 |
| `hook` | 钩子入口，由运行时调用；stdin 收 payload，stdout 只出决策 JSON |
| `spec-init --topic <t> [--force]` | 在 `docs/specs/` 建一份规格骨架（条目 + 验收的填写位置） |
| `spec-check [--json]` | 只跑规格层（L1/L2）：字段、唯一性、scope 指向的代码是否存在。**从不执行验收命令** |
| `bind [--write] [--json]` | 重建 `.specmap.json`：条目 → 符号 → 行区间，供后续越界检查使用。根目录这份是门禁产物，变更集不把它算作代码改动 |
| `freeze --topic <t> [--no-run] [--force]` | **人**执行：把每条 `accept` 的摘要与断言文件摘要写进 `<t>.lock.json`。默认先跑一遍，失败就拒绝冻结 |
| `review [--out REVIEW.md] [--no-run] [--native-tests "<cmd>"] [--title "<name>"]` | 跑 L3，生成 `REVIEW.md`：条目级规格 diff、证据表、未验证清单、越界与超预算、回归栅栏、冻结变更、四个数字。标题默认取 `pyproject.toml` 的 `[project].name`，没有则用检出目录名，`--title` 优先 |
| `delta [--since <ref>] [--out SPEC-DELTA.md] [--no-slices]` | 生成 **`SPEC-DELTA.md`**：本轮改了哪些条目（exec / textual / unsupported）、允许改哪些符号、预算多少、scope 内代码切片 |
| `expand --item <id> --add <sym> --reason "…"` | 申请扩大某条目的 scope。默认只记提案；`--apply` 才写回文档，`--list` 查待批准 |

## 规格条目（v2，可选）

计划层回答"哪份文档算数"。规格层回答另一个问题：**这次改动应该落在哪里**。

一个条目声明自己拥有的代码符号：

````markdown
## REQ-003 退款窗口为 30 天

```spec
id: REQ-003
status: active
owner: human
textual: false
scope:
  - app/refund.py#compute_window
accept:
  - id: A1
    cmd: pytest -q tests/accept/test_refund_window.py
    expect: rc0
```

下单后 30 天内可退，超过 30 天走人工审核。边界含第 30 天。
````

标题下面那段散文**永远不被解析**——工具不猜语义，只认 `spec` 块里的字段。这样"文档和代码是否一致"的判断权仍在你手里，工具只负责那些能机械判定的部分。

| 规则 | 判什么 |
| --- | --- |
| E9 | 条目必填字段齐全（`id` / `status` / `owner` / `scope`）、id 全局唯一、`supersedes` 必须指向一条 `retired` 条目 |
| E10 | `scope` 里的文件必须存在、`#symbol` 必须在文件里真实定义（Python 走 AST）、同一符号不得被两条 `active` 条目同时声明 |
| E12 | `active` + `owner: human` 的条目，验收命令 `rc ≠ 0`（或超时）⇒ **规格与代码不一致** |
| E13 | 条目没有 `accept`，或 `accept` 从未触碰 `scope` 内任何文件 ⇒ **warning，并标 `unverified`** |
| E14 | `accept` 内容或断言文件的摘要 ≠ `lock.json` 的冻结值，或 lock 在 diff 里而对应 spec 不在 ⇒ **断言被改过** |
| E11 | 本轮 `git diff` 的每一处改动，必须落在**变更条目**的 `scope` 符号行区间内 ⇒ 否则**改到了没人审过的代码** |
| E15 | 存在代码改动，但本轮没有任何条目的 `accept`/`scope` 变化 ⇒ **没让它改，它改了**；正文变了却没标 `textual: true` 也算 |
| E16 | 未变更条目的 `accept` 失败，或原生测试失败 ⇒ **修好了 A、改坏了 B**（不是 E12，是回归） |
| E17 | 顶层公共符号的签名变了或被删，而变更条目的 scope 没声明它 ⇒ **隐性破坏对外契约** |
| E18 | ΔLOC 超过 `max(40, 40 × exec 条目数)`，或单文件删掉 40% 以上的行 ⇒ **大范围重排冒充小改动** |

`status: retired` 的条目保留它的 scope 作历史记录，但不再算"占着这个符号"——否则每一次规范退役都会被误判成冲突。

### 验收层：跑过才算，读过才算

一个字段不是事实。条目有 `accept` 不等于被验证过，agent 说绿更不算。所以：

- **执行**：只有 `active` + `owner: human` 的条目会被执行（`agent` 写的断言只进 `REVIEW.md` 的待批列表）。
  固定工作目录、独立环境、超时默认 120s 记为 `rc=124`，多条命令并发跑（`--jobs`，默认 4）。
- **覆盖率**：命令里点了 `scope` 文件算 `literal`；pytest 命令用 `--collect-only` 拿到测试文件算 `collect`；
  两者都没有 ⇒ `unverified`，**不产出 pass**。这是刻意的保守——宁可承认不知道。
- **冻结**：`freeze` 把 `accept` 的摘要 **和断言文件（pytest 收集到、不在 scope 内的文件）的摘要** 一起写进
  `docs/specs/<topic>.lock.json`（**必须提交**）。这一步是 E14 的全部意义：`accept` 由 agent 现场决定时，
  "把断言写宽一点"和"把代码修对"在结果上无法区分；冻结之后，改断言必须由人重新 `freeze`，于是它必然出现在审查面上。

`spec-check` 永不执行命令（秒级，可进 pre-commit）；`check` 默认 `--level l2` 也不执行——
它跑在生命周期钩子里，钩子超时会把 agent 卡住。要全量验收就用 `review` 或 `check --level l3`（放 CI）。

### 变更入口：只改 delta 里的东西

`delta` 把"人改规格"这件事翻译成 agent 的任务包。它不按文本 diff 算，按**哪些验收的真值会变**算：

| 类别 | 触发条件 | 允许的代码改动 |
| --- | --- | --- |
| `exec` | 条目的 `accept` / `scope` / `status` 变化 | 仅限该条目 scope 的并集 |
| `textual` | 正文变了、`accept` 未变、且显式标了 `textual: true` | **零代码改动** |
| `unsupported` | 正文变了、`accept` 未变、未标 `textual` | 零代码改动 + **error** |

这条把"几个字"和"多少代码"直接挂钩：**如果那几个字没有改变任何可执行判定的真值，agent 就不该也不许动代码。**
代价必须说清：改正文就要同步改断言，否则机器无法判断代码该不该动；纯措辞修订走 `textual: true`——
它是一次显式声明，会出现在审查面上，而不是一条静默放行。

分类的基线是**上次提交的规格**，不是 `lock.json`。因为人是先改 accept 再 `freeze`，
拿 lock 当基线会在最需要看见变化的那一刻报"没有变化"，于是同一轮代码改动会被判成无人授权。

scope 写窄了，agent **不允许自行扩大改动面**，只能申请：

```bash
python planctl.py expand --item REQ-003 --add app/api.py#refund_endpoint --reason "endpoint 需要透传 window"
python planctl.py expand --apply        # 人审过理由后写回文档
python planctl.py freeze --topic refund # 扩围是一次规格变更，所以要重新冻结
```

于是爆炸半径从"agent 的自由裁量"变成"一次可视的批准动作"，且留下理由与责任人。

### 一次改动的完整流程

```bash
python planctl.py spec-check                     # 结构：条目写对了吗
python planctl.py bind --write                   # 索引
python planctl.py freeze --topic refund          # 人：跑一遍 accept，冻结摘要（提交 lock.json）
python planctl.py delta                          # 生成 SPEC-DELTA.md —— 这才是交给 agent 的东西
# …agent 只改 delta 里列出的符号…
python planctl.py review --native-tests "pytest -q tests"   # 跑 L3，产出 REVIEW.md
python planctl.py check --level l3               # CI：任一 active 条目的 accept 失败即 rc=1
```

`REVIEW.md` 是人唯一需要通读的东西：第 1 段是条目级差异（不是行级），第 3 段是未验证清单，
第 4 段是越界与超预算（应为空），第 5 段是回归栅栏，第 6 段是冻结变更（应为空），
第 7 段是四个数字——`ΔLOC`、`blast_ratio`、`unverified_ratio`、`review_surface_ratio`。
一份由真实运行生成的样例见 `demo/REVIEW.sample.md`（场景：人换了验收并重新冻结，agent 顺手改了 scope 外的函数，第 4 段报 E11）。

`SPEC-DELTA.md` 是给 agent 的，`REVIEW.md` 是给人的。两份都由机器生成，人不再手写 prompt、也不再手写结论。

### 检查开销：钩子里只跑便宜的

| 检查 | 成本 | 放在哪 |
| --- | --- | --- |
| E11 / E15 / E17 / E18 | 毫秒级（一次 diff + 一次 AST） | **钩子**（`check --level l2`，默认） |
| E12 / E13 / E14 / E16 | 秒到分钟级（要 spawn 进程） | **CI**（`review` / `check --level l3`） |

钩子超时会把 agent 卡住，而被卡住的 agent 会去关钩子——这正是论文里记录的失效路径。
所以默认值必须便宜，全量验收显式开启。

注入式验证：`inject_drift.py`（P2：对照组 + 4 类断言漂移，5/5）、
`inject_scope.py`（P3：对照组 + 7 类改动面漂移，8/8）。

## 五分钟上手（仓库里已带现场）

`demo/before` 是典型的堆积现场：5 份计划互相矛盾（7/10/15/30 天四种口径），`app/refund.py` 的注释指着其中一份。
`demo/walkthrough.py` 会从 `before` 重放整条迁移链路并把每一步的 rc 打印出来（输出见 `demo/walkthrough.log`）。

```bash
cd demo/before
python ../../planctl.py --root . init
python ../../planctl.py --root . check
# 5 个 E1：no frontmatter: cannot tell whether this plan is authoritative
```

迁移（`demo/after` 是迁完的样子）：

```bash
python ../../planctl.py --root . adopt --file docs/plans/refund-fix-2026-09.md \
        --topic refund --disposition keep --targets app/refund.py
python ../../planctl.py --root . adopt --file docs/plans/refund-redesign.md \
        --topic refund --disposition superseded --superseded-by docs/plans/refund.md --version 3
# …其余 3 份同理
python ../../planctl.py --root . check
# 1 个 E7：app/refund.py: references a plan document that no longer exists
#          docs/plans/refund-redesign.md
```

把注释改指 `docs/plans/refund.md` 后 `check` 变绿；随后走一次任务流程：

```bash
python ../../planctl.py --root . new-task --topic refund --task T-2026-10-18-align-code --targets app/refund.py
# …按任务计划改代码，并在计划里写「结论」…
python ../../planctl.py --root . close --task T-2026-10-18-align-code --outcome merged --summary "统一 30 天窗口"
python ../../planctl.py --root . list
# archive  superseded v1   docs/plans/archive/refund-redesign@2026-10-18.md
# archive  superseded v1   docs/plans/archive/refund-notes@2026-10-18.md
# archive  closed     v0   docs/plans/archive/T-2026-10-18-align-code.md
# topic    active     v2   docs/plans/refund.md
```

`close`、`adopt`、`write_meta` 与 move ledger 通过 `FileTxn` 提交：任一步失败会按快照逆序恢复，
不会留下“topic 已升级但任务还在”或“archive 已写但 task 已删”的半完成状态。它保证进程级回滚，
不是断电级跨文件原子性。

## 接进流程

**推荐：让运行时替你把门。** 靠提示词叮嘱 agent "记得同步文档"是不可靠的——实测同一个任务跑三次，三次用了三种写法，还有一次干脆没做。钩子不靠自觉：

```bash
python planctl.py install-hooks
```

它做三件事：

1. 把 `planctl.py` 复制一份到仓库的 `tools/`（钩子不能依赖你本机的 venv）；
2. 在项目配置目录写 `Stop` / `SubagentStop` 钩子（`.codebuddy/` 与 `.workbuddy/` 都写，运行时读哪个都不会落空，重复触发会去重）；
3. 为当前仓库建**基线**。

之后每次 agent 认为自己做完了，钩子都会跑一次 `check`。只要这一轮**新引入**了不一致，就返回阻断决策，运行时会把发现的问题当成下一轮指令重新唤起 agent 去修——不是提醒，是拦着不放。

三个设计要点，缺一个就不好用：

| 机制 | 为什么必须这样 |
| --- | --- |
| 基线（`baseline.json`） | 老仓库本来就脏，第一次就跑全量会把你逼回去关掉钩子。基线之内的问题永不拦，只拦新增 |
| 棘轮 | 修好的问题会从基线里删掉，所以**重新弄坏会再被拦**。基线只减不增，不会变成永久豁免 |
| 次数上限（默认 3） | 断了又修不好时不能把会话锁死；第四次放行，并把未解决项写进 `.planctl-hook/OPEN.md` |

`.planctl-hook/` 里的 `baseline.json` 应当提交（团队共享同一个"历史遗留"定义），`sessions/` 与 `OPEN.md` 是本地状态，安装时会自动写 `.gitignore`。

不装钩子也行，`check` 一样能进 CI 或 pre-commit：

```bash
# 提交前 / CI
python planctl.py check || exit 1

# pre-commit
- repo: local
  hooks:
    - id: planctl
      name: plan document lifecycle
      entry: python planctl.py check
      language: system
      pass_filenames: false
```

agent 侧纪律见 `AGENTS-snippet.md`；设计取舍与已知局限见 `DESIGN.md`。

## 测试

```bash
python -m pytest -q      # 覆盖 E1–E18 / W1–W4 / close / adopt / 豁免 / 归档 / 钩子与基线 / 证据层 / 变更集
```

两组注入式验证可以直接跑，它们建真实 git 仓库、注入一处漂移、检查门禁有没有点名：

```bash
python planctl/inject_drift.py   # P2：对照组 + 4 类断言漂移 → 5/5
python planctl/inject_scope.py   # P3：对照组 + 7 类改动面漂移 → 8/8
```

> `pytest.ini` 里把 basetemp 指到项目内（`.pytest-tmp`），因为某些沙箱环境不允许写系统临时目录。

## accepted 证据门

`review` 现在还会原子写 `.planctl-hook/evidence.json`。它把"这次验收对哪份规格、哪段 scope 代码成立"
固定下来；后续入口不必重跑 accept 就能问一句"这份完成声明还新鲜吗"：

```bash
python planctl.py review --native-tests "pytest -q"
python planctl.py check --level l2 --require-accepted
```

`--require-accepted` 默认关闭，L2 的行为与以前一致；无 `docs/specs/` 时它不产生任何检查。启用后，
缺证据、证据损坏、规格或 scope 内代码变化、未冻结、有 error、存在 unverified/pending/skipped 条目，
都会报 E19。提交代码本身不会让证据失效，因为新鲜度看规格与 scope 文件内容，不看本次 diff 是否为空。

Stop 钩子也可以消费同一份证据：

```bash
python planctl.py review --native-tests "pytest -q"
python planctl.py install-hooks --require-accepted
```

安装时会先校验证据，未就绪则拒绝安装；之后钩子只读 `.planctl-hook/evidence.json`，不跑 L3。
配置在 `.planctl-hook/config.json`；文件损坏时按“关闭”处理并在 stderr 说明，不会把坏配置当成通过。

accept 默认由白名单 runner 执行：`pytest`、`python -m`、`python -c`、`uv run` 等常见入口可用；
`rm`、`bash`、`cmd /c`、`curl | sh` 会在启动前被拒绝并记 E12。需要旧的自定义命令时显式加：

```bash
python planctl.py review --accept-runner shell
```

黑名单式保护只降低误执行，不是沙箱；允许的解释器仍能执行项目代码。

这不是人类签字，也不是防伪造：agent 仍可自己运行 `review`。它只是把"我跑过了"变成一份会过期的
证据；真正的人类批准仍是规格评审与 `freeze`。

## 它不做什么

- 不判断两份文档**内容**是否矛盾（只保证同一 topic 不会有两份 active）。
- 不做语义去重：topic 名不同但内容重复的两份文档，只有名字高度相似时给 W3 提示。
- 不自动修改正文；`close` 只写 frontmatter 与追加一条变更记录。
- 不搬动已在 archive 目录里的文件（会破坏那边的索引与校验清单）。
- 钩子只做诊断与阻断，不自动改文件。机械可判的修复（比如改一行引用）交回给 agent，因为它需要判断"这条引用是活的还是历史记录"。
- **不判断改动在语义上是否正确**。E11/E15/E17/E18 只看行区间与 AST 文本：它们能证明"你没被允许改这里"，
  不能证明"你改对了"。改对没改对由 accept 与原生测试回答，而 accept 的强度由 E13/E14 兜住。
- **不猜测试怎么跑**。`--native-tests` 必须显式给命令；不给时 `REVIEW.md` 第 5 段明写"这一半是未验证的"。
- **不阻止 agent 自己跑 `freeze`**。E14 保证"不冻结就改不了断言"，冻结本身是人的动作；
  agent 若越权执行冻结，那是流程问题，不是判定问题——它会留在 git 历史里。
