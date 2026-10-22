<!--
由 `planctl review` 真实生成，取自 `planctl/inject_drift.py` 的 fixture：
冻结之后，有人把 tests/accept/test_refund.py 改成 assert True（命令一个字没动）。
第 6 段据此报 E14；第 4/5 段显式声明 P3 未实现，不假装检查过。
-->
# REVIEW — p2demo

生成时间 2026-10-22T19:12:24，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对 lock.json）

无变化：所有条目与冻结快照一致。

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | A1 | 0 | 0.4s | app/refund.py | PASS |
| REQ-001 | A2 | 0 | 0.7s | — | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

本段属 P3（变更入口），当前版本尚未实现，故为空。**空即不代表安全，代表未检测。**

## 5 回归栅栏（E16/E17）

本段属 P3，当前版本尚未实现；未变更条目的 accept 结果见第 2 段。

## 6 冻结变更（E14，应为空）

- REQ-001: assertion file tests/accept/test_refund.py changed since freeze (the assertion, not the code); a human must re-freeze

冻结值变了、且不是人执行的 `freeze`，就是一次未经批准的断言放宽。

## 7 数字

- `ΔLOC` = 0（tracked diff，untracked 不计）
- `blast_ratio` = n/a（ΔLOC / active scope 的 2 行）
- `unverified_ratio` = 0（未验证 0 / active 1）
- `review_surface_ratio` = n/a（本文件行数 / ΔLOC）
