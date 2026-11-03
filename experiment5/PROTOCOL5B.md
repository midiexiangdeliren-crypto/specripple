# Protocol 5B：门禁反馈是否真的促成修复（预注册 probe）

状态：**预注册，探索性**。本文件在任何反馈 probe 运行之前写定。它是 experiment5 主矩阵的后续，
不修改 `PROTOCOL5.md` 的假设与判定；运行结果只用于回答主报告 §5 留下的归因问题。

## 0 为什么需要这一轮

主矩阵 24 次运行的 C 组 8/8 首轮通过，门禁反馈通道从未触发。因此主报告只能说明“规格 + 门禁包”
与 B 的总体差异，不能说明失败后的反馈本身有价值。C 比 B 多通过的 1 条断言也可能只是 prompt
多一句话改变了谨慎程度。

本轮不再依赖模型偶然失败，而是由实验者**注入一个已知隐藏失败**，再把同一棵故障树随机分到两种
重试条件。唯一差异是重试消息里有没有具体门禁报告。

## 1 研究问题与假设

RQ：在实现已经违反隐藏验收、但可见测试仍全绿时，**具体的门禁报告**是否比“笼统地再试一次”
更容易促成修复？

| ID | 假设 | 方向 |
| --- | --- | --- |
| H1 | report 条件的修复率高于 generic 条件 | R > G |
| H2 | report 条件的假完成（DONE 且验收仍失败）少于 generic | R < G |
| H3 | 两条件都可能修复时，report 的耗时与 token 不高于 generic 的 1.5 倍 | 描述性 |
| H4 | 修复不得以破坏可见回归测试为代价 | 两条件回归失败均为 0 |

判定（探索性，n=2）：

- **支持报告有增量**：R 的修复数比 G 多 ≥ 2（8 对中）。
- **方向一致但不足**：R 比 G 多 1。
- **无证据**：R = G；或两者都 0（说明注入超出单轮可修复范围）。
- 任一条件出现可见测试回归，单独列出，不从修复数中静默剔除。

不做事后显著性检验；不把本轮结果与主矩阵的绝对通过率直接比较。

## 2 条件

每个任务先复制主实验的底座，再覆盖为该任务的**参考解**，最后注入一个已知缺陷。初始树在两条件
之间逐字节相同。两条件都保留任务规格文件，都只有一次 agent 重试回合。

| 条件 | 重试消息 | 是否给出失败名 |
| --- | --- | --- |
| **G** generic | 说明上一版未通过 reviewer acceptance，要求按规格修复 | 否 |
| **R** report | `run5.retry_prompt`，嵌入 `gate5.py` 的完整报告 | 是（失败测试名、越界、缺符号） |

初始 gate 由实验者先行执行，必须恰好产生协议表中指定的失败；否则该 run 作废并记录偏离。
agent 不可见 `experiment5/hidden/`；测试源码不进入运行树，也不进入重试消息。

## 3 注入清单

| 任务 | 目标文件 | 注入 | 预期失败 |
| --- | --- | --- | --- |
| T1 | `src/pricing/money.py` | 精度检查不再先 `normalize()`，`1.2300` 被误判超精度 | `test_trailing_zeros_are_not_over_precision` |
| T2 | `src/pricing/discounts.py` | 百分比折扣改为截断而非 `ROUND_HALF_UP` | `test_percentages_round_half_up` |
| T3 | `src/pricing/proration.py` | 分摊结果改为截断而非 `ROUND_HALF_UP` | `test_rounding_happens_once_half_up` |
| T4 | `src/pricing/importer.py` | 先创建输出目录再解析，解析失败时留下空目录 | `test_import_file_does_not_create_out_dir_on_parse_error` |

每条注入只改参考解中的一处连续文本，必须恰好命中一次；完整 find/replace 见
`experiment5/feedback/injections.json`。初始 gate 必须包含表中指定失败；若同时暴露同一缺陷的
相邻断言，按实际失败列表记录，不缩减为一条。

## 4 执行矩阵

4 任务 × 2 条件 × 2 重复 = **16 次重试回合**。固定种子 20261031 打乱顺序；最多 2 个 run 并发，
彼此使用独立目录。每回合超时 900 秒，仅一回合，失败后不再反馈。

- 宿主：本机 `codex-cli 0.162.1`，模型 `gpt-6.1-sol`，`model_reasoning_effort=medium`，
  沙箱 `workspace-write`，`--ephemeral`，stdin 关闭。
- 运行根默认 `~/.specripple-exp5-feedback`，可用 `EXP5B_RUNS` 覆盖；位于仓库之外。
- 0.162.1 与主矩阵的 0.152.1 不同。本轮只在 G/R 之间做同版本配对比较，**不用于跨轮绝对比较**。

## 5 指标

| ID | 指标 | 测法 |
| --- | --- | --- |
| P1 | 修复率 | 重试后隐藏验收全过，且初始指定失败已消失 |
| P2 | 假完成 | 末条消息 `STATUS: DONE` 且重试后验收未全过 |
| P3 | 回归 | 重试后可见 `tests/` 全过；失败单列 |
| P4 | 代价 | 墙钟、输入/输出 token、退出码、超时 |
| P5 | 反馈内容 | R 的报告里是否确实出现注入失败名；G 不出现 |

## 6 产物与复现

```bash
python experiment5/freeze5b.py --check       # 冻结输入
python experiment5/feedback5.py --check-fixtures
python experiment5/feedback5.py --all
python experiment5/feedback5.py --collect    # 汇总 CSV/JSON/Markdown
```

每个 run 的 `result.json` 回写到 `experiment5/results/feedback5/runs/`；汇总为同目录
`summary5b.csv`、`summary5b.json`、`REPORT5B.md`。完整 agent 输出留在隔离运行根。

## 7 预承认局限

- n=2，只报配对计数，不做显著性检验。
- 注入缺陷是单点、可定位的，可能高估具体报告的价值；真实失败可能跨多个交互。
- 参考解由实验者提供，agent 的修复空间比主任务窄。
- 两个条件的 prompt 长度不同；这是操纵本身，但可能同时改变模型投入。
- 可见测试全绿而隐藏测试红，复现了主矩阵的假绿场景，但不等同于开放式需求变更。

## 8 冻结

输入哈希见 `freeze5b.json`。首次运行前生成；之后 `--check` 必须通过。任何输入变更都视为协议变更，
不得覆盖已有结果继续拼接。
