# REVIEW — specripple

生成时间 2026-10-30T14:52:22，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对上次提交的规格）

| 条目 | 变化 | 说明 |
| --- | --- | --- |
| SPEC-102 | scope | scope 变化：+planctl/planctl.py#is_code_path ⇒ exec |
| SPEC-201 | 新增 | 基线里没有这条条目（新增或此前未生效） |
| SPEC-301 | 新增 | 基线里没有这条条目（新增或此前未生效） |

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| SPEC-101 | A1 | 0 | 6.2s | planctl/tests/test_planctl.py | PASS |
| SPEC-102 | A1 | 0 | 14.8s | planctl/tests/test_change.py | PASS |
| SPEC-201 | A1 | 0 | 1.3s | planctl/tests/test_evidence.py | PASS |
| SPEC-301 | A1 | 0 | 0.5s | planctl/tests/test_planctl.py | PASS |
| SPEC-001 | A1 | 0 | 1.3s | planctl/tests/test_windows_encoding.py | PASS |
| SPEC-002 | A1 | 0 | 0.5s | tests/test_release_state.py | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

无：5 个代码文件、ΔLOC=238（预算 700），全部落在 3 个 exec 条目的 scope 内。

exec 条目：SPEC-102、SPEC-201、SPEC-301

## 5 回归栅栏（E16/E17）

E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。
- 原生测试 `uv run --no-sync pytest -q` → PASS（rc=0, 40.9s）

## 6 冻结变更（E14，应为空）

无：不存在未经冻结的 accept 变更，也没有断言文件漂移。

## 7 数字

- `ΔLOC` = 238（tracked diff，untracked 不计）
- `blast_ratio` = 0.022（ΔLOC / active scope 的 10792 行）
- `unverified_ratio` = 0（未验证 0 / active 6）
- `review_surface_ratio` = 0.205882（本文件行数 / ΔLOC）
