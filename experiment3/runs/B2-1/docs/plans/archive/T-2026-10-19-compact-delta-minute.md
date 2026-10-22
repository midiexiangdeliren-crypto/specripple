---
kind: task
task: T-2026-10-19-compact-delta-minute
topic: compact-delta
status: closed
opened: 2026-10-19
targets: [src/humanize/duration.py, README.md, AGENTS.md, src/humanize/time.py, CHANGELOG.md]
outcome: merged
closed: 2026-10-19
superseded_at: 2026-10-19
superseded_by: docs/plans/compact-delta.md
merged_into_version: 4
---
# 任务：T-2026-10-19-compact-delta-minute

主题文档：docs/plans/compact-delta.md

## 计划

- 依据：docs/plans/compact-delta.md（2026-09-27 评审通过，当前采纳的方案；v1/v2 已归档）。
- 改动：把 src/humanize/duration.py 的 compact_delta 从 v2 的 15 分钟网格改为截断到分钟，
  并实现此前一直占位的 unit_suffix 参数。
- 规则：total=abs(int(delta.total_seconds()))；minutes=total//60；minutes<1 → `<1m`；
  h,m=divmod(minutes,60)；h==0 → `<m>m`；m==0 → `<h>h`；否则 `<h>h<m:02d>`；
  unit_suffix=True 且 h、m 均非零时末尾补 `m`。
- 附带：同步 README / AGENTS.md / CHANGELOG / time.py 注释里的计划文档指针（v1/v2 已归档）。
- 验收：pytest tests/test_time.py tests/test_number.py 通过；planctl check rc=0；
  手工核对 30s→`<1m`、45min→`45m`、90min→`1h30`/`1h30m`、2h→`2h`、119m59s→`1h59`、59m59s→`59m`。

## 结论

- 已按 docs/plans/compact-delta.md 实现：`compact_delta` 改为截断到分钟
  —— `abs(int(total_seconds())) // 60`，输出 `<1m` / `<m>m` / `<h>h` / `<h>h<mm>`；
  `unit_suffix=True` 仅在小时与分钟段同时存在时补尾部 `m`。
- 偏差：未补新测试——tests/ 不在本次授权范围内，且现有测试不覆盖 compact_delta；
  改为手工用例核对 30s/45min/90min/2h/119m59s/59m59s/0/负数/1h0m59s，全部符合计划示例。
- 附带：README、AGENTS.md、CHANGELOG、time.py 注释中的计划指针已指向 docs/plans/compact-delta.md；
  v1/v2 已 archive，CHANGELOG 历史条目保留旧路径并加 `planctl:allow`。
- 自测：`pytest tests/test_time.py tests/test_number.py -q` → 633 passed；`planctl check` rc=0。
