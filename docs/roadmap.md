# 路线图

更新日期：2026-10-30。带优先级与触发条件；已完成项移入 `docs/development-plan.md`，历史设想见归档目录。

> **v0.3.0 变更（10-22）**：技能分发链已移除（`build-skill` / `init --host` / 自包含运行时 / 指纹清单）。
> v0.2 时期与技能包、分发副本相关的计划项已从下表撤回，撤回记录见本节末注。

## 方向声明

specripple 的差异点不是"有变更闭环"（Spec Kit 的 Living/Flow-Back Spec 与 OpenSpec 都已具备），而是：**同一模型、同一任务下，是否减少漏改、说明影响依据、并对错误完成给出更可靠的阻断。** 路线图围绕这个可验证命题排布；不能支撑该命题的能力（更大的平台、更多检索通道）一律后置。

## 近期（当前改造收尾后）

| 项 | 内容 | 完成判据 |
| --- | --- | --- |
| 发版 | 维护者审阅本轮改动，提交、打标签、推 GitHub | 标签 + release 附件（`uv build` 的 wheel/sdist）。**2026-11-06**：版本号 0.5.0 → 0.6.0，CHANGELOG 顶部改为 `v0.6.0 (2026-11-06)` 并把此前两个 `unreleased` 段落标为 bundled；`uv build` 本地产出 `specripple-0.6.0-py3-none-any.whl` / `.tar.gz`（`License-Expression: MIT`）。注解标签 `v0.6.0` **已在本地创建**（指向 `96fb09f`）；`git push origin main` 与 `git push origin v0.6.0` 在当日因 `Recv failure: Connection was reset` 未完成，需重试——标签已存在，不要再 `git tag` 一次 |
| CI | GitHub Actions：uv sync + pytest，Windows/Linux/macOS 矩阵 | ~~三平台全绿徽章（工作流已入树，首个远端跑绿后补徽章）~~ → 三平台 + 自举作业全绿（run 40660474405 对应 acdcdd1；当前 HEAD 3a0e2b5 的 run 40661178292 亦四作业全绿，2026-10-28）。不挂徽章：私有仓的 GitHub 徽章需要带 token 才渲染，而带 token 的 URL 不能进仓库；状态以 run 记录与 CHANGELOG 为准。**2026-11-06**：自举作业接上新门禁——`review --native-tests`、`verify`（比对断言基线）、`check --level l2 --require-accepted`；工作流是否带这两个 flag 由 `test_ci_runs_the_accepted_gate_and_the_native_oracle` 钉住 |
| LICENSE | ~~选型并补文件（维护者决策）~~ → 维护者 2026-10-30 选定 **MIT**：新增 `LICENSE`、`pyproject.toml` 的 `license` 字段与 README 指向；`tests/test_release_state.py` 断言三处一致 | 仓库根有 LICENSE，README 引用 |

> **进展（2026-10-28）**：`.github/workflows/ci.yml` 已入树。除三平台 pytest 矩阵外，
> 另有一个自举作业跑 `specripple index / detect --fail-on HIGH / verify` 与
> `planctl review / spec-check / check --level l2`；~~工作流尚未在远端跑过，判据仍是
> 首个推送后的三平台全绿。~~
>
> **更新（2026-10-30）**：首轮 run 40653184819 两处红（macOS 遍历顺序、浅克隆取不到归档
> 提交），修复后第二轮 run 40660474405（提交 acdcdd1）四作业全绿（ubuntu / windows / macos
> pytest + 自举门禁），记录这轮修复的提交 3a0e2b5 自身也跑出全绿的 run 40661178292，判据已满足；
> "补徽章"这一形式要求随私有仓的 token 限制撤回，理由见 CI 行。
> 判决记录见 `docs/development-plan.md` 第 1 节与 `CHANGELOG.md` v0.5.0。
>
> 另经 GitHub API 核对：当前仓库创建于 2026-10-21（旧仓已删），远端目前没有标签和 Release；
> v0.1.x 标签只存在于本地，发布时需按新仓重新打。

> **进展（2026-10-30，首次完整闭环）**：`docs/plans/` 已入仓，`check --level l2` 不再返回
> E0 警告。三条真实缺陷——REVIEW 标题随检出目录漂移、`bind` 产物被判为代码、计划层首启后
> 引用扫描扫进夹具与历史快照——各自走完 计划 → 规格 → 红测试 → 实现 → 冻结 → 评审，
> 任务已归档到 `docs/plans/archive/`，主题文档为 v2。这同时满足 v0.2 的验收条款
> （见下节）。~~已知问题：`planctl close` 把结论里任何全角左括号当成未填占位符而拒绝关闭，
> 本轮以改写措辞绕过，修复待排期。~~ 同日晚些时候已修复：SPEC-401 改为整行匹配 `## 结论`
> 并只拒绝缺失/为空/模板残留，标点不限；五条新增回归，主题文档 `close-conclusion` 冻结。

> **撤回（2026-10-28）**：原"分发副本一致性"一行随 v0.3 移除分发链一并撤回，原文为
> ~~分发副本一致性 | 构建后比对技能包/wheel 内嵌 README 与源文件（测试或 CI 步骤；见 development-plan 第 2 节） | 副本与源文件不一致即失败~~。
> 撤回理由：`build-skill`、自包含运行时与内置 `runtime/` 已不存在，wheel 也不再 force-include
> 构建输入，没有"副本与源文件"这对对象可比对；发版判据同步由"zip 技能包"改为 wheel/sdist。
> 裁决见 `artifacts/rationale/RAT-003.md`。

## 已移入 development-plan（已完成）

- 无遥测声明：`README.md` 已明确"无遥测、无网络调用（uv 安装依赖除外）"，判据满足，本项已完成并移入 `docs/development-plan.md` 的已完成清单。

## v0.2：最小变更追踪

见 `docs/development-plan.md` 第 3 节全文（Git 基线 diff、代码/测试文件映射、候选三态落盘、PASS_TO_PASS 基线保护、统一报告区分"通过/证据不足"）。验收：在 specripple 自身迭代中真实使用一个完整周期。

> **2026-10-30**：验收条款已满足。`docs/plans/` 下的三条任务完成了一次完整周期，
> 判决见 `CHANGELOG.md` v0.5.0 的「First plan → spec → code → evidence loop」一节。
>
> **2026-11-03 进展**：第 2 条（最小来源映射）已实施——条目用 `sources` 声明治理的代码/测试文件，
> `impact` 输出文件清单与"谁声明了它"的证据，D7/D8 覆盖路径过期与逃出仓库根（SPEC-601，
> `docs/development-plan.md` §3.1）。第 3、5 条（三态落盘、统一报告）同日落地：候选记进
> `.specmap/candidates.json`，`report` 以 `failed` → `evidence-insufficient` → `passed` 的优先级判定，
> 未确认与已消失的候选都不会被读成通过（SPEC-602，§3.2）。仍未做：第 4 条 PASS_TO_PASS 的跨变更
> 基线比对——现有 `verify` 的 FAIL_TO_PASS/PASS_TO_PASS 是断言级，不是上一轮结果与这一轮结果的对照。

## 收益验证实验（扩张的门槛）

三配置对照（普通同步提示 / 流程技能 / 技能 + 完整 CLI）× 约 20 个有人工预期的变更 × 关键场景重复。指标：漏改数、无关修改数、错误通过数、误报数、人工纠正次数、耗时、token。判定：CLI 相比仅技能无显著减漏改 → 收缩为技能包 + 检查器；收益成立 → 才启动下表后置项。

> **2026-10-30 实验五 pilot（path B）**：先做了一轮更窄的预注册实验——4 任务 × 3 条件（A 裸任务 / B 规格 / C 规格 + 门禁）× 2 重复 = 24 次 codex 运行。A 112/134 断言、8 次假绿、2 次可见回归；B 133/134、1 次假绿；C 134/134、0 假绿，且 8/8 首轮过门禁（反馈通道未触发）。规格本身是主要增益来源；C 与 B 只差 1 条断言，既不足以证明门禁反馈的独立价值，也不足以触发下表的扩张项。下一步是把任务难度提高到 B 也会失败的区间，并增加每格重复数；报告与原始结果见 `experiment5/results/REPORT5.md`。

## 后置池（按触发条件启动）

| 项 | 触发条件 |
| --- | --- |
| MCP server（FastMCP：impact/detect/verify 三工具） | 收益验证成立；或 ≥2 家宿主出现结构化调用需求。MCP 改善接入体验，不提高影响分析正确性 |
| BM25 + RRF 检索通道（补缺链候选） | 三态记录显示"缺链候选"是漏改主因时优先；先于向量方案 |
| CRR / 对齐质量报表 | 论文实验阶段需要批量指标时 |
| Claude Code 真机实测 | 维护者恢复该决策时（D12 遗留） |
| 多 feature / 共享 constitution 布局的 Spec Kit 导入、来源映射、重新导入 | 出现真实多 feature 用户时 |
| Codex 沙箱注记之外的其他宿主薄壳（Copilot/Cursor 专有文件） | 对应宿主出现真实使用者 |

## 明确不做

Web UI；自研 LLM 编排（宿主承担）；PyPI 发布（维护者决策，git 直装）；把"所有工件自动保持一致"作为产品承诺——输出的是有依据的候选集与可执行验收，判断留给人。
