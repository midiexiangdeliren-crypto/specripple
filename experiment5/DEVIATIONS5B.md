# Deviations 5B

- 2026-10-31（正式运行前）：T4 的第一版注入是“重复 id 报错行号 +1”。夹具校验发现它同时命中
  `test_duplicate_line_points_at_the_second_record` 与 `test_duplicates_are_detected_after_unquoting`
  两条断言，不满足“单点注入”的预期。改为“先建输出目录再解析”，只命中
  `test_import_file_does_not_create_out_dir_on_parse_error`。修改发生在 `freeze5b` 与任何 agent
  运行之前，不影响数据。
- 2026-10-31（正式运行前）：codex 已从主矩阵的 0.152.1 升级到 0.162.1；按协议在 §4 记录，
  只做同版本 G/R 配对，不跨轮比较绝对数。模型仍为 `gpt-6.1-sol`，冒烟调用成功。
- 2026-10-31（全部 16 次运行结束后）：报告字段 `report_contains_failure` 实际记录“gate-before
  报告是否包含失败名”，两条件都是 true；它不能表示“agent 的 prompt 是否包含报告”。G 的
  `prompt_for` 从未拼接报告，R 的 `retry_prompt` 拼接。`REPORT5B.md` 已按操纵定义把该列改为
  “prompt 含报告”，并显式注明原始字段口径。该修正只影响报告可读性，不改变修复/假完成/回归
  计数，也不改变预注册判定；`freeze5b` 仍对应实际运行时的代码，没有在运行后重冻。
- 全部 16 次运行均完成、无超时。G/R 各 8 次，修复 8/8 vs 8/8，假完成 0/0，可见回归 0/0。
