# 开发计划

更新日期：2026-11-01。承接历史执行记录（v0.1.1 之前 D1—D14 与 §八/§九回填，见 `docs/archive/pre-skill-product/对齐层-开发执行计划.md`）；本文件只记当前状态与后续计划。

> **v0.3.0 变更（10-22）**：技能分发链整体移除——`build-skill`、`init --host`、自包含运行时、
> 指纹清单、`src/specripple/skills/` 均删除，产品只剩 CLI 与 `planctl` 生命周期钩子。
> 下面 §已完成 中所有 v0.2 时期的技能条目**是历史记录，不再描述当前实现**；它们已从代码中移除。

## 已完成

- **自举复核扩到全仓、`.tex` 归散文（11-11）**：`review` 的原生 oracle 从 `planctl/tests` 扩到
  全仓 `uv run --no-sync pytest -q`（302 passed，约 78s，仍在默认 120s 内），`tests/` 的产品回归
  不再落在 E16 视野外；`PROSE_SUFFIXES` 补上 `.tex`，写论文不再触发 E11/E15/E18（SPEC-102/A3）；
  CI 与 README 的调用串由 SPEC-101/A6 钉住；实验六的脚本与运行矩阵以 SPEC-701 入闸。
  同日复核五份 `docs/plans/` 主题文档：targets 在 10-31/11-03 因 P6–P9 与 MIT 落地而变动，
  结论均未变，`updated` 前移并补一条复核记录；`check --level l2` 从 13 条 W2 回到 0 error / 0 warning。
- **CI 接新门禁 + 发布准备（11-06）**：`govern` 作业从"跑 review、跑 check"改成"跑 review
  `--native-tests`、verify（比对断言基线）、`check --level l2 --require-accepted`"，让绿色自举
  作业真正等于"accept 跑了且证据新鲜完整"；工作流里两个 flag 的存在由
  `test_ci_runs_the_accepted_gate_and_the_native_oracle` 钉住（删掉 flag 作业照样绿，属于"断言被删"
  的同一种失败）。版本 0.5.0 → 0.6.0，`pyproject.toml` / `uv.lock` / CHANGELOG 三处一致，
  CHANGELOG 顶部改为 `v0.6.0 (2026-11-06)`，此前两个 `unreleased` 段落标为 bundled。
  `specripple report` 故意不进 CI（本仓不维护候选记录，会恒判 evidence-insufficient）。
  打标签与推送留给维护者。全仓 302 passed。

- **P9 条目级 Git 基线（11-03）**：`changes [--since REV]` 把 `git diff --name-status` 的
  `artifacts/**/*.md` 差异映射回条目（并上 `git ls-files --others`，否则新增条目这个最常见情形会被
  漏掉）；`impact <ID> --since REV` 在条目已被删除时回退到基线原文——上游反向依赖取当前图、下游
  links 取旧图——输出标注 `deleted at REV`，JSON 带 `historical`。设计见本文 §3.4，规格 SPEC-604，
  八条回归在 `tests/test_gitbase.py`。不做：读代码 diff、把 rename 当单一事件、非 git 目录里猜测。
  同轮修掉 planctl 的一个并发缺陷：E13 的 collect-only 探针会复用验收命令的 `--basetemp`，而 pytest
  在 session 开始时清空该目录，导致正在跑的验收多出 1 个 session error（只在 `review --jobs 4` 下出现）；
  探针现在改用 `X-collect`（SPEC-101/A4）。全仓 301 passed。
- **P8 断言基线保护（11-03）**：断言集本身冻结进 `.specmap/assertions-baseline.json`，`verify` 先比对
  再执行：`added` 只打印、`removed`/`modified` 阻断并列出旧值 → 新值；身份是规范化字段元组而非行号，
  重排不算改。唯一出口是 `--freeze-baseline --reason "…"`。无基线不阻断但提示"未受保护"，`report`
  判 `evidence-insufficient`；基线损坏退出 2（不当作无基线）。设计见本文 §3.3，规格 SPEC-603，
  七条回归在 `tests/test_baseline.py`；仓库自身 29 条断言已冻结。
  同轮修掉两处验收设计问题：一条"跑全量测试"的 accept 会把整个测试目录登记成 witness（SPEC-601 的
  A2 因此被 E14 点名），改成各条目只跑自己那份；`--native-tests` 不该带固定 `--basetemp`——复用旧目录
  会留下 pytest 无法清理的残留，第二次运行报 1 个 session error，看起来像产品测试坏了。
- **P7 候选三态落盘与统一报告（11-03）**：`impact --record` 把 root 与 impact 节点并入
  `.specmap/candidates.json`（新候选 `unconfirmed`，已有决定不重置）；`candidates --set ID=state --note`
  记录 `changed`/`checked`，未知 id/状态与空 note 拒绝；`specripple report` 用
  `failed` → `evidence-insufficient` → `passed` 的固定优先级给出统一结论，unconfirmed 与"记录里
  已不存在的候选（vanished）"都不会被折成通过。设计见本文 §3.2，规格 SPEC-602，八条回归在
  `tests/test_candidates.py`；全仓 285 passed。不做：从工作树推断状态、存时间线、写进可重建索引。
- **P6 最小来源映射（11-03）**：条目可声明 `sources`（仓库根相对路径），`impact` 的 JSON 增加每节点
  `sources` 与顶层 `files`（`{path, via}`，root + impacts 并集），人读输出追加 `files (n)`；`index.json`
  的 entry 载荷同步带 `sources`。两条诊断只作用于显式声明：D7 `SOURCE_MISSING`（MEDIUM，路径过期）、
  D8 `SOURCE_OUT_OF_ROOT`（HIGH，绝对路径/盘符/`~`/`..`，拒绝解析而非规范化）。设计见本文 §3.1，
  规格 SPEC-601，八条回归在 `tests/test_sources.py`；全仓 277 passed。仍不做：反向推断、glob、接进 verify。
- **P5 accepted 证据门（11-01）**：`review` 原子写 `.planctl-hook/evidence.json`，`check --level l2
  --require-accepted` 校验证据对当前 specs 与 active scope 代码仍新鲜、无 error、全部 active verified；
  缺证据/坏文件/过期/未冻结/未验证均报 E19，且 E19 不进 baseline。默认关闭，无 specs no-op；
  明确它不提供签名或防伪造。新增 8 个回归；随后把同一证据接到 Stop 钩子：`install-hooks
  --require-accepted` 在证据未就绪时拒绝安装，钩子只读证据、不跑 L3，坏配置按关闭处理。全仓 260 passed；
  设计与边界见 `planctl/PLAN-spec-first.md` §18–§19。
- **P5.2 白名单 accept runner（11-01）**：默认 accept 不再走 `shell=True`；白名单 + `shell=False`，
  拒绝非白名单可执行文件与 shell 拼接，`--accept-runner shell` 保留显式兼容；check/review/freeze
  全链路传递 runner。新增 5 回归；设计见 `PLAN-spec-first.md` §20。
- **P5.3 L0 多文件事务（11-02）**：`FileTxn` 提供快照、单文件原子替换、逆序回滚和创建目录清理；
  `write_meta`、`close`、`adopt`、move ledger 已事务化，close/adopt 各有故障注入回归。全仓 268 passed。
- **验收预算与超时文案（11-02）**：SPEC-101/A2 一条命令跑四个测试文件，实测 137.6s 超过默认 120s
  accept 预算，`freeze`/`review` 每次都得靠 `--accept-timeout` 才过；拆成 A2/A3 并把"一条验收必须
  装进默认预算"写进规格。超时行改为 `timed out after 137.6s (limit 120s)`，不再把耗时当预算。
  未实现按条目声明 `accept[].timeout`。全仓 269 passed；见 `PLAN-spec-first.md` §22.1。
- **human-owned 规格与冻结（11-02）**：在用户明确要求下扩写 SPEC-101/102/201/001，新增 SPEC-501
  （test_spec）与 SPEC-502（experiment5 5B 研究产物）；9 条 active 全部 freeze，review 9 verified，
  accepted 证据与 `check --level l2 --require-accepted` 均通过。设计记录见 `PLAN-spec-first.md` §22。
- **planctl P3.1 门禁正确性补强（10-31）**：对照方案复核后修掉四个会导致错误放行/错误报告的问题：E9 校验
  fenced `id` 的存在与标题一致；E11 从"区间相交"改为"整个 hunk 被允许范围包含"；change set 纳入未跟踪
  文件（ignored 与散文仍排除，空/二进制文件不因 ΔLOC=0 消失）；`check --level l3 --native-tests` 真正
  接到 E16。新增 10 个回归（先在旧实现上确认 7 个负向用例会红）。设计、取舍与未做边界见
  `planctl/PLAN-spec-first.md` §17。
- **实验五 5B：门禁反馈特异性 probe（10-31）**：预注册 4 任务 × generic/report 两条件 × 2 重复 = 16 次，
  先由实验者向参考解注入一个隐藏失败，再只给一次重试。G 与 R 均修复 8/8，假完成 0/0，可见回归 0/0；
  R 中位耗时 116.1s（G 141.8s），中位 token 304,328（G 294,018）。按协议判定"无证据"：单点注入再次
  撞天花板。结论、偏差与限制见 `experiment5/results/feedback5/REPORT5B.md` 与 `DEVIATIONS5B.md`。
- **实验五 pilot：规格门禁与假绿（10-30）**：`experiment5/` 按预注册协议跑完 4 任务 × 3 条件 × 2 重复 = 24 次 codex 运行（输入 sha256 冻结）。A 裸任务 112/134 断言、8 次假绿、2 次可见回归；B 仅有规格 133/134、1 次假绿；C 规格 + 门禁 134/134、0 假绿，且 8/8 首轮通过（门禁反馈在矩阵中从未触发）。机械判定按协议为"支持继续"（C 假绿 0 ≤ B 1 − 1），但 C 只比 B 多 1 条断言，差异不足以归因于反馈通道；扩展的前置条件是把任务难度提高到 B 也会失败的区间并增加每格重复数。原始结果与报告在 `experiment5/results/`；同轮事后救援探针在 900 秒超时，结论记为不可判定。
- **收口与发布卫生（10-30）**：`close --outcome merged` 的结论判据改为整行匹配 `## 结论`，只拒绝缺失、为空、模板残留三种情况，标点不限（SPEC-401，五条新增回归，`-k conclusion` 计六条）；许可证选定 MIT（根目录 `LICENSE`、`pyproject.toml` 的 `license` 字段、README 指向），`tests/test_release_state.py` 断言三处一致，`uv build` 产出的元数据为 `License-Expression: MIT` / `License-File: LICENSE`。两条任务已归档，主题 `close-conclusion`、`windows-encoding` 已冻结；未改版本号，未打标签。
- **首次完整闭环（10-30）**：`docs/plans/` 入仓，`check --level l2` 不再返回 E0 警告。三条真实缺陷各自走完 计划 → 规格 → 红测试 → 实现 → 冻结 → 评审：REVIEW 标题默认取 `pyproject.toml` 的 `[project].name`（SPEC-201）、根目录 `.specmap.json` 归入门禁生成物（SPEC-102 扩写）、引用扫描尊重 `.planctlignore` 与隐藏目录（SPEC-301）。测试 225 → 232；`check --level l2` 从 448 条 E7 降到 0 error / 0 warning；`review` 6 verified / 0 unverified；任务归档在 `docs/plans/archive/`。~~已知问题：`close` 把结论里的全角左括号当成未填占位符，本轮以改写措辞绕过。~~ 当日已由 SPEC-401 修复，见上一条。
- **自举门禁上真机 + 首轮 CI 修复（10-28）**：`.github/workflows/ci.yml` 首次真实运行（run 40653184819）两处红——macOS 腿的测试顺序依赖（`os.walk` 在 APFS 返回插入序，`discover_projects` 未排序，`errors[0]` 因此漂移）、自举作业的 `specripple verify`（`tools/check_archive_checksums.py` 需要 `git show 1dd3103`，而 checkout 默认 depth=1）。修复：遍历与结果双重排序、自举作业 `fetch-depth: 0`。同轮修掉三处"门禁审自己"的缺陷：`REVIEW.md`/`SPEC-DELTA.md` 被当成代码（review 之后紧跟的 `check` 会报 E11）、镜像副本 `tools/planctl.py` 的双重声明（E11/E10 互锁）、并发执行 accept 时 `pytest.ini` 固定 basetemp 冲突（各条目改用独立 `--basetemp`）。新增条目级 `budget:`、`delta` 的正文 before/after、`review --affected-only`（强制要求 `--native-tests`）。测试 216 → 222，`planctl/tests/test_planctl.py` 清掉 161 行重复粘贴的测试块。
- **自举入仓与首个真实主题（10-28）**：`artifacts/`、`assertions.yaml`、`tools/check_archive_checksums.py` 由仓库外的 `Desktop/spec coding` 根迁入本仓库，断言改为仓内可重跑——三个手工 fixture 仓的 verify 断言退役，改用 `specripple demo` + pytest（裁决见 `artifacts/rationale/RAT-004.md`）；新增 `docs/specs/windows-encoding.md`（SPEC-001 解码契约、SPEC-002 版本事实），`bind`/`freeze`/`review` 产出 `2 verified / 0 unverified`；`.github/workflows/ci.yml` 入树（三平台 pytest 矩阵 + 自举门禁作业）；Windows 编码修复补 `planctl/tests/test_windows_encoding.py`（三条断言在修复前的 HEAD 版本上实测全红）。
- **v0.1.1（已发布推送）**：schema v0 全命令、六规则检出、双组断言 + command 检查器、demo-project 带真代码、三宿主装配、import-speckit 黄金快照；维护轮（提交 6d996a4）统一 verify 退出语义、配置校验收紧、Spec Kit 官方格式兼容、`detect --fail-on` 门禁、安装命令统一 git 直装。（2026-10-30 核对：旧仓已删，当前仓库重建于 2026-10-21，远端无 v0.1.x 标签与 Release；本地标签仍在，发布时需按新仓重打。）
- **导入边界修复（09-20）**：`##`/`###` 级 Acceptance Scenarios 标题在故事边界判断前识别，验收内容不再落入"规格概览"；新增二级/三级标题与后续故事隔离测试。
- **Skill 产品化改造（09-20）**：三技能合并为单一 `specripple` 技能（SKILL.md + run.py 自包含入口 + references + templates）；`build-skill` 构建自包含分发包（runtime 内置仓库源码与锁文件，专用缓存虚拟环境）；init 重写（内容指纹清单、旧技能迁移：未改则移除、改过则保留并报冲突）；首次接入流程（onboarding）；旧技能目录移除（原文存档 `src/specripple/legacy/`）；旧规划文档归档 `docs/archive/pre-skill-product/`。
- **安装与文档修复（09-20 复审后）**：init 重装对照上一份清单指纹——用户改过的受管文件保留并逐个报冲突，未改的才升级（新增重装保护/指纹升级/无清单未知内容三组测试）；init 随装完整 runtime（与 `build-skill` 共用 `runtime_file_plan` 装配计划，纯 init 安装无全局 CLI 也可运行，新增端到端测试）；旧技能迁移识别覆盖全部已发版本文（e49998a/6d996a4 变体注册表，原文经 `git show` 字节级提取）；修正参考文档行为错误（`index.json` 在项目根、`command` 检查器不看空 stdout）、README×2/migration 的 zip 解压路径、architecture 的 `uvx specripple` 表述，并按修正后说明真实安装验证一次（zip 顶层 `specripple/` → 复制 → run.py detect 0 findings）。
- **wheel 普通安装随装 runtime（09-20）**：wheel 以 `specripple/_runtime_src/` 包数据强包含 runtime 构建输入（pyproject/uv.lock/README），init 装配回退链扩为"源码检出 → 已装技能自带 runtime → wheel 载荷"，普通 `pip/uv pip install` 后 init 同样产出可独立运行的 runtime。验收走真实分发路径并有回归钉住（`tests/test_distribution.py`：构建 wheel → 全新 venv 安装 → init 临时业务项目 → 安装后 `run.py` 成功/门禁失败/配置错误退出码 0/1/2）。
- **v0.2.0 版本检查点（09-20）**：上述全部工作以单提交形成检查点（提交 1dd3103，已随后续提交推送至 main，见第 1 节）；新增 CHANGELOG.md，版本 0.1.1 → 0.2.0；标签仍为 v0.1.0/v0.1.1，v0.2.0 标签与 release 由维护者执行。（2026-10-30 核对：远端当前无标签，v0.1.x 仅本地。）
- **README 单语化收尾（09-20）**：仓库只保留中文 README——维护者删除英文版并精简中文内容（移除"不发布 PyPI"行），文件定名 `README.md`；配套修复分发链——pyproject `readme` 与 wheel force-include 指向 `README.md`，`REQUIRED_RUNTIME_FILES` 与 `tests/test_distribution.py`/`tests/test_skill_package.py` 同步，去掉失效英文链接行；`uv build` 从 hatchling readme 缺失报错恢复，150 测试全绿（含真实分发 e2e），dist 技能包重建。
- **无遥测声明（09-20 核对销账）**：`README.md` 已明确声明无遥测、无网络调用（uv 安装依赖除外），本项已完成，从第 2 节"分发卫生"待办移入本节；CI 与 LICENSE 仍为待办。

## 下一阶段（按优先级）

### 1. v0.2 收尾（2026-09-20 记录，历史）

以下为 v0.2 时期的收尾事实，保留原文以便追溯；当前状态见本节顶部"已完成"的最新条目。

全量测试（~~150~~，含真实分发路径 e2e）、真实包构建、两个实测仓回归（code-run 7/7、codex-run 43/43，退出码真值 0）与新版单技能宿主回放（`manual-tests/skill-run/`：普通项目 → init 安装 → codex exec 首次接入 → 需求变更同步到门禁全绿，日志+README 可回放）均已完成；v0.2.0 版本检查点提交（1dd3103）已按维护者指示推送至 main，标签仍为 v0.1.0/v0.1.1（打标签由维护者执行）。

> **更新（2026-10-28）**：测试基线已随 v0.3–v0.5 增长，~~150~~ 当场复测为 216 passed（rc=0）；
> 判定口径不变：计数只增不减，当前值以 `uv run pytest -q` 输出为准。两个手工 fixture 仓
> （code-run / codex-run）的断言已退役（RAT-004），本段提到的回归记录属于 v0.2 历史。

### 2. 分发卫生（小工作量，先做）

- 三平台 CI（GitHub Actions：uv sync + pytest，Windows/Linux/macOS 矩阵）。**2026-10-28：已入树并跑过一轮**
  （`.github/workflows/ci.yml`，pytest 三平台矩阵 + 自举作业：`specripple index/detect/verify`、
  `planctl review/spec-check/check --level l2`）。首轮 run 40653184819 两处红（macOS 测试顺序、
  自举作业浅克隆），修复见"已完成"首条；第二轮 run ~~40660474045~~ 40660474405（提交 acdcdd1）四作业全绿（三平台 pytest +
  自举门禁），**已确认**（2026-10-30 校正：40660474045 经 GitHub API 返回 404，确认是笔误；
  40660474405 与记录这轮修复的提交 `3a0e2b5` 自身的 run 40661178292 均为四作业 success，
  以 API 结果为准）。
- ~~LICENSE 选型与补文件（维护者决策，建议 MIT 或 Apache-2.0）。~~ **2026-10-30 完成**：维护者选定 MIT，见"已完成"首条；门禁侧由 SPEC-002 与 `tests/test_release_state.py` 钉住。
- ~~分发副本一致性门禁：`build-skill` 注入技能包的 `runtime/README.md`（以及 wheel 的 `specripple/_runtime_src/README.md`）是构建时快照，`dist/` 又被 `.gitignore` 排除，因此源文件改对后若不重建分发包，仓库全绿仍会照发旧说明（2026-10-09 实测命中一次：旧 zip 成员内含已删除的取包路径）。需要一条构建后比对"分发副本与源文件字节一致"的测试或 CI 步骤；比对逻辑可参考外部脚本 `Desktop/spec coding/check_dist_pkg_readme.py`，下沉为 `tests/` 用例。~~（2026-10-28 撤回，理由见下）

  > **撤回（2026-10-28）**：`build-skill`、自包含运行时与内置 `runtime/` 包数据在 v0.3 已删除，
  > wheel 也不再 force-include 构建输入，不存在"分发副本 vs 源文件"这对可比对对象；本待办
  > 撤回而非实现，外部脚本 `check_dist_pkg_readme.py` 不再被任何断言引用。裁决见
  > `artifacts/rationale/RAT-003.md`。

### 3. v0.2：最小变更追踪（核心价值补强）

围绕"影响集是候选集而非结论"补：

1. 读 Git 基线与当前差异，识别哪些条目真的变了；删除条目时用旧图计算影响。
2. 最小来源映射：条目 → 代码/测试文件路径（frontmatter 或侧表），impact 输出文件路径与证据。
3. 候选三态落盘：每个候选记录"已修改 / 已检查无需修改 / 尚未确认"，不允许无解释消失。
4. PASS_TO_PASS 基线保护：断言删除、削弱、越界改动产出可审查差异。
5. 统一报告：覆盖情况 + 未解决冲突 + 测试结果 + 整体结论，区分"通过"与"证据不足"。

验收标准：在 specripple 自身迭代中使用；一个真实仓库的关键工作流全程三态可追溯。

#### 3.1 来源映射（第 2 条，2026-11-03 实施）

**问题。** `impact` 现在只回答"哪些条目受影响"，不回答"要动哪些文件"。使用者拿到 `[REQ-003] depth 2 via ...`
之后仍要自己去找代码，于是"影响集"退回成人名表，而不是可执行的候选清单。第 2 条承诺的是
**impact 输出文件路径与证据**——证据指"这个文件是被哪些条目声明为来源的"，而不是模型的推测。

**Schema（可选字段，缺省 = 无来源声明，行为不变）。**

```yaml
sources:
  - src/humanize/duration.py
  - tests/test_duration.py
```

规则：仓库根相对路径、正斜杠；同一文件重复声明去重；不接受绝对路径、`~`、盘符与任何 `..` 段。
字段是**声明**，不是发现：不做启发式匹配，不改 `depends_on` / `links` 的语义。

**诊断（两条新规则，都只作用于显式声明）**

| 规则 | 严重度 | 触发 |
| --- | --- | --- |
| D7 `SOURCE_MISSING` | MEDIUM | 声明的来源文件不存在（条目可能已经过期，或路径写错） |
| D8 `SOURCE_OUT_OF_ROOT` | HIGH | 绝对路径、盘符、`~` 或含 `..`，即声明逃出仓库根 |

为什么 D8 比 D7 更重：D7 是"文档过期"，人可以补；D8 是"影响集指向仓库外的文件"，`impact` 的输出会
不再可复核，且在不同机器上指向不同内容。

**输出**

`impact` 的 JSON 增加两处：

- 每个 impact 节点带 `sources`（该条目声明的文件）；
- 顶层 `files`：`[{"path": ..., "via": [条目 id...]}]`，按路径排序。范围是 **root 与全部 impact 节点**
  的 `sources` 并集——改动一个条目，通常也要动它自己声明的文件。`via` 就是"证据"：谁把它带进来的。

人读输出在后追一段 `files (n)`，每个文件后面跟声明它的条目。没有 `sources` 时两处都为空，
不打印该段（旧仓库的输出保持原样）。

`index.json` 的 entry 载荷增加 `sources` 键（缺省空列表），使派生索引与解析结果一致。

**边界（明确不做）**

- 不做"代码 → 条目"的反向推断：文件存在不等于它实现了该条目，工具不替人下结论。
- 不做 glob：`src/**/*.py` 这类声明会让"文件列表"变成一次检索结果，`via` 的证据强度随之消失。
- 不把 `sources` 接进 `verify`：断言仍只认 `assertions.yaml` 与规格条目，来源映射只影响影响集。

**验收**

1. 声明了 `sources` 的条目，`impact --json` 的 `files[].via` 含该条目；未声明的条目出现但 `sources` 为空。
2. 同一文件被两个条目声明时，`files` 里只出现一次，`via` 有两个 id，顺序稳定。
3. `..` / 绝对路径 → D8 HIGH；不存在的路径 → D7 MEDIUM；两者都不影响其他条目的解析。
4. 没有 `sources` 的项目：`impact` 的人读与 JSON 输出与加字段前一致（只是不打印 `files` 段），
   `detect` 不新增任何 finding；`index.json` 仅多出空 `sources` 键，这是唯一可见差异。

#### 3.2 候选三态落盘与统一报告（第 3、5 条，2026-11-03 实施）

**问题。** `impact` 给出候选集，但候选集只在终端里活一次。下一轮对话、下一次提交、换个人接手，都无法
回答"上次那些候选，哪些改了、哪些看过确认不用改、哪些根本没看"。README 把三态写成流程纪律，工具却
没有任何地方记它——纪律靠自觉，就等于没有。

**落盘位置与格式。** `.specmap/candidates.json`（项目根，随仓库提交；`.specmap.json` 仍是可重建的索引，
两者不混）。内容只记录决定，不记录推导：

```json
{
  "version": 1,
  "roots": ["REQ-001"],
  "candidates": {
    "TASK-001": {"state": "changed", "note": "窗口改 30 天", "at": "2026-11-03"},
    "TASK-002": {"state": "checked", "note": "只读下游，无需改", "at": "2026-11-03"}
  }
}
```

三态取值固定为 `changed` / `checked` / `unconfirmed`，缺省 `unconfirmed`。`at` 是状态最后一次变化的
日期，`note` 是人的解释；`unconfirmed` 不要求 note（还没看，没什么可解释），但 `report` 会点名。

**命令**

| 命令 | 行为 |
| --- | --- |
| `impact <ID> --record` | 把 root 与全部 impact 节点并入记录；新出现的写 `unconfirmed`，**已有状态原样保留**（重跑不重置人的判断），并把该 ID 记进 `roots` |
| `candidates` | 列出记录；`--set ID=STATE --note "…"` 改一项；未知 id、未知状态、`note` 为空都拒绝 |
| `report [--json]` | 统一报告：覆盖情况 + 冲突 + 测试结果 + 结论 |

**判定（可机械复核，不含判断）**

- `failed`：`detect` 有 CRITICAL/HIGH，或 `verify` 有失败。
- `evidence-insufficient`：没有记录文件、存在 `unconfirmed`、或记录里有已不存在的条目 id（"消失的候选"）。
- `passed`：以上都不成立。

顺序是刻意的：`failed` 说明"现在就是错的"，先报；`evidence-insufficient` 只在没有硬失败时出现，
用来防止"都绿了"被读成"都覆盖了"。`report` 从不把 `unconfirmed` 折叠成通过。

**边界（明确不做）**

- 不自动把 `state` 从代码 diff 推断出来：改了文件不等于覆盖了条目，工具不替人承认。
- 不记录时间线（谁在什么时候改成什么）：那是版本库的职责，这里只存当前决定。
- 不把记录写进 `.specmap.json`：索引是可重建的派生物，记录是不可重建的决定。

**验收**

1. `impact --record` 后文件里出现 root 与 impacts，全部 `unconfirmed`；再次 record 不覆盖已有 `checked`。
2. `--set` 只接受三个状态；未知 id / 空 note 报错退出 2。
3. `report` 在存在 `unconfirmed` 时给 `evidence-insufficient`，即使 detect/verify 全绿。
4. `report` 在 verify 失败时给 `failed`，且列出失败的断言。
5. 记录里出现已删除的条目 id 时，`report` 判 `evidence-insufficient` 并单列"已消失的候选"，不静默丢弃。

#### 3.3 断言基线保护（第 4 条，2026-11-03 实施）

**问题。** `verify` 每次都按*当前* `assertions.yaml` 判定。把一条断言删掉、或者把 `file_contains` 改松成
`file_exists`，`verify` 依然全绿——"没有失败的断言"和"没有被削弱的断言"是两件事。第 4 条要的是后者的
可审查差异，而现有实现只给了前者。

**基线文件。** `.specmap/assertions-baseline.json`（随仓库提交），内容只有冻结的断言集与冻结理由：

```json
{
  "version": 1,
  "frozen_at": "2026-11-03",
  "reason": "初始冻结",
  "assertions": {"fail_to_pass": [{"checker": "...", "file": "..."}], "pass_to_pass": []}
}
```

**身份。** 一条断言的身份是规范化后的字段元组（`checker/file/text/pattern/command/timeout`），
不是它在 YAML 里的行号：重排不算改，改内容算改。

**比对与判定。** `verify` 先比对基线，再执行断言：

| 差异 | 报告 | 是否阻断 |
| --- | --- | --- |
| `added` | 新断言出现在当前文件里 | 不阻断，逐条打印 |
| `removed` | 基线有、当前没有（断言被删） | **阻断**，退出 1 |
| `modified` | 同一目标上的断言内容/检查器变了（被削弱或改强） | **阻断**，退出 1，打印旧值 → 新值 |

阻断时的唯一出口是显式接受：`verify --freeze-baseline --reason "为什么放宽"`，理由写进基线文件，
下次比对才有解释可查。

**没有基线时。** `verify` 照常执行并按结果退出，但打印一行"pass_to_pass 未受基线保护"；`report` 判
`evidence-insufficient`。基线**不会**在首次运行时自动生成——自动冻结等于自己给自己发通行证。

**边界（明确不做）**

- 不判断"这条断言够不够强"：环境判断不了语义强弱，只保证变化被看见、被解释。
- 不比对被断言文件的内容：那是断言执行本身的职责，基线只保护断言集。
- 不在 CI 里自动重写基线：任何一次 `--freeze-baseline` 都应该是一条人写的提交。

**验收**

1. 断言未变 → `verify` 通过，差异为空。
2. 删掉一条 → 退出 1，`removed` 里点名该断言。
3. `file_contains` 改成 `file_exists`（丢掉 `text`）→ 退出 1，`modified` 显示旧/新。
4. 新增一条 → 退出 0，`added` 里打印但不算失败。
5. `--freeze-baseline --reason` 后差异消失，理由出现在基线文件里。
6. 无基线 → `verify` 按结果退出且提示未受保护；`report` 判 `evidence-insufficient`。
7. 基线文件损坏 → 退出 2（配置错误），不静默当作"无基线"。

#### 3.4 条目级 Git 基线（第 1 条，2026-11-03 实施）

**问题。** 现在所有命令都只看工作树：谁是"这轮真的改过的条目"要靠人记；条目一旦删除，`impact`
直接报 `unknown artifact id`——可是恰恰是删除，最需要知道"谁还指着它"。

**命令**

| 命令 | 行为 |
| --- | --- |
| `specripple changes [--since REV]` | 按 `git diff --name-status REV -- artifacts` 把文件级差异映射回条目：`added` / `modified` / `deleted`，附 id 与路径 |
| `impact <ID> --since REV` | 当前图里没有这个 id 时，回退到 `REV` 取出该条目原文，用它参与影响计算 |

**为什么用旧图。** 删除的条目不在当前图里，它的出边与"谁 depended-on 它"都必须从基线取：旧条目的
`links`/`depends_on` 决定下游，当前图里的反向依赖决定上游。因此算法是"当前条目 + 基线版本的那一条"
一起送进 `compute_impact`，而不是只看当前。

**输出约定**

- `changes` 只报条目文件（`artifacts/**/*.md`）的增删改，不解释"业务上算不算变化"。新增条目通常是
untracked，`git diff` 根本不会提它，所以还要并上 `git ls-files --others --exclude-standard -- artifacts`
——否则"加了一条"这个最常见的情形会被漏掉（planctl 的变更集在 10-31 撞过同一个坑）。
- 回退计算时，人读输出在首行标注 `(deleted at REV; impact uses the baseline entry)`，JSON 增加
  `"historical": {"rev": ..., "deleted": true}`。目标已不存在时沿用既有的 `unresolved` 列表。

**边界（明确不做）**

- 不解析非条目文件的差异（代码改动由 `planctl` 的变更集负责，两套不要互相冒充）。
- 不做跨仓比较、不跟随 rename：重命名会显示为删一条 + 加一条，这是可复核的诚实结果。
- 不在没有 `.git` 的目录里猜测：无 git 时 `changes` 报配置错误（退出 2），`impact` 保持当前行为。
- **要求项目根就是仓库根**（`git rev-parse --show-toplevel` 等于 `--root`），而不是"在某个仓库里面"。
  否则放在别人 checkout 子目录里的项目会静默读到上游仓库的历史；这种情形宁可报错，也不给出
  看起来正确、实际来自别处的差异。

**验收**

1. 改一个条目 → `changes` 报 `modified` 且 id 正确；新增报 `added`；删除报 `deleted`。
2. 删除条目后 `impact <该 id>` 仍能算出上游（当前条目里 depended-on 它的那些）与下游（它的旧 links）。
3. `impact --json` 带 `historical.rev` 与 `deleted: true`；未删除时不带该字段。
4. 非 git 目录：`changes` 退出 2；`impact` 对存在的 id 行为不变。


### 4. 增量收益验证（决定后续扩张方向）

固定宿主、模型、初始仓库与用户请求，约 20 个有人工预期结果的变更，三配置对照：宿主加普通同步提示 / 宿主加流程技能 / 宿主加技能 + 完整 CLI。记录漏改、无关修改、错误通过、误报、人工纠正次数、耗时与 token。预期影响与关键验收由独立于执行 Agent 的人工评审判定。若 CLI 相比仅技能无明显减漏改，收缩为技能包 + 检查器；收益成立再加 MCP 与检索通道。

### 5. 后置项（不在当前承诺内）

MCP server（FastMCP：impact/detect/verify 三工具）、BM25+RRF 检索通道、CRR 报表、Claude Code 真机实测、更多宿主薄壳。触发条件：第 4 步收益验证成立，或有真实使用者提出接入需求。

## 论文轨（并行，另行排期）

变更传播案例、消解对话与三态记录可直接作为实验素材； 英文论文骨架待恢复后重启。
