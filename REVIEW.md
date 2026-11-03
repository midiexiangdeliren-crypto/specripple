# REVIEW — specripple

生成时间 2026-11-03T11:22:05，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对上次提交的规格）

| 条目 | 变化 | 说明 |
| --- | --- | --- |
| SPEC-601 | scope | scope 变化：-src/specripple/cli.py ⇒ exec |
| SPEC-602 | 新增 | 基线里没有这条条目（新增或此前未生效） |

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| SPEC-602 | A1 | 0 | 1.6s | tests/test_candidates.py | PASS |
| SPEC-602 | A2 | 0 | 10.0s | tests/test_candidates.py | PASS |
| SPEC-401 | A1 | 0 | 2.5s | planctl/tests/test_planctl.py | PASS |
| SPEC-502 | A1 | 0 | 0.2s | experiment5/freeze5b.py | PASS |
| SPEC-501 | A1 | 0 | 1.8s | planctl/tests/test_spec.py | PASS |
| SPEC-101 | A1 | 0 | 14.1s | planctl/tests/test_planctl.py | PASS |
| SPEC-101 | A2 | 0 | 53.6s | — | PASS |
| SPEC-101 | A3 | 0 | 52.3s | — | PASS |
| SPEC-102 | A1 | 0 | 52.7s | planctl/tests/test_change.py | PASS |
| SPEC-102 | A2 | 0 | 53.0s | planctl/tests/test_change.py | PASS |
| SPEC-201 | A1 | 0 | 3.2s | planctl/tests/test_evidence.py | PASS |
| SPEC-201 | A2 | 0 | 38.5s | planctl/tests/test_evidence.py | PASS |
| SPEC-301 | A1 | 0 | 2.0s | planctl/tests/test_planctl.py | PASS |
| SPEC-601 | A1 | 0 | 1.9s | tests/test_sources.py | PASS |
| SPEC-601 | A2 | 0 | 10.4s | tests/test_sources.py | PASS |
| SPEC-001 | A1 | 0 | 3.0s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-001 | A2 | 0 | 2.8s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-002 | A1 | 0 | 0.8s | tests/test_release_state.py | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

无：4 个代码文件、ΔLOC=484（预算 800），全部落在 2 个 exec 条目的 scope 内。

exec 条目：SPEC-601、SPEC-602

## 5 回归栅栏（E16/E17）

E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。
- 原生测试 `uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-native planctl/tests` → PASS（rc=0, 78.4s）

## 6 冻结变更（E14，应为空）

无：不存在未经冻结的 accept 变更，也没有断言文件漂移。

## 7 数字

- `ΔLOC` = 484（tracked + untracked code）
- `blast_ratio` = 0.03（ΔLOC / active scope 的 15979 行）
- `unverified_ratio` = 0（未验证 0 / active 11）
- `review_surface_ratio` = 0.123967（本文件行数 / ΔLOC）
