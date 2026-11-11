# specripple

面向 AI 编程代理的"变更驱动多工件对齐"工具：你改需求，agent 列出带证据的影响集、传播编辑、与你逐题消解冲突，并用可执行验收把住完成关——而不是直接宣称"做完了"。

产品是**命令行工具 + 生命周期钩子**；全部判定零 LLM、可机械复核。

## 状态

v0.6.0（2026-11-06）：门禁从"建议"变成"约束"。`review` 写出 `.planctl-hook/evidence.json`；
`check --level l2 --require-accepted` 在证据过期、或任一 active 条目未验证时拒绝通过，
绿色不再等于"accept 被跳过"。CI 的自举作业跑 `review --native-tests "uv run --no-sync pytest -q"`
（全仓 305 条测试，约 79s）与 `specripple verify`（断言集已冻结，删一条或改松一条会被基线比对
拦下）；14 条 active 规格全部 verified。

v0.5.0：`planctl` 的**变更入口**（P3）落地。`delta` 把"人改规格"翻译成 agent 的任务包 `SPEC-DELTA.md`：
条目的 `accept`/`scope` 变了才叫 `exec`（可以动代码），只是正文变了就是 `textual`（零代码改动），
正文变了却没补断言是 `unsupported`（error）。钩子里跑 E11（改动越出 scope）、E15（没让它改它改了）、
E17（公共签名被悄悄改）、E18（ΔLOC 超预算或整文件重写），全部基于一次 `git diff` 与一次 AST，毫秒级。
scope 写窄了只能走 `expand` 申请，不能自行扩大改动面。同一版本起，仓库用这套门禁约束自己：
`artifacts/` 与 `assertions.yaml` 在仓库根，`docs/specs/windows-encoding.md` 是首个真实主题，
CI（`.github/workflows/ci.yml`）既跑产品测试也跑自举门禁。

v0.4.0：**证据层**（P2）落地。`docs/specs/` 里的条目除了声明 scope，还能声明验收命令；
`freeze` 把这些断言与断言文件的内容摘要冻结进 `<topic>.lock.json`，`review` 真跑一遍并产出 `REVIEW.md`。
跑绿了但没读过 scope 的条目标 `unverified`（E13），断言被改宽的报 E14——不在报告里出现，只可能因为没跑。

v0.3.0：**纯 CLI + 生命周期钩子**。技能分发链（`build-skill`、`init --host`、内置运行时、自包含技能包）已整体移除——产品的接入点是命令行与 `Stop` 钩子，不再需要往宿主目录里装配技能。见 [CHANGELOG.md](CHANGELOG.md) 与 [docs/architecture.md](docs/architecture.md)。

v0.2.0（2026-09-20）曾是 skill-first 形态，相关设计与迁移记录保留在 `docs/migration.md` 与 `docs/archive/` 里作历史参考。

## 快速开始（60 秒）

```bash
uvx --from git+https://github.com/midiexiangdeliren-crypto/specripple specripple demo
```

## 装进你的项目

```bash
uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple
cd your-project
specripple index              # 解析 artifacts/**/*.md，重建 index.json
specripple detect             # 规则层 D1–D6，报告模式
specripple verify             # 按 assertions.yaml 跑验收
```

不需要装进 `.agents/skills/`，也不需要宿主专有文件：所有能力都在命令行上，退出码 0 / 1 / 2 就是结论。

计划文档这一层由同仓库的 `planctl` 负责（单文件、零依赖），它通过 `Stop` / `SubagentStop` 钩子在 agent 宣布完成时自动对齐：

```bash
python planctl/planctl.py install-hooks   # 挂进 .codebuddy / .workbuddy 的项目配置
```

## 一次对齐怎么跑

你改完需求，按一条固定链路调用：`specripple index` → `detect`（报告模式）+ `impact --record`（带证据链的影响候选集，落盘到 `.specmap/candidates.json`）→ 宿主编辑受影响工件与代码，并把每个候选标成三态之一：`changed`（已修改）/ `checked`（已检查无需修改）/ `unconfirmed`（尚未确认——默认值，图上不可达不等于"不受影响"）→ 冲突一次一题消解并落 rationale 条目 → 门禁 `detect --fail-on HIGH` + `verify`（FAIL_TO_PASS / PASS_TO_PASS 断言，含跑真实测试的 `command` 检查器）→ `specripple report` 给出 `passed` / `failed` / `evidence-insufficient` 三种结论之一。

三态不是提示词里的纪律，而是有文件的东西：`unconfirmed` 会一直留在记录里，`report` 会点名它，
并把"记录里提到但条目已删除"的候选单列为 vanished，而不是让它悄悄消失。

## 确定性核心

- `specripple index` — 解析 `artifacts/**/*.md`（YAML frontmatter：id / type / status / depends_on / links / sources），校验，重建 `index.json`。
- `specripple changes [--since REV]` — 把 `git diff` 的条目文件差异映射回条目：`added` / `modified` / `deleted`。新增条目通常未跟踪，会一并算进来。
- `specripple impact <ID> [--since REV]` — 显式 links 出边加反向 `depends_on` 的 BFS 闭包，输出证据链；条目声明了 `sources` 时，再列出受影响条目声明的代码/测试文件路径与"谁声明的"。**条目已被删除时**回退到 `REV` 取出原文参与计算（上游取当前图、下游取旧图），并在输出里标注 `deleted at REV`。结果是候选集，不是结论。
- `specripple detect` — 零 token 规则层 D1–D8（悬空引用、重复 id、状态机、结构、残留标记、术语，以及 D7 声明来源不存在 / D8 来源逃出仓库根），`--fail-on <级别>` 作完成门禁。理解 Spec Kit 官方标记（`**Acceptance Scenarios**:`、`[NEEDS CLARIFICATION: ...]`）。
- `specripple impact <ID> --record` — 把候选集并入 `.specmap/candidates.json`，每个候选记 `changed` / `checked` / `unconfirmed`。重跑不重置已有决定。
- `specripple candidates [--set ID=state --note "…"]` — 查看或记录一项决定；未知 id、未知状态、空 note 都拒绝。
- `specripple report` — 统一结论：覆盖情况 + 冲突 + 测试结果。`failed` / `evidence-insufficient` / `passed` 三选一，**有未确认候选时不会说 passed**。
- `specripple verify` — 按 `assertions.yaml` 执行 file_exists / file_contains / file_not_contains / regex_match / command 五种检查器；任何失败非零退出；配置严格校验。它还会先比对断言基线：删掉或改松一条断言会退出 1 并打印旧值 → 新值，接受变化要显式 `--freeze-baseline --reason "…"`；没有基线文件时仍按结果退出，但会提示 `pass_to_pass` 未受保护。
- `specripple import-speckit <src>` — Spec Kit spec/plan/tasks/constitution 转条目仓库（黄金快照保护；`##`/`###`/`####` 级验收标题与官方加粗标签都归一化并归属正确故事）。
- `specripple demo` — 带真代码的端到端示例（复制到临时目录运行，不碰你的仓库）。

`sources` 是可选声明字段，写仓库根相对路径：

```yaml
sources:
  - src/refund.py
  - tests/test_refund.py
```

它只声明"这个条目的真值落在这几个文件"，工具不会据此推断"谁实现了谁"；`impact` 用它把影响集落成文件清单，并在每个文件后面标出声明它的条目。路径逃出仓库根（绝对路径、盘符、`~`、`..`）报 D8（HIGH），文件不存在报 D7（MEDIUM）。没写 `sources` 的仓库行为不变。

退出码统一：0 成功 / 1 检查未过 / 2 配置错误。

## 宿主适配

不生成任何宿主专有文件，也不往 `.agents/skills/` 里装配。宿主只要能执行命令行、读退出码，就能用：

- **Codex CLI** — 真机端到端实测（自主传播、交互式冲突消解，以及需求/代码/测试同轮对话更新且 verify 全绿的一次实测）。
- **Claude Code / Cursor / Copilot** — 通过 shell 或 MCP 调 CLI；未真机实测。
- **DeepSeek Harness**（dsh ≥ 0.1.5）— 零适配：把调用约定写进 AGENTS.md 即可。

## 文档

- [docs/architecture.md](docs/architecture.md) — 组件、数据流、宿主兼容事实
- [docs/migration.md](docs/migration.md) — Spec Kit 导入与历史迁移记录（v0.2 技能安装章节已作废）
- [docs/development-plan.md](docs/development-plan.md) — 当前状态与后续阶段
- [docs/roadmap.md](docs/roadmap.md) — 优先级、收益验证实验、明确不做
- [docs/archive/pre-skill-product/](docs/archive/pre-skill-product/) — 已被替代的历史规划文档（字节级归档）

## 开发

```bash
git clone https://github.com/midiexiangdeliren-crypto/specripple
cd specripple
uv sync
uv run pytest -q
```

仓库自身的门禁：`uv run specripple index / detect --fail-on HIGH / verify`，以及
`python tools/planctl.py spec-check`、`review --native-tests "uv run --no-sync pytest -q"`、
`check --level l2`。`review` 必须接上原生测试——没有独立 oracle 时，E16 只剩一半，
"未变更条目现在失败"这类回归看不见。CI 在 `.github/workflows/ci.yml` 里按同样顺序跑一遍
（ubuntu / windows / macos 三平台测试矩阵 + 一个自举作业）。

无遥测、无网络调用（uv 安装依赖除外）。许可证：[MIT](LICENSE)。

## 研究资料

本仓库同时存放支撑上述产品判断的研究线（`planctl` 生命周期门禁：35 条预先注册的 agent 轨迹、门禁决策回放、一次 233 文件迁移）：

- [RESEARCH.md](RESEARCH.md) — 研究线总览，含三条负面结论与九条机械规则
- [paper/](paper/) — 论文草稿；`paper/paper.html` 自带三张矢量图，浏览器直接打印成 PDF
- [PAPER-VIABILITY.md](PAPER-VIABILITY.md) — 投稿可行性评估：哪些结论站得住、哪些已被自己证伪、还缺哪些实验
