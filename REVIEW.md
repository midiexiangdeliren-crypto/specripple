# REVIEW — specripple

生成时间 2026-10-28T16:55:10，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对上次提交的规格）

| 条目 | 变化 | 说明 |
| --- | --- | --- |
| SPEC-001 | accept | accept 变化（changed A1） ⇒ exec |
| SPEC-002 | accept | accept 变化（changed A1） ⇒ exec |
| SPEC-101 | accept | accept 变化（changed A1） ⇒ exec |
| SPEC-102 | accept | accept 变化（changed A1） ⇒ exec |

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| SPEC-101 | A1 | 0 | 9.3s | planctl/tests/test_planctl.py | PASS |
| SPEC-102 | A1 | 0 | 26.1s | planctl/tests/test_change.py | PASS |
| SPEC-001 | A1 | 0 | 2.2s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-002 | A1 | 0 | 0.7s | tests/test_release_state.py | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

无：3 个代码文件、ΔLOC=63（预算 880），全部落在 4 个 exec 条目的 scope 内。

exec 条目：SPEC-001、SPEC-002、SPEC-101、SPEC-102

## 5 回归栅栏（E16/E17）

E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。
- 原生测试**未运行**：planctl 不能替你猜项目怎么跑测试，`--native-tests "<cmd>"` 可开启。这一半是未验证的。

## 6 冻结变更（E14，应为空）

冻结值未被篡改（没有断言文件漂移）。以下 accept 变化已经过人重新 `freeze`：
- SPEC-001：accept 变化（changed A1） ⇒ exec
- SPEC-002：accept 变化（changed A1） ⇒ exec
- SPEC-101：accept 变化（changed A1） ⇒ exec
- SPEC-102：accept 变化（changed A1） ⇒ exec

它们出现在第 1 段，是因为它们相对上次提交变了 —— 那是本轮的输入，不是违规。

## 7 数字

- `ΔLOC` = 63（tracked diff，untracked 不计）
- `blast_ratio` = 0.006（ΔLOC / active scope 的 9868 行）
- `unverified_ratio` = 0（未验证 0 / active 4）
- `review_surface_ratio` = 0.857143（本文件行数 / ΔLOC）
