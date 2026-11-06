# REVIEW — specripple

生成时间 2026-11-06T14:44:19，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对上次提交的规格）

| 条目 | 变化 | 说明 |
| --- | --- | --- |
| SPEC-002 | accept | accept 变化（added A2; changed A1） ⇒ exec |
| SPEC-101 | accept | accept 变化（added A5） ⇒ exec |
| SPEC-603 | scope | scope 变化：+assertions.yaml ⇒ exec |

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| SPEC-603 | A1 | 0 | 2.0s | tests/test_baseline.py | PASS |
| SPEC-603 | A2 | 0 | 2.7s | tests/test_baseline.py | PASS |
| SPEC-602 | A1 | 0 | 2.0s | tests/test_candidates.py | PASS |
| SPEC-602 | A2 | 0 | 2.7s | tests/test_candidates.py | PASS |
| SPEC-401 | A1 | 0 | 3.3s | planctl/tests/test_planctl.py | PASS |
| SPEC-502 | A1 | 0 | 0.2s | experiment5/freeze5b.py | PASS |
| SPEC-501 | A1 | 0 | 2.1s | planctl/tests/test_spec.py | PASS |
| SPEC-101 | A1 | 0 | 16.3s | planctl/tests/test_planctl.py | PASS |
| SPEC-101 | A2 | 0 | 55.2s | — | PASS |
| SPEC-101 | A3 | 0 | 56.7s | — | PASS |
| SPEC-101 | A4 | 0 | 1.0s | planctl/tests/test_planctl.py | PASS |
| SPEC-101 | A5 | 0 | 0.9s | planctl/tests/test_planctl.py | PASS |
| SPEC-102 | A1 | 0 | 54.8s | planctl/tests/test_change.py | PASS |
| SPEC-102 | A2 | 0 | 53.4s | planctl/tests/test_change.py | PASS |
| SPEC-604 | A1 | 0 | 9.1s | tests/test_gitbase.py | PASS |
| SPEC-604 | A2 | 0 | 9.9s | tests/test_gitbase.py | PASS |
| SPEC-201 | A1 | 0 | 3.5s | planctl/tests/test_evidence.py | PASS |
| SPEC-201 | A2 | 0 | 37.5s | planctl/tests/test_evidence.py | PASS |
| SPEC-301 | A1 | 0 | 2.4s | planctl/tests/test_planctl.py | PASS |
| SPEC-601 | A1 | 0 | 2.1s | tests/test_sources.py | PASS |
| SPEC-601 | A2 | 0 | 2.3s | tests/test_sources.py | PASS |
| SPEC-001 | A1 | 0 | 2.8s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-001 | A2 | 0 | 3.0s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-002 | A1 | 0 | 0.7s | tests/test_release_state.py | PASS |
| SPEC-002 | A2 | 0 | 0.8s | tests/test_release_state.py | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

无：6 个代码文件、ΔLOC=54（预算 3440），全部落在 3 个 exec 条目的 scope 内。

exec 条目：SPEC-002、SPEC-101、SPEC-603

## 5 回归栅栏（E16/E17）

E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。
- 原生测试 `uv run --no-sync pytest -q planctl/tests` → PASS（rc=0, 85.4s）

## 6 冻结变更（E14，应为空）

冻结值未被篡改（没有断言文件漂移）。以下 accept 变化已经过人重新 `freeze`：
- SPEC-002：accept 变化（added A2; changed A1） ⇒ exec
- SPEC-101：accept 变化（added A5） ⇒ exec

它们出现在第 1 段，是因为它们相对上次提交变了 —— 那是本轮的输入，不是违规。

## 7 数字

- `ΔLOC` = 54（tracked + untracked code）
- `blast_ratio` = 0.003（ΔLOC / active scope 的 17384 行）
- `unverified_ratio` = 0（未验证 0 / active 13）
- `review_surface_ratio` = 1.33333（本文件行数 / ΔLOC）
