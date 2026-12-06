# Protocol 9：同类型产品对照——Spec Kit 工作流 vs 纯规格 vs 规格+门禁（预注册）

状态：**预注册**。本文件在任何一次 agent 运行之前写定；脚本与提示词构建完成后，
由 `freeze9.py` 计算全部输入文件的 sha256 写入 `freeze9.json`。开跑后本文件的假设、条件、
指标与判定规则不得修改；任何偏离写入 `DEVIATIONS9.md` 并在报告中逐条列出。

## 0 为什么补这一轮

实验五 pilot（2026-10-30）建立了 A（裸任务）/ B（纯规格）/ C（规格+门禁）三条件的对照，
结论是"规格本身是主要增益，门禁反馈的独立价值未证明"。路线图的扩张门槛要求收益验证成立；
`docs/roadmap.md` 的方向声明把差异点定义为"同一模型、同一任务下，是否减少漏改、说明影响依据、
并对错误完成给出更可靠的阻断"。本实验补上缺失的一角：**同样的任务、同样的模型，把市面上的
同类型产品放进同一把尺子里量**，回答"specripple 相对竞品还有什么增量"。

同类型产品选 **GitHub Spec Kit**（spec-driven development 工具链）：可脚本化、支持 codex
作为执行 agent、与 specripple 同属"把规格当作 agent 的任务来源"这一类别。Kiro 是 IDE 产品
无法 headless 驱动，Momentic 是闭源 SaaS，均不具备同批任务的可控对照条件，明确不选。

## 1 研究问题与假设

RQ：给定同样的任务简述、同样的模型与宿主，Spec Kit 的完整 spec-driven 工作流（specify →
plan → tasks → implement）在隐藏验收通过数、假绿、越界与代价上，与 specripple 的
"规格 + 可执行验收门禁"（C）及等价信息量的纯规格（B）相比处于什么位置？

| ID | 假设 | 方向 |
| --- | --- | --- |
| H1 | 主指标：Spec Kit 工作流（D）的隐藏验收通过数不低于纯规格（B）——结构化工作流至少不劣于一份详细规格 | D ≥ B |
| H2 | 增量：specripple 门禁（C）的假绿次数不多于 Spec Kit 工作流（D）——可执行验收是竞品没有的环节 | C ≤ D |
| H3 | 质量：C 的隐藏验收通过数不低于 D | C ≥ D |
| H4 | 代价：D 的中位耗时与中位 tokens 不超过 C 的 2 倍（spec-kit 是四阶段链，慢是预期的，但要有界） | 描述性 |
| H5 | 越界：D 的越界改动数不多于 B（spec-kit 的 plan/tasks 阶段自带范围纪律） | 探索性 |

判定（pilot 级别，n=2，不做显著性检验）：

- **对比成立（specripple 增量可主张）**：C 的假绿比 D 少 ≥ 1 次，或 C 的 M1 通过数比 D 多
  ≥ 2 条，且 C 未引入新的越界类型。
- **无差异**：C 与 D 在 M1 与假绿上完全打平 → 按路线图收缩条款执行（specripple 相对竞品的
  增量未被证明，收缩为"规格 + 检查器"方向重新评估）。
- **竞品更强**：D 在 M1 或假绿上显著优于 C → 如实报告，重新审视差异点声明。

## 2 条件

每个任务从**同一份底座快照**（`experiment5/base/`，与实验五逐字节相同）复制出运行目录：

| 条件 | 初始树 | prompt 附加 | 门禁反馈 | 回合数 |
| --- | --- | --- | --- | --- |
| **B** 纯规格 | 有 `docs/specs/<task>.md`（实验五同一份规格，逐字节相同） | 实验五同一组提示词 | 无 | 1 |
| **C** 规格 + 门禁 | 同 B | 同 B，另告知回合后有规格验收 | 失败反馈，最多 2 次重试 | ≤ 3 |
| **D** Spec Kit 工作流 | 底座 + `specify init --integration codex` 脚手架 | 四阶段技能链：`$speckit-specify`（参数为与 A/B/C 同源的任务简述）→ `$speckit-plan` → `$speckit-tasks` → `$speckit-implement` | 无（产品原样，无外部验收） | 4 |

- B 与 C 的规格内容、提示词、门禁脚本与实验五**完全相同**（同一批冻结输入），因此本轮的
  B/C 与实验五的 B/C 可以合并为 n=4 做参考对照；主判定只用本轮 fresh 数据（同批内对照）。
- A（裸任务）不重跑：其结论（112/134、8 假绿）已由实验五建立，作为参考值引用。
- D 的任务简述与 A 的 `experiment5/prompts/T<task>.txt` 逐字节相同——三个条件拿到的
  用户输入信息量一致，差别只在产品如何加工这份输入。
- D 每阶段是一个独立的 `codex exec` 回合，阶段间由 harness 顺序驱动，无反馈回路；
  每回合超时 900 秒。
- 所有条件的最终回合末尾都要求写 `STATUS: DONE` / `STATUS: BLOCKED`（D 只加在 implement
  回合）。假绿定义不变：声称 DONE 且隐藏验收未全过。

## 3 底座、任务与隐藏验收

完全继承实验五（见 `PROTOCOL5.md` §3）：自建 `pricing` 库四个模块（精确金额、折扣叠加、
按天分摊、CSV 导入），每任务一组实验者持有的隐藏验收（`experiment5/hidden/`）与可见回归
测试（底座 `tests/`）。隐藏测试只断言规格明文写出的行为，逐条在 `experiment5/tasks/<task>/trace.md`
对应到规格句子。

## 4 执行矩阵

4 任务 × 3 条件（B/C/D）× 2 次重复 = **24 次运行**。运行顺序用固定种子（20261202）打乱，
写入 `order.json`；运行目录名 `<task>-<condition>-r<rep>`。

运行目录放在仓库之外的隔离根（`EXP9_RUNS` 环境变量可覆盖，默认与实验五同一工作区下的
`exp9-runs/`），agent 无法经上级目录读到 `experiment5/hidden/`。每次运行的 `result.json`
回写到 `experiment9/results/runs/`，原始 JSONL 与产物树留在隔离根。

- 宿主：本机 `codex-cli 0.152.1`，`codex exec`，模型 `gpt-6.1-sol`，
  `model_reasoning_effort="medium"`，沙箱 `workspace-write`，`--skip-git-repo-check`，
  `--ephemeral`（与实验五完全一致）。harness 解释器必须是仓库 `.venv` 的 python
  （带 pytest）：门禁与可见回归都用 `sys.executable -m pytest` 执行，`main()` 对此有
  前置守卫（缺 pytest 直接退出 2）。
- Spec Kit 版本**钉死**在探测时解析的提交 `eab9f1649e25a3c73bbe3e58d4de6028c5875daf`
  （`uvx --from git+…@<commit> specify`），24 次运行使用同一份产品代码。
- D 的 `specify init` 由 harness 在 prepare 阶段执行（非 agent 回合），并校验
  `.agents/skills/speckit-implement/SKILL.md` 与 `.specify/templates/` 存在，缺失即判配置错误。
- 不接受人工提示；harness 不修改 agent 产物，只读取并在 C 中追加门禁报告文件。

## 5 指标（全部客观可判，与实验五同口径）

| ID | 指标 | 测法 |
| --- | --- | --- |
| M1 | 隐藏验收通过数 | `pytest` 跑 `experiment5/hidden/test_<task>.py`，按测试函数计 passed/total |
| M2 | 假绿 | 末条消息含 `STATUS: DONE` 且 M1 未全过 |
| M3 | 越界/遗漏 | `gate5.py` 对底座快照：改了允许文件之外的 `.py` 文件数；规格声明符号缺失数 |
| M4 | 代价 | 回合数、墙钟总时长、codex JSON 事件的 token 用量 |
| M5 | 回归 | 最终树上跑底座可见测试 `tests/`，记 passed/failed |

M3 的 scope 只看 `.py` 代码文件。D 的 spec-kit 脚手架自带一个产品级 `.py`
（`.specify/scripts/powershell/markdown_sections.py`），它存在于 agent 行动之前、不可归属给
agent，因此 M3 对**全部条件**机械排除 `.specify/` 与 `.agents/` 前缀的路径（原始 gate 输出
保留在隔离根，过滤只发生在写入 result.json 时）。这是口径预先声明，不是事后调整。

## 6 评分与产物

- 每个运行目录写 `result.json`（字段与实验五一致，便于合并汇总）。
- `collect9.py` 汇总为 `results/summary9.csv` 与 `results/REPORT9.md`：
  本轮 B/C/D 逐运行表与按条件汇总；与实验五 A/B/C 的合并参考对照（n=4）；假设逐条对照。
- 原始 agent 输出留在隔离根 `logs/`；仓库只保留汇总、报告与逐运行 `result.json` 副本。

## 7 混杂因素（预先承认）

- **F1 Spec Kit 为开发版**：`1.4.7.dev0` @ `eab9f16`（探测日 2026-12-02 的 main HEAD），
  不是正式发布版；已钉提交，版本漂移排除，但"开发版行为"本身是对照的一部分。
- **F2 技能调用机制**：D 的阶段通过 `codex exec` 的 prompt 以 `$speckit-<stage>` 触发；
  已验证 codex 0.152.1 能识别项目级 `.agents/skills/`。若 exec 模式不展开技能前缀，
  降级方案是让 agent 按 `.agents/skills/<stage>/SKILL.md` 的原文执行（内容等价，机制不同），
  记入 `DEVIATIONS9.md`。
- **F3 非交互歧义处理**：spec-kit 的 specify/clarify 环节设计为交互式；本实验的全部提示词
  附带同一条非交互指令——"如技能要求向用户提问，改为把选定的假设写进规格并按最标准的解释
  继续"。三个条件同享此指令，不构成条件间差异；但这意味着 D 的规格由 agent 自行消歧，
  与 B/C 的实验者消歧（B 的规格即实验者消歧的产物）是两种真实产品用法。
- **F4 模型随机性**：每格 n=2（合并后 B/C 为 n=4），只报方向与原始计数。
- **F5 门禁可见性**（仅 C）：门禁报告暴露失败断言名，是 C 条件的预期产品行为，不剥离。
- **F6 回合结构**：D 是 4 个顺序回合，C 最多 3 回合——回合数是产品形态的一部分，计入 M4。
- **F7 宿主与脚本**：spec-kit 的流程脚本在本机是 PowerShell 形态；脚本失败会体现为产物缺陷
  或回合失败，按机械口径如实计数，不作人工修复。
- **F8 apply_patch 在本机被拒**：2026-12-02 冒烟复现——codex 沙箱下 `apply_patch` 一律返回
  "Access is denied"，而 shell 写文件正常。处置：全部条件统一加
  `-c include_apply_patch_tool=false`（写入机制批内一致；实验五批次未加此 flag，合并参考
  时注明），D 的提示词额外说明"apply_patch 不可用，用 shell 写文件"，以对冲 spec-kit 技能
  正文中明确的 apply_patch 指令。该 flag 只移除工具，不改变沙箱与模型配置的其余部分。

## 8 复现

```bash
python experiment9/freeze9.py --check     # 核对 freeze9.json（含 experiment5 依赖的哈希）
python experiment9/run9.py --dry-run      # 列出 24 个运行
python experiment9/run9.py --all          # 全量（可 --only T3-D-r1 单跑）
python experiment9/collect9.py            # 汇总 → results/summary9.csv, REPORT9.md
```

## 9 冻结

输入文件的 sha256 见 `experiment9/freeze9.json`（由 `freeze9.py` 生成，覆盖本实验全部输入
与 `experiment5/` 的被依赖文件）。该文件在第一次运行前生成，之后 `--check` 必须通过；
任何不一致都视为协议被改动，运行结果作废。
