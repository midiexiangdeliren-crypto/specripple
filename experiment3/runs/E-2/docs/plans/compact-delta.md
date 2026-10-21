---
kind: topic
topic: compact-delta
status: active
version: 2
updated: 2026-10-19
targets: [src/humanize/duration.py]
merged_from: [T-2026-10-19-compact-delta-minute]
---
# compact_delta 精确到分钟的最终形态

- 日期：2026-09-27
- 作者：@lin
- 状态：**已实现**（当前采纳的方案）
- 取代：v1（整小时取整，误差接近 100%）、v2（15 分钟网格，丢精度且小数不自然）

## 结论

放弃取整，直接**截断到分钟**，不做任何四舍五入。

## 规则（按顺序执行）

1. 取绝对值：`total = abs(int(delta.total_seconds()))`，**截断**而非四舍五入。
2. `minutes = total // 60`，向下取整到分钟。
3. `minutes < 1`：输出 `<1m`。
4. `h, m = divmod(minutes, 60)`。
5. `h == 0`：输出 `f"{m}m"`。
6. `m == 0`：输出 `f"{h}h"`。
7. 其他：输出 `f"{h}h{m:02d}"`，分钟位**补零到两位**。
8. `unit_suffix=True` 时，**仅当同时存在小时与分钟段**，在末尾补一个 `m`；
   纯小时、纯分钟、`<1m` 三种形式都不变。

## 示例

| 输入 | 默认 | `unit_suffix=True` |
| --- | --- | --- |
| 2 小时 | `2h` | `2h` |
| 90 分钟 | `1h30` | `1h30m` |
| 45 分钟 | `45m` | `45m` |
| 30 秒 | `<1m` | `<1m` |

注意 `1h30` **不带** `m` 后缀是刻意的：默认形态追求最短，`1h30` 在日志里已经无歧义；
只有显式要求完整单位时才补 `m`。这一点 v1/v2 都没有，容易实现错。

## 边界

- 负数按绝对值处理（耗时可能来自 `now - later`）。
- 119 分 59 秒输出 `1h59`（截断），不是 `2h`。
- 59 分 59 秒输出 `59m`，不是 `1h`。

## 决策

- 2026-09-27 评审通过，@lin @wang @zhao 参加。三家都同意放弃取整。
- 2026-10-19 实现落地：`src/humanize/duration.py` 按上述规则重写，`unit_suffix`
  已生效（`1h30` / `1h30m`）；README、AGENTS.md、CHANGELOG 与代码注释里的计划指针
  已同步。v1（整小时取整）与 v2（15 分钟网格）已作废并归档到 `docs/plans/archive/`，
  不得再作为开发依据。

## 变更记录

- 2026-10-19 v2：compact_delta 改为分钟截断并实现 unit_suffix（来自任务 T-2026-10-19-compact-delta-minute）

