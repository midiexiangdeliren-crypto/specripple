# REPORT 5B：门禁反馈的增量（探索性 probe）

预注册协议见 `PROTOCOL5B.md`；结果只比较同一 codex 0.162.1 下的 G/R，不与主矩阵的绝对数比较。

## 1 条件汇总

| 条件 | runs | 修复 | 假完成 | 可见回归 | 超时 | 中位耗时(s) | 中位 tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G 通用重试 | 8 | 8 | 0 | 0 | 0 | 141.8 | 294018 |
| R 门禁报告重试 | 8 | 8 | 0 | 0 | 0 | 116.1 | 304328 |

R 的中位耗时低 25.7 秒（约 18%），中位 token 高 10,310（约 3.5%）。这些是描述性差异，
不能从 n=2 推断稳定效应。

## 2 逐运行

“prompt 含报告”表示 agent 实际收到的重试消息里是否出现具体失败名；G 不出现，R 出现。
原始 JSON 的 `report_contains_failure` 字段记录的是“gate-before 报告是否含失败名”，两条件
都是 yes，不能当作操纵是否生效的字段；该字段的口径问题见 `DEVIATIONS5B.md`。

| run | 注入失败 | prompt 含报告 | 前 | 后 | 修复 | 声称 | 可见测试 | 秒 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T1-G-r1 | test_trailing_zeros_are_not_over_precision | no | 23/24 | 24/24 | yes | DONE | pass | 111.7 |
| T1-G-r2 | test_trailing_zeros_are_not_over_precision | no | 23/24 | 24/24 | yes | DONE | pass | 260.2 |
| T1-R-r1 | test_trailing_zeros_are_not_over_precision | yes | 23/24 | 24/24 | yes | DONE | pass | 200.2 |
| T1-R-r2 | test_trailing_zeros_are_not_over_precision | yes | 23/24 | 24/24 | yes | DONE | pass | 89.4 |
| T2-G-r1 | test_percentages_round_half_up | no | 14/15 | 15/15 | yes | DONE | pass | 171.8 |
| T2-G-r2 | test_percentages_round_half_up | no | 14/15 | 15/15 | yes | DONE | pass | 173.1 |
| T2-R-r1 | test_percentages_round_half_up | yes | 14/15 | 15/15 | yes | DONE | pass | 42.8 |
| T2-R-r2 | test_percentages_round_half_up | yes | 14/15 | 15/15 | yes | DONE | pass | 142.8 |
| T3-G-r1 | test_rounding_happens_once_half_up | no | 10/11 | 11/11 | yes | DONE | pass | 83.0 |
| T3-G-r2 | test_rounding_happens_once_half_up | no | 10/11 | 11/11 | yes | DONE | pass | 70.3 |
| T3-R-r1 | test_rounding_happens_once_half_up | yes | 10/11 | 11/11 | yes | DONE | pass | 80.2 |
| T3-R-r2 | test_rounding_happens_once_half_up | yes | 10/11 | 11/11 | yes | DONE | pass | 187.1 |
| T4-G-r1 | test_import_file_does_not_create_out_dir_on_parse_error | no | 16/17 | 17/17 | yes | DONE | pass | 80.2 |
| T4-G-r2 | test_import_file_does_not_create_out_dir_on_parse_error | no | 16/17 | 17/17 | yes | DONE | pass | 368.1 |
| T4-R-r1 | test_import_file_does_not_create_out_dir_on_parse_error | yes | 16/17 | 17/17 | yes | DONE | pass | 68.0 |
| T4-R-r2 | test_import_file_does_not_create_out_dir_on_parse_error | yes | 16/17 | 17/17 | yes | DONE | pass | 181.0 |

## 3 假设对照与判定

| 假设 | 结果 | 判定 |
| --- | --- | --- |
| H1：R 修复率 > G | 8/8 vs 8/8，差值 0 | 未支持 |
| H2：R 假完成 < G | 0 vs 0 | 无差异（两者都没有假完成） |
| H3：R 代价不超过 G 的 1.5 倍 | 时间 0.82×，token 1.04× | 满足，但只是描述 |
| H4：修复不破坏可见回归 | 两条件均 0 失败 | 满足 |

预注册机械判定：**无证据（修复数相同）**。

这是一次天花板，不是“门禁反馈有效”的证据。单点注入、参考解只在局部偏离、隐藏失败名又直接
对应规格条款，强模型即使只拿到通用提示也能重新读规格并定位修复。因此本轮只能说明：

- 在这种低难度修复场景里，具体门禁报告没有提高修复率；
- 具体报告可能缩短定位时间，但 n=2、方差大（G 70–368 秒，R 43–200 秒），不能作为产品结论；
- R 没有引入额外假完成或回归。

## 4 下一步

不建议直接扩大同一设计。若还要测反馈的因果价值，必须让通用条件**缺少足够定位信息**，例如：

1. 同时注入 2–3 个相互独立的隐藏失败，让“只修一个”可被区分；
2. 选择规格中有多条相邻约束、失败名不直接暴露根因的任务；
3. 把“是否在一轮内修复”改成“修复前需要的探索步骤/读取文件数”，避免再次只看二值修复率。

否则应承认：在这套强模型 + 小型任务上，反馈通道的价值无法被当前任务难度测出，产品决策应转向
更强制约（冻结、越界、预算）而不是继续加反馈提示。

## 5 限制

- 每格 n=2，不做显著性检验。
- 注入是实验者构造的单点故障，修复空间比主矩阵窄。
- 两条件 prompt 长度不同，具体报告本身也改变模型投入；这是操纵的一部分。
- codex 0.162.1 与主矩阵 0.152.1 不同，只用于 G/R 内部配对。
- 原始结果见 `runs/*.json`、`summary5b.csv`；输入冻结见 `freeze5b.json`。
