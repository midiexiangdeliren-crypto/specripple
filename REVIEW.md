# REVIEW — align-kit

生成时间 2026-10-28T15:39:13，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对上次提交的规格）

| 条目 | 变化 | 说明 |
| --- | --- | --- |
| SPEC-001 | 新增 | 基线里没有这条条目（新增或此前未生效） |
| SPEC-002 | 新增 | 基线里没有这条条目（新增或此前未生效） |

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| SPEC-001 | A1 | 0 | 1.9s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-002 | A1 | 0 | 0.5s | tests/test_release_state.py | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

无：5 个代码文件、ΔLOC=67（预算 80），全部落在 2 个 exec 条目的 scope 内。

exec 条目：SPEC-001、SPEC-002

## 5 回归栅栏（E16/E17）

E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。
- 原生测试 `uv run --no-sync pytest -q` → PASS（rc=0, 37.6s）

## 6 冻结变更（E14，应为空）

无：不存在未经冻结的 accept 变更，也没有断言文件漂移。

## 7 数字

- `ΔLOC` = 191（tracked diff，untracked 不计）
- `blast_ratio` = 0.042（ΔLOC / active scope 的 4513 行）
- `unverified_ratio` = 0（未验证 0 / active 2）
- `review_surface_ratio` = 0.230366（本文件行数 / ΔLOC）
