# 路线图

更新日期：2026-10-28。带优先级与触发条件；已完成项移入 `docs/development-plan.md`，历史设想见归档目录。

> **v0.3.0 变更（10-22）**：技能分发链已移除（`build-skill` / `init --host` / 自包含运行时 / 指纹清单）。
> v0.2 时期与技能包、分发副本相关的计划项已从下表撤回，撤回记录见本节末注。

## 方向声明

specripple 的差异点不是"有变更闭环"（Spec Kit 的 Living/Flow-Back Spec 与 OpenSpec 都已具备），而是：**同一模型、同一任务下，是否减少漏改、说明影响依据、并对错误完成给出更可靠的阻断。** 路线图围绕这个可验证命题排布；不能支撑该命题的能力（更大的平台、更多检索通道）一律后置。

## 近期（当前改造收尾后）

| 项 | 内容 | 完成判据 |
| --- | --- | --- |
| 发版 | 维护者审阅本轮改动，提交、打标签、推 GitHub | 标签 + release 附件（`uv build` 的 wheel/sdist） |
| CI | GitHub Actions：uv sync + pytest，Windows/Linux/macOS 矩阵 | 三平台全绿徽章（工作流已入树，首个远端跑绿后补徽章） |
| LICENSE | 选型并补文件（维护者决策） | 仓库根有 LICENSE，README 引用 |

> **进展（2026-10-28）**：`.github/workflows/ci.yml` 已入树。除三平台 pytest 矩阵外，
> 另有一个自举作业跑 `specripple index / detect --fail-on HIGH / verify` 与
> `planctl review / spec-check / check --level l2`；工作流尚未在远端跑过，判据仍是
> 首个推送后的三平台全绿。

> **撤回（2026-10-28）**：原"分发副本一致性"一行随 v0.3 移除分发链一并撤回，原文为
> ~~分发副本一致性 | 构建后比对技能包/wheel 内嵌 README 与源文件（测试或 CI 步骤；见 development-plan 第 2 节） | 副本与源文件不一致即失败~~。
> 撤回理由：`build-skill`、自包含运行时与内置 `runtime/` 已不存在，wheel 也不再 force-include
> 构建输入，没有"副本与源文件"这对对象可比对；发版判据同步由"zip 技能包"改为 wheel/sdist。
> 裁决见 `artifacts/rationale/RAT-003.md`。

## 已移入 development-plan（已完成）

- 无遥测声明：`README.md` 已明确"无遥测、无网络调用（uv 安装依赖除外）"，判据满足，本项已完成并移入 `docs/development-plan.md` 的已完成清单。

## v0.2：最小变更追踪

见 `docs/development-plan.md` 第 3 节全文（Git 基线 diff、代码/测试文件映射、候选三态落盘、PASS_TO_PASS 基线保护、统一报告区分"通过/证据不足"）。验收：在 specripple 自身迭代中真实使用一个完整周期。

## 收益验证实验（扩张的门槛）

三配置对照（普通同步提示 / 流程技能 / 技能 + 完整 CLI）× 约 20 个有人工预期的变更 × 关键场景重复。指标：漏改数、无关修改数、错误通过数、误报数、人工纠正次数、耗时、token。判定：CLI 相比仅技能无显著减漏改 → 收缩为技能包 + 检查器；收益成立 → 才启动下表后置项。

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
