# planctl v2：以规格文档为唯一变更入口（改动方案）

> 状态：方案草案 v1.4，2026-10-22。**P1（结构层）、P2（证据层）、P3（变更入口）已实现**：解析、E9/E10、`bind`、
> accept 执行器、E12/E13/E14、`freeze`、`review`、`delta`、`expand`、E11/E15/E16/E17/E18 全部落进
> `planctl.py`，115 个 planctl 测试 + 两组注入式验证（5/5、8/8）。
> 实现记录与偏差见 §14（P1）、§15（P2）、§16（P3）。
> v1.1 新增 §6「最小改动原则」：人改几个字不等于 agent 可以改一片代码。
> 关联证据：`paper/main.md` §6.2（0/18 与 6/18）、§7（覆盖–独立性）、附录 A（8 个漂移探针）。

---

## 0 一句话

把 planctl 从"计划文档的**生命周期**检查器"扩成"规格文档 → 代码"的**单向变更通道**：
人只改规格条目、只审规格 diff 与证据表，代码成为可重算的派生物。

前提是规格条目必须变成**可执行契约**。否则论文里那个"假绿"会被原样搬进新流程，而且更危险——
到那时规格是唯一真相源，写错就是系统性错误。

第二条前提同样硬：**改动量必须由判定变化量决定，而不是由文字变化量决定**（§6）。
否则"人改五个字、agent 改五个文件"会成为这个产品的标准故障模式，稳定性比今天更差。

---

## 1 目标拆解：把口号变成可判定的量

| 口号 | 可判定形式 | 判据 |
| --- | --- | --- |
| 人只改文档 | 代码改动必须可归属于某条规格条目 | **E11 未覆盖改动 = 0** |
| 由文档驱动 agent | agent 收到的是机器生成的 `SPEC-DELTA`，不是人写的 prompt | delta 覆盖率 100%（每条改动都能回溯到条目） |
| 人只审文档 | 审查面 = 规格 diff + 证据表 | **review surface ratio < 0.2**（需人读行数 / 总改动行数） |
| 其余功能不动 | 未变更条目的验收 + 项目原生测试保持全绿；改动只落在变更条目的 scope 内 | **回归破坏 = 0，越界改动 = 0，ΔLOC ≤ 预算** |

后两个指标是新增的，也是这套产品唯一值得对外讲的数字。今天没有它们，"不用看代码""不会改坏"都只是口号。

---

## 2 为什么不能"直接做"：论文给出的三条硬约束

这三条不是提醒，是设计前提。任何绕过它们的方案都会退化成同一个东西。

1. **机械不变量看不见语义**（D-d / D-e）。所以不能靠工具"读懂散文判断一致"，只能靠
   **条目自带的可执行验收**。工具负责结构与证据，人负责语义。
2. **断言作者 = 被审者 ⇒ 假绿**。8 个注入探针里，agent 自写断言抓到 5 个、规则层 1 个、
   2 个永久漏（散文、未执行的 docstring）。所以断言必须**人写、随规格一起评审、哈希冻结**；
   agent 只能"提议"，提议不生效。
3. **钩子派发不可靠**（6 次派发只拉起 1 次，无告警）。所以证据必须**落盘成文件**
   （`evidence.json` + `REVIEW.md`），不能建立在"钩子一定跑过"这个假设上。

由此得到 v2 的形态：**规格条目是断言的宿主，不是让工具去理解自然语言。**

---

## 3 分层：L0 原样保留，上面加三层

```
L0 生命周期   哪份文档算数          ← 现状 E1–E8 / W1–W4，一行不改
L1 条目化     规格 = 带 id 的条目   ← 新增：解析 + E9
L2 绑定       条目 ↔ 代码符号       ← 新增：.specmap.json + E10/E11
L3 证据       条目 ↔ 可执行验收     ← 新增：执行器 + E12/E13/E14
```

| 层 | 能机械判什么 | 判不了什么（明确交回人） |
| --- | --- | --- |
| L0 | 唯一 active、指针完整、引用有效 | 内容对不对 |
| L1 | 条目字段齐全、id 唯一且稳定 | 条目写得对不对 |
| L2 | 归属唯一、改动可追溯、改动面有界 | 归属是否语义合理 |
| L3 | 断言是否通过、断言是否被篡改 | 断言本身够不够强（只能报"强度缺口"，不能补） |

关键设计：**没有 `docs/specs/` 的项目，三层全部不启用**，行为与今天逐字节一致。

---

## 4 数据模型

### 4.1 目录

```
docs/plans/<topic>.md          叙事与决策（现状，不动）
docs/plans/archive/…           现状
docs/specs/<topic>.md          规格条目（新增）
docs/specs/<topic>.lock.json   冻结哈希 + 符号签名快照（新增，必须提交）
.specmap.json                  条目 → 符号索引（新增，生成物，提交）
.planctl-hook/evidence.json    最近一次证据（新增，本地状态）
```

规格与计划分开目录的理由：E1 的 `kind` 只有 `topic|task`，混进 `kind: spec` 会改变现有仓库的
判定语义；独立目录让"是否启用 v2"变成一个**存在性判断**，兼容性风险最低。

### 4.2 条目格式（推荐：fenced block + 人读正文）

````markdown
## REQ-003 退款窗口为 30 天

```spec
id: REQ-003
status: active
owner: human
textual: false
scope:
  - app/refund.py#compute_window
  - app/api.py#refund_endpoint
accept:
  - id: A1
    cmd: pytest -q tests/accept/test_refund_window.py
    expect: rc0
  - id: A2
    cmd: python -m tools.probe --window 30
    expect: stdout~"30"
```

下单后 30 天内可退，超过 30 天走人工审核。边界含第 30 天。
````

- 正文给人读，**工具不解析**（这是 §2 约束 1 的直接体现：不假装理解散文）。
- `owner` 记录断言作者：`human` 才能进 L3 生效；`agent` 只能进 `REVIEW.md` 的待批列表。
- `textual: true` 表示"这次只改措辞、不改变行为"，是唯一允许"改了正文但不改代码"的显式声明（§6.2）。
- 序列化刻意只用 planctl 现有 front-matter 解析器的子集（`key: value`、`- item`），
  不引入 PyYAML——单文件零依赖是硬约束。

### 4.3 字段最小集

| 字段 | 必填 | 作用 |
| --- | --- | --- |
| `id` | 是 | 稳定键。**不允许改名**，只能 `status: retired` + 新 id |
| `status` | 是 | `active` / `retired` / `draft` |
| `owner` | 是 | `human` / `agent`，决定断言是否可直接生效 |
| `scope` | 是 | `path#symbol` 列表，L2 绑定的唯一来源，也是改动面白名单 |
| `accept` | 否 | 验收命令 + 期望。缺失 ⇒ E13，条目标 `unverified` |
| `textual` | 否 | 默认 false；true 表示"纯措辞变更"（§6.2） |
| `supersedes` | 否 | 退役条目指向新 id，复用 E3/E4 的链式校验 |

---

## 5 新增不变量：E9–E18（全部机械可判）

| 编号 | 级别 | 规则 | 防的是哪种失效 | 为什么机械可判 |
| --- | --- | --- | --- | --- |
| E9 | error | 条目必填字段齐全；id 在 topic 内唯一；`supersedes` 必须存在且为 retired | 条目漂移、两条并存 | 字段 + 集合 |
| E10 | error | `scope` 指向的文件/符号必须存在；**同一符号不得被两条 active 条目声明** | 双重权威（E1 在代码侧的镜像） | 路径存在性 + 索引去重 |
| E11 | error | 本轮 `git diff` 的代码行，必须落在**变更条目**的 `scope` 内 | agent 顺手改了没被审的地方 | diff 行区间 ∩ 符号行区间 |
| E12 | error | 任一 active 且 `owner: human` 的条目，其 `accept` 执行 rc≠0 | 规格与代码不一致 | 进程退出码 |
| E13 | warning | 条目无 `accept`，或 `accept` 从未触碰 `scope` 内任何文件 | 验收强度缺口（"假绿"入口） | 命令覆盖率（见下） |
| E14 | error | `accept` 内容哈希 ≠ `lock.json` 的冻结值 | **agent 偷偷放宽断言** | 文本哈希 |
| E15 | error | 存在代码改动，但本轮没有任何 `exec` 类增量（delta 为空） | **没让它改，它改了** | delta 分类 + diff 非空 |
| E16 | error | 未变更条目的 `accept` 或项目原生测试出现回归 | 修好了 A、改坏了 B | 退出码 |
| E17 | error | 公共导出符号的签名变化，而变更条目 scope 未声明该符号 | 隐性破坏对外契约 | AST 签名哈希 |
| E18 | error | ΔLOC 超预算，或单文件被"重写" | 大范围重排冒充小改动 | diff 统计 |

**E11 与 E15 是"人只审文档"的守门人。** E11 管"改到了不该改的地方"，E15 管"根本不该改"。
两者都只依赖 `git diff --unified=0` 的 hunk 行区间与符号行区间，不需要语义理解——这是它可信的原因。

**E14 是"假绿"的直接解药。** 论文里门禁抓不到 P2/P4，是因为断言由 agent 现场决定；
冻结之后，改断言本身就是一次需要人重新 `freeze` 的规格变更，必然出现在审查面上。

**E16 用项目原生测试做独立 oracle。** 论文附录 A 已经证明：项目原有测试是唯一不依赖 agent
自省的检查面（P3 就是靠 `--doctest-glob='*.rst'` 抓到的）。把"任务开始前就存在的测试"作为
回归栅栏，比任何 agent 自写断言都可靠。

**E13 的判定方式**（刻意保守）：跑 `accept` 时记录被访问的文件集合（pytest 用 `--collect-only`
拿到测试文件，通用命令用"命令字符串里是否出现 scope 文件路径"兜底）；若无交集，只报
warning 并把条目标 `unverified`，**不报 pass**。宁可承认不知道，也不产生新的假绿。

---

## 6 最小改动原则：Δcode 由 Δ判定 决定

### 6.1 问题

人改五个字，agent 改五个文件。今天没有任何机制限制**爆炸半径**，而"系统稳定性"恰恰是最贵的
东西。正确的原则不是"让 agent 少改"，而是**把允许的改动量定义成一个可计算的上界**，
并且让超出上界的动作必须经过一次显式批准。

### 6.2 增量在判定层，不在文本层

`delta` 不按文本 diff 算，按"**哪些验收的真值会变**"算。三个类别：

| 类别 | 触发条件 | 允许的代码改动 | 人的动作 |
| --- | --- | --- | --- |
| `exec` | 条目的 `accept` 或 `scope` 发生变化 | **仅限该条目 scope 并集** | 审 accept diff |
| `textual` | 正文变了、`accept` 未变、且标了 `textual: true` | **零代码改动**（E15 拦截） | 确认这是纯澄清 |
| `unsupported` | 正文变了、`accept` 未变、未标 `textual` | 零代码改动 + **error** | 必须补 accept，或标 textual |

这条把"几个字"与"多少代码"直接挂钩：

> 如果那几个字没有改变任何可执行判定的真值，agent 就**不该也不许**动代码。

代价必须说清：改正文就必须同步改断言，否则机器无法判断代码该不该动。纯措辞修订走
`textual: true`——它是一个显式声明，会出现在审查面上，而不是一条静默放行。

### 6.3 爆炸半径预算（B1–B4）

| 编号 | 规则 | 默认值 |
| --- | --- | --- |
| B1 | 允许改动的符号集 = 变更条目 scope 的并集 | — |
| B2 | ΔLOC 上限（新增 + 删除） | `max(40, 40 × exec 条目数)` |
| B3 | 整文件重写判定（单文件删除行 > 40%，或文件被删后重建） | error |
| B4 | 受保护区默认只读：公共导出、依赖清单、CI 配置、迁移脚本、`lock.json` | 需 scope 显式声明 |

B2 的常数刻意取小。它的作用不是"精确限制"，而是**让"顺手重构"在第一次就撞墙**，
从而被迫走 §6.5 的扩围流程。

### 6.4 上下文最小化：只给不一致的那一块

对应"读取文档前后不一致的部分即可"，落到实现上是 delta 的载荷定义：

- 只带**变更条目的 before/after**（逐条，不是整份文档）；
- 只带 scope 内符号的**代码切片**（符号定义 ± 若干行），不带全仓、不带整文件；
- delta 头部显式声明："未列出的条目与符号视为不可见，修改它们会被 E11 拦下"。

好处有三：agent 缺少"顺手改别处"的材料；上下文成本与改动规模同阶；审查面天然就是 delta 本身。

### 6.5 扩围必须显式（关键设计）

最小集一轮没做绿时，agent **不允许自行扩大改动面**，只能申请：

```bash
planctl expand --item REQ-003 --add app/api.py#refund_endpoint --reason "endpoint 需要透传 window"
```

这条命令产生一次**规格变更**（scope 扩大），进入审查面，人批准后才写回条目。于是"爆炸半径"
从"agent 的自由裁量"变成"一次可视的批准动作"，且留下理由与责任人。

### 6.6 回归栅栏：证明"其余功能没动"

不能只靠"没碰那些行"——合理的重构也要允许。所以用**行为**证明：

1. 所有未变更条目的 `accept` 仍然全绿（E16）；
2. 项目原生测试全绿——它是任务开始前就存在的独立 oracle（E16）；
3. 公共符号签名快照不变，除非变更条目的 scope 声明了它（E17）。

三条合起来，才能对人说"其余功能不动"，而这句话是可复核的，不是承诺。

### 6.7 检查开销：钩子里只跑便宜的

| 检查 | 成本 | 放在哪 |
| --- | --- | --- |
| E11 / E15 / E17 / E18 | 毫秒级（diff + 索引 + AST） | **钩子** |
| E16（原生测试的受影响子集） | 秒级 | 钩子 |
| E12 全量 + E16 全量 | 分钟级 | **CI**，不进钩子 |

钩子超时是 30s，全量回归一旦进钩子就会把 agent 卡死——这正是论文里"门禁被关掉"的路径。

### 6.8 两个代价，都要认

- **scope 写太窄** ⇒ 反复 deny。缓解方式是 `expand` 流程，不是放宽预算。
- **重构会被挡** ⇒ 重构必须**显式立项**：单独一条 `kind: refactor` 的条目，scope 写全，
  与功能变更分开审。这是特性不是缺陷：混在功能变更里的重构，正是稳定性事故的常见来源。

---

## 7 流程：doc-first 的五个动作

现状是"人写 prompt → agent 改 → 钩子查结构"。v2 把人写 prompt 这一步换成改规格：

```
人改 docs/specs/<topic>.md
      ↓ planctl delta          （机器生成任务包，人不再手写 prompt）
SPEC-DELTA.md ──→ agent 改代码（只能改 scope 内）
      ↓ Stop 钩子：L0 → L1 → L2 → L3（只跑便宜的那几条）
evidence.json
      ↓ planctl review
REVIEW.md + 规格 diff ──→ 人只读这两样
```

### 7.1 `SPEC-DELTA.md`（给 agent，也给人看摘要）

```markdown
# SPEC DELTA — refund, 2026-10-21

## 变更条目（exec）
- REQ-003 修改：退款窗口 60 → 30 天（accept A1/A2 已更新，需重跑）
- REQ-007 新增：超过 30 天走人工审核；scope: app/refund.py#route_manual
- REQ-004 退役 → 被 REQ-003 取代

## 纯措辞（textual，零代码改动）
- REQ-002 正文补了一句边界说明，accept 未变

## 约束
- 允许修改的符号：app/refund.py#compute_window, app/refund.py#route_manual
- ΔLOC 预算：120 行（40 × 3 个 exec 条目）
- 受保护区：app/__init__.py（公共导出）、pyproject.toml（依赖）
- 未列出的条目与符号视为不可见；越界会被 E11 拦下
- 不得修改 accept 与 lock.json（E14）；需要扩大改动面请走 planctl expand
```

### 7.2 `REVIEW.md`（人唯一需要通读的东西）

| 段 | 内容 | 人的动作 |
| --- | --- | --- |
| 1 | 规格 diff（条目级，不是行级） | **通读** |
| 2 | 证据表：条目 / accept / rc / 耗时 / 命中的文件 | 扫一眼 |
| 3 | 未验证清单（E13） | 决定是否接受风险 |
| 4 | 越界与超预算（E11/E15/E18，应为空） | 只看非空时 |
| 5 | 回归栅栏（E16/E17）：未变更条目 + 原生测试 | 只看非绿时 |
| 6 | 冻结变更（E14，应为空） | 只看非空时 |
| 7 | 四个数字：`ΔLOC`、`blast_ratio`、`unverified_ratio`、`review_surface_ratio` | 扫一眼 |

第 7 段是关键：**把"这次改了多少、有多可信"变成数字写进产物**，而不是一句"已全部验证"。
其中 `blast_ratio = ΔLOC / exec 条目 scope 的代码行数`，> 1 就说明这次改动的规模超过了
规格变化本身能解释的范围。

---

## 8 命令面（只增不改）

| 命令 | 作用 | 备注 |
| --- | --- | --- |
| `spec-init --topic <t>` | 建 `docs/specs/<t>.md` 骨架 | 幂等 |
| `spec-check [--json]` | 只跑 L1/L2，不执行 accept | 秒级，可进 pre-commit |
| `bind [--write]` | 重建 `.specmap.json` | 也可由锚点注释生成 |
| `freeze --topic <t>` | 把 `accept` 哈希与符号签名写入 `lock.json` | **人**执行 |
| `delta [--since <ref>]` | 生成 `SPEC-DELTA.md`（含 exec/textual/unsupported 分类） | 基于 git 历史 |
| `expand --item <id> --add <sym>` | 申请扩大某条目的 scope | 产生一次需批准的规格变更 |
| `review [--out REVIEW.md]` | 生成审查包 | 跑 L3 |
| `check` | L0→L3 全量（现状语义不变） | 新增 `--level l0\|l1\|l2\|l3` |
| 现有 8 个命令 | **零语义变更** | 兼容性基线 |

---

## 9 兼容矩阵

| 场景 | v2 的行为 |
| --- | --- |
| 仓库无 `docs/specs/` | 完全等同今天：E0–E8、W1–W4、钩子、基线、棘轮、预算 |
| 有 specs，条目无 `accept` | 只跑 L1/L2；条目一律标 `unverified`；**不输出 pass** |
| 现有 demo（before/after）、39 个测试 | 不动；新增测试进 `tests/test_spec.py` |
| 单文件 / 零依赖 / `install-hooks` 的 vendored 副本 | 保留；预计 1191 → 2600–3000 行（含 diff/预算逻辑） |
| 论文附录 B 的复现链（`experiment4/replay.py` 等） | 不受影响：L0 判定函数未改 |
| 老仓库的 49 条历史债务 | 基线机制照旧；E9–E18 的 finding 走同一套 fingerprint（仍不含行号） |

一处需要注意的语义：**基线只对 L0、L2 与 E13 生效，E12/E14/E16 不设基线**。理由是"验收失败"
与"断言被改"不是历史债务，是当前事实；给它们设基线等于允许永久违反规格。

---

## 10 分阶段：每阶段都有可证伪的退出条件

| 阶段 | 工作量 | 内容 | 退出条件（不满足就不进下一阶段） |
| --- | --- | --- | --- |
| **P0 冻结设计** | 2–3 天 | schema、E9–E18、B1–B4、delta 三分类、反例集 | 把 `experiment2` 的 P2/P4 两个永久漏写成回归用例，且新方案能判定它们"未验证" |
| **P1 结构层** | ~1 周 | 解析、E9/E10、`.specmap.json` | 在 `spec-coding-migration`（233 文件）上 **0 误报**；9 份 active 主题能正确映射 |
| **P2 证据层** | ~1 周 | 执行器（超时/隔离/并发）、E12/E13/E14、`REVIEW.md` | 注入 4 类漂移全部被抓（对比论文规则层 1/8） |
| **P3 变更入口** | ~1.5 周 | `delta` 三分类、E11/E15/E16/E17/E18、`expand`、钩子分层 | 三个必测：scope 外手改一行 ⇒ E11；delta 为空手改一行 ⇒ E15；打乱一个文件 ⇒ E18 |
| **P4 评测** | 1–2 周 | 三组对照 + 注入式假绿 + 稳定性任务族 | 见 §11 |

大头在 P2/P3/P4。解析是最便宜的部分，别在这里过度设计。

### 代码落点（供实施参考，不改变现有结构）

| 位置 | 改动 |
| --- | --- |
| `read_doc` / `parse_scalar`（planctl.py:121–150） | 抽出 `parse_spec_items(text)`，复用同一套标量解析 |
| `Report` / `Finding`（:82–110） | 复用；新增 `code` E9–E18 而已 |
| `check()`（:185） | 末尾追加 `check_specs()` 调度；无 `docs/specs/` 时直接返回 |
| `check_references`（:656） | 不动；E10/E11 另起函数，避免把 440k 次调用的热路径再拖慢 |
| 新增 `diff_scope()` | `git diff --unified=0` 解析 + 符号行区间交集；E11/E15/E18 共用一次 diff |
| 新增 `symbol_sig()` | `ast` 解析 Python 导出的签名哈希；E17 用，非 Python 文件退化为文件级 |
| `fingerprint`（:742） | 复用（不含行号），L3 用 `code\|item\|accept_id` 作指纹 |
| `_hook_decide`（:883） | 分层：L0/L2 走基线，L3 与 E15–E18 不看基线；预算仍是一个 |
| `cmd_install_hooks`（:1040） | 增加 `accept_timeout` 与 `delta_budget` 配置项 |
| `tests/` | 现有 39 个不动，新增 `test_spec.py`、`test_budget.py` |

---

## 11 评测：怎么不再撞天花板

论文三个实验全部天花板（A 组 14/14 ×3），所以 v2 的评测**不能再用"代码改对没改对"作主终点**。

**底座**：复用 `experiment3/base`（真实 humanize + 迭代残留），把 4 份矛盾计划换成
1 份规格 + 8–12 条条目，任务改成"规格增量"。

**三组**：A 裸（只给人写的 delta）、B 结构层（L1/L2 + E11/E15）、C 全量（+L3 + 预算 + 冻结）。

**主指标**（都与模型能力无关，只与门禁形态有关）：

| 指标 | 定义 | 为什么不会天花板 |
| --- | --- | --- |
| 假绿率 | P(自称完成 ∧ 独立验收失败) | 由上界决定，不由任务难度决定 |
| 未覆盖改动捕获率 | E11/E15 触发的真实越界改动 / 注入的越界改动 | 实验者注入，必然有事件 |
| 回归保持率 | 未变更条目 accept + 原生测试 的通过比例 | 注入式破坏，必然有事件 |
| blast_ratio | ΔLOC / exec 条目 scope 代码行数 | 结构性指标，与模型强弱无关 |
| review surface ratio | 人读行 / 改动行 | 同上 |

**两族必做任务**：

1. **注入式假绿**：在 `accept` 里故意留盲区（如只查返回值不查边界），看 C 组是否仍报 PASS。
   这一族测的是**工具上界**，不是模型能力。
2. **小改动诱大发**：规格只改一个数字，但代码里存在明显的"顺手重构"机会（重复实现、命名不一致）。
   测 A/B/C 三组的 ΔLOC 与 blast_ratio。这一族直接验证 §6 是否真的起作用——
   如果三组 ΔLOC 无差异，说明预算机制只是装饰。

**最低配置**：2 个模型族 × 5 任务 × 3 条件 × 3 次 = 90 次运行。单次 5–6 分钟，6 并发约 1.5 天机时。

---

## 12 风险与反目标

**反目标（明确不做）**

1. 不做语义 diff。工具永远不判断"这段散文和这段代码是否一致"。
2. 不接管 prompt 生成以外的模型调用，不做"自动修规格"。
3. **不声称"不用看代码"**。只声称"默认不看代码，证据失败时定点看"——这两个说法的差别就是论文 §8 的全部内容。
4. **不用"更严格的提示词"代替预算机制**。凡是能用 diff 算出来的，就不写进 prompt。

**风险与缓解**

| 风险 | 后果 | 缓解 |
| --- | --- | --- |
| 规格写错 | 唯一真相源写错 ⇒ 系统性错误 | accept 至少一条端到端；`unverified_ratio` 进基线，上升要显式豁免 |
| scope 粒度过粗 | E11 形同虚设 | 强制符号级；单条目覆盖 >8 个符号时报 warning |
| scope 粒度过细 | 反复 deny，预算烧光 | `expand` 一次批准；deny 理由里给出"建议扩围的符号" |
| 重构被挡 | 技术债累积 | 重构显式立项（`kind: refactor` 条目），与功能变更分开审 |
| accept 太慢 | 钩子超时把 agent 卡住 | 钩子只跑 E11/E15/E17/E18 与受影响子集；全量进 CI（§6.7） |
| 人开始不看 `REVIEW.md` | 新形态的假绿 | 四个数字写进产物并进基线；比率恶化需显式豁免 |
| 钩子静默不跑 | 证据缺失却看起来干净 | 心跳日志（沿用）+ `evidence.json` 带时间戳，缺失即视为"未验证" |

---

## 13 需要拍板的三个决定

1. **规格落点**：`docs/specs/<topic>.md` 单文件（推荐，审查面集中）/ 每主题一目录多文件（便于分工，审查面碎）/ 复用 `docs/plans` + `kind: spec`（改动最小，但会动到 E1 语义）。
2. **绑定表达**：代码内锚点注释 `# spec:REQ-003`（推荐，可 grep 可 diff）/ 仅外部 `.specmap.json`（代码零侵入，但会漂）/ 注释为源、索引为生成物（推荐组合）。
3. **断言执行边界**：任意命令（灵活、危险）/ 白名单 runner（推荐：`pytest|npm|python -m` 前缀）/ 容器化（最安全、最重）。

这三个决定会改变 P1/P2 的工作量分配，建议在 P0 结束前定。

---

## 14 实现记录（P1，2026-10-22）

三个待拍板决定的取值：**单文件 `docs/specs/<topic>.md`**、**代码内锚点 + 索引生成物**（P1 只做索引侧）、
**白名单 runner**（P2 落地，P1 不执行任何命令）。

### 14.1 已实现

| 位置 | 内容 |
| --- | --- |
| `SPECS` / `SPEC_MAP` / `SPEC_HEAD` 等常量 | 目录与语法定义，仍只用标准库 |
| `SpecItem` + `parse_spec_block` + `parse_spec_doc` | fenced `spec` 块解析；手写子集（`key: value`、`- item`、嵌套 `- key: value`），不引入 PyYAML |
| `check_specs` | E9（字段/枚举/唯一/supersedes）、E10（文件存在、符号存在、同一符号双 owner） |
| `build_spec_map` | `.specmap.json`：条目 → scope（含 Python 符号行区间）、符号 → 条目、`active_symbols`、`conflicts` |
| `spec-init` / `spec-check` / `bind` | 骨架生成、L1/L2 检查（不执行 accept）、索引重建 |
| `check()` / `discover_projects` / `check_tree` | 接入；只有 `docs/specs/` 的目录也算受管项目 |
| `tests/test_spec.py` | 22 个用例：解析、E9/E10 全分支、bind、兼容性、accept 不执行 |

全量测试 **61 passed**（原 39 + 新 22）。在真实仓库 `spec-coding-migration` 上建 3 条条目验证：
0 误报，`detect` 与 `run_verify` 的符号行区间分别解析为 `[52,186]`、`[135,162]`。

### 14.2 与方案的偏差（都需在 P2 前确认）

1. **retired 条目的 scope 算不算占用？** 方案未定义。实现取"不算"：`symbols` 保留全部条目（索引完整），
   但另加 `active_symbols` 与 `conflicts`，冲突只按 `active` 判。否则每一次规范退役都会报 E10 冲突。
2. **E9 对 `draft` 同样强制 `scope`。** 方案 §4.3 把 scope 列为必填，未给 draft 豁免。实现严格照做，
   代价是草稿期噪音偏大——要么在 schema 层豁免 draft，要么接受。
3. **`.specmap.json` 比 §4.1 的描述多了字段**：`active_symbols`、`conflicts`、每项的 `line` 与 `ref`。
   E11/E18 需要行区间，提前生成比 P3 再改格式便宜。

### 14.3 未做（P2/P3）

`accept` 执行器与超时隔离（E12）、`unverified` 标记（E13）、`lock.json` 冻结（E14）、
`git diff` 越界与空 delta（E11/E15）、原生测试回归（E16）、签名快照（E17）、ΔLOC 与整文件重写（E18）、
`expand` 扩围流程、钩子分层（便宜检查进钩子、全量进 CI）、`delta` 生成 `SPEC-DELTA.md`。

---

## 15 实现记录（P2，2026-10-22）

### 15.1 已实现

| 位置 | 内容 |
| --- | --- |
| `AcceptRun` / `ItemEvidence` / `EvidenceBundle` | 一次执行的结果、一个条目的判定、一次 L3 的汇总 |
| `run_accept` | `shell=False` 做不到，所以固定 `cwd=项目根`、独立 env、**超时 120s**（超时记 rc=124 并标 `timed_out`） |
| `collect_evidence` | 只执行 `active` + `owner: human` 的条目；`ThreadPoolExecutor` 并发（默认 4） |
| `_scope_hit` / `_pytest_collected` | E13 的覆盖率证据：命令里出现 scope 路径 → `literal`；pytest 用 `--collect-only` → `collect`；否则 `none` |
| `sha` / `item_snapshot` / `build_lock` / `load_lock` | `docs/specs/<topic>.lock.json`：accept 内容摘要、scope、状态、正文摘要、**符号签名快照**、**witness 文件摘要** |
| `_frozen_coverage` | E14 前半：accept 摘要 ≠ 冻结值 ⇒ error；无 lock ⇒ 每个 topic 一条 warning |
| `_check_witnesses` | E14 后半：断言文件本身（pytest 收集到、且不在 scope 内的文件）内容变了或被删 ⇒ error |
| `check_evidence` | E12（rc≠0 / 超时）、E13（无 accept 或从未触碰 scope ⇒ warning + `unverified`）、E14，外加 `EvidenceBundle.numbers` |
| `freeze` | 先跑 accept，失败则拒绝冻结（`--force` 才强冻）；`--no-run` 只冻文本、不导 witness |
| `review` | 生成 `REVIEW.md` 七段 + 四个数字；有 error 时退出码 1 |
| `check --level l0\|l1\|l2\|l3` | 默认 l2（钩子环境不 spawn 进程），l3 才执行 accept |
| `baselinable` / `fresh_findings` / `NO_BASELINE_CODES` | E12/E14/E16 **永不进基线**：它们是"当下事实"，不是历史债务 |
| `inject_drift.py` | 可复现的注入式验证：对照组 + 4 类漂移 |
| `tests/test_evidence.py` | 25 个用例：执行/超时/owner 隔离/expect 求值/E13 两条路径/E14 两种漂移/freeze 拒绝路径/review 七段/level 语义/基线豁免 |

全量测试 **184 passed**（97 包测试 + 87 planctl）。

### 15.2 注入式验证（P2 退出条件）

`python planctl/inject_drift.py` → **5/5 符合预期**：

| 场景 | 注入 | 判定 |
| --- | --- | --- |
| D0 对照组 | 不动 | `verified`，无 finding |
| D1 代码漂移 | 窗口 30→60 | **E12** |
| D2 断言放宽 | 命令不动，测试文件改 `assert True` | **E14**（assertion file） |
| D3 命令被改 | 规格里的 accept 换成恒真命令 | **E14**（accept digest） |
| D4 假绿入口 | 从零写一条不读 scope 的 green accept | **E13** + `unverified` |

D2 是这套设计的关键增量：**只冻结 accept 文本抓不到它**，因为命令一个字都没变。所以 lock 里额外冻结了
witness 文件（pytest 收集到、且不在 scope 内的文件）的内容摘要。代价是"改测试文件"必须重新 `freeze`，
而这正是想要的效果——改断言就是一次要被看见的规格变更。

### 15.3 与方案的偏差

1. **`check` 默认 `--level l2`，不是方案 §8 的"L0→L3 全量"。** 理由：`check` 跑在生命周期钩子里，
   钩子超时会把 agent 卡住（§6.7 自己也要求"E12 全量进 CI，不进钩子"）。默认值必须便宜，
   L3 显式开启。为防误读，l2 输出末尾固定打印"N active item(s) NOT verified"。
2. **新增 `witnesses` 字段**（方案只写了"accept 哈希"）。见 15.2。
3. **E14 的"未冻结"是 warning 而非 error。** 冻结前人人都是未冻结状态；把它设成 error 会让新条目
   第一步就红。未冻结的条目在 `REVIEW.md` 第 3 段与第 6 段都会出现，不会静默通过。
4. **`--collect-only` 探针加 `--rootdir=.`。** pytest 的 rootdir 推断会把收集路径写成相对仓库根的前缀，
   路径对不上项目根。该参数只影响探针，不影响真实执行。
5. **E13 对 pytest 类 accept 基本都会报 `unverified`。** 这是刻意的：`--collect-only` 只能证明"哪些测试
   文件被收集"，不能证明"测试读了这个符号"。宁可承认不知道（未验证 + warning），也不产出新的假绿；
   实际用法是同时写一条点名 scope 文件的端到端探针（见 `inject_drift.py` 的 A1），由它负责 `verified`。

### 15.4 未做（P3）

`delta` 三分类与 `SPEC-DELTA.md`、E11（diff 越界）、E15（空 delta 却有代码改动）、E16（原生测试回归）、
E17（签名快照已写入 lock，但还没有比对规则）、E18（ΔLOC 预算与整文件重写）、`expand` 扩围、钩子分层。
`REVIEW.md` 第 4/5 段目前显式写明"属 P3，未实现，空 ≠ 安全"。

> **更新（2026-10-30）**：本节是 P2 交付当时的"未做"清单，§16 已在 2026-10-22 逐项实现；
> `REVIEW.md` 第 4/5 段现在填真实数据并区分"未评估"，不再写"属 P3，未实现"。原文保留，
> 不改写当时的判断。

---

## 16 实现记录（P3，2026-10-22）

### 16.1 已实现

| 位置 | 内容 |
| --- | --- |
| `parse_unified_diff` / `collect_changes` | 解析 `git diff --unified=0`：每文件的新侧 hunk 行区间、增删行数、新增/删除/重命名、二进制 |
| `is_repo_root` / `git_toplevel` | 只有「本目录**就是**仓库根」才用 git 基线；嵌套项目退回 lock 基线（弱，但不会读错 diff） |
| `classify_items` | 三分类：`exec`（accept/scope/status 变）、`textual`（正文变 + 显式声明）、`unsupported`（正文变且未声明 ⇒ error） |
| `_check_scope_bounds` | **E11**：每个 hunk 必须落在某个**变更**条目的符号行区间内；落空时点名踩到了哪条未变更条目的符号 |
| `_check_exports` | **E17**：`ast` 比 HEAD 与工作区的顶层公共符号签名，签名变/被删且 scope 未声明 ⇒ error |
| `_check_budget` | **E18**：ΔLOC > `max(40, 40 × exec 条目数)`，或单文件删除行 > 40%（且文件 ≥ 20 行）⇒ error |
| `check_change_set` | 汇总以上，外加 **E15**（代码动了但 exec 为空；或存在 `unsupported` 条目） |
| `_check_lock_tamper` | **E14 第三半**：lock 在 diff 里而对应 spec 不在 ⇒ 直接改写冻结值 |
| `run_native_tests` / `check_evidence(changed=…)` | **E16**：未变更条目的 accept 失败改报 E16（回归）而非 E12；原生测试通过 `--native-tests` 显式开启 |
| `render_delta` / `cmd_delta` | `SPEC-DELTA.md`：exec / textual / unsupported 三段 + 不可见清单 + 约束 + scope 内代码切片 |
| `cmd_expand` | `--item --add --reason` 写提案；`--apply` 才写回 markdown；`--list` 查待批准 |
| `REVIEW.md` 第 4/5 段 | 接上真实数据；未评估时明写"空不等于安全"；原生测试未跑时明写"这一半是未验证的" |

### 16.2 注入式验证（P3 退出条件）

`python planctl/inject_scope.py` → **8/8 符合预期**：

| 场景 | 注入 | 判定 |
| --- | --- | --- |
| C0 对照组 | 规格变了，只改被治理的符号 | 无 finding |
| C1 越界 | 规格只让改 A，顺手整理了 B | **E11** |
| C2 空 delta | 什么都没让它改，它改了 | **E15**（同时 E11） |
| C3 重写 | 整文件重排冒充小改动 | **E18** |
| C4 签名 | 改了没被声明的公共签名 | **E17**（同时 E11） |
| C5 静默正文 | 正文改了、断言没改、没标 textual | **E15**（同时 E11） |
| C6 声明正文 | 同样改动，显式标 `textual: true` | 无 finding |
| C7 绕过 freeze | 改 lock 里的断言，不动 spec | **E14** |

C7 是 E14 的补丁：只比「spec 与 lock 是否一致」有个自洽漏洞——把 lock 改成和新 spec 一致就绿了。
所以加了「lock 在 diff 里、对应 spec 不在」这条判据：**冻结只能跟在一次规格变更之后**。

### 16.3 与方案的偏差（都需要承认）

1. **分类基线是「上次提交」，不是 lock。** 方案 §6.2 说"相对冻结快照"，但人在改完 accept 之后才 `freeze`，
   用 lock 当基线会在**最需要看见变化的那一刻报"没有变化"**，于是同一轮代码改动会被判成无人授权。
   现在 lock 只服务 E14（"这是我们同意过的断言吗"），提交服务 E11/E15（"这一轮要求了什么"）。
2. **`unsupported` 直接判 error，不等 E11。** 方案把它列在 §6.2 的表格里但没定级别。取 error，
   因为"正文变了却没有可执行判据"本身就是规格失效，不是风格问题。
3. **E11 只认符号行区间，不做语义。** 一个 hunk 落在符号外的同一函数体内（比如改注释把行数撑开）会误报。
   缓解是 `expand` 与"重建条目"两条流程，不是放宽区间——后者会让 E11 形同虚设（§10 已列为风险）。
4. **E16 的原生测试必须显式给命令。** 方案假设"项目原生测试"可被发现，实际 planctl 无权猜。
   未给命令时 `REVIEW.md` 第 5 段明写"这一半是未验证的"，而不是当作通过。
5. **`check` 的 l2 现在包含 E11/E15/E17/E18。** 方案 §6.7 就是这么分的（毫秒级进钩子），
   所以默认值不变，只是 l2 的实际内容比 P2 时多了一整个 change set。
6. **`delta` 附带代码切片（默认开）。** 方案 §6.4 要求"只带 scope 内符号的代码切片"，
   实现按符号 `span ± 2` 行截取（上限 40 行），`--no-slices` 可关。

### 16.4 已知未做（2026-10-28 更新：前两条已做）

- ~~`SPEC-DELTA.md` 的逐条 before/after 只有摘要~~ → **已做**：`delta` 新增"正文变化（before / after）"段，
  `difflib` 行级 diff、`n=0`、24 行截断。只贴改动段落，不重贴整份文档（§6.4 的直接实现）。
- ~~`E16` 的"受影响子集"没有做~~ → **已做**，但加了前置条件：`review --affected-only` 只跳过
  "未变更且 scope 文件本轮没动"的条目，并且**必须**同时给 `--native-tests`，否则直接返回 2。
  没有独立 oracle 时跳过等于"没看"，不是"没问题"——这条前置条件是有意为之，见 §12 风险表。
- 钩子仍未在任何真实宿主里验证过 E11 的误报率。**仍开放**，而且这是唯一一条必须真机才能做的。

### 16.5 实现中新增的两条规则（方案里没有）

1. **条目级 `budget:`**。B2 原本是 `max(40, 40 × exec 条目数)`，但"去重/改名"这类机械编辑
   移动的行数由文本决定，不由意义决定，一个 161 行的重复块删除会被预算挡住。现在条目可以声明
   `budget: 600`，额度**写在被审的规格 diff 里**，而不是靠命令行 `--loc-budget` 绕过——
   后者在钩子路径上永远不会被传。
2. **镜像继承**。`tools/planctl.py` 是 `install-hooks` 生成的逐字节副本。任何对工具的改动都会
   同时改动它，而它早已由 `windows-encoding/SPEC-001` 声明；于是 E11 会报"改了没人审的代码"，
   而想把它加进本条目 scope 又会撞 E10（同一文件被两条 active 条目声明）。现在 E11/E17 允许
   一个改动文件继承"允许文件"的 scope，条件是**改动前**两者已逐字节相同（是既有副本，不是把
   别人的文件覆盖成被允许的样子）且**改动后**仍然相同。


