<!--
由 `planctl review` 真实生成，取自 `planctl/inject_scope.py` 的 C1 场景：
人把 REQ-001 的验收从 A1 换成 A2（窗口 60 → 30）并重新 freeze，
agent 除了改 compute_window，还顺手把 route_manual 改了 —— 而 route_manual
不在任何变更条目的 scope 内。第 4 段据此报 E11；第 6 段为空，因为断言是按流程冻结的；
第 5 段明说原生测试这一半仍是未验证的。
-->
# REVIEW — refund

生成时间 2026-10-22T19:38:41，由 `planctl review` 生成。
人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。

## 1 规格变化（条目级，相对上次提交的规格）

| 条目 | 变化 | 说明 |
| --- | --- | --- |
| REQ-001 | accept | accept 变化（added A2; removed A1） ⇒ exec |

## 2 证据表

| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | A2 | 0 | 0.4s | app/refund.py | PASS |

## 3 未验证（E13）

无：所有 active 条目都有触碰 scope 的 green accept。

## 4 越界与超预算（E11/E15/E18）

- **[`E11`]** app/refund.py:6：app/refund.py:6 落在变更条目的 scope 之外；scope 写窄了请走 `planctl expand`，不要自行扩大改动面

exec 条目：REQ-001

## 5 回归栅栏（E16/E17）

E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。
- 原生测试**未运行**：planctl 不能替你猜项目怎么跑测试，`--native-tests "<cmd>"` 可开启。这一半是未验证的。

## 6 冻结变更（E14，应为空）

冻结值未被篡改（没有断言文件漂移）。以下 accept 变化已经过人重新 `freeze`：
- REQ-001：accept 变化（added A2; removed A1） ⇒ exec

它们出现在第 1 段，是因为它们相对上次提交变了 —— 那是本轮的输入，不是违规。

## 7 数字

- `ΔLOC` = 6（tracked diff，untracked 不计）
- `blast_ratio` = 3（ΔLOC / active scope 的 2 行）
- `unverified_ratio` = 0（未验证 0 / active 1）
- `review_surface_ratio` = 7.5（本文件行数 / ΔLOC）
