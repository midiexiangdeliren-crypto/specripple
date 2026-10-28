---
id: TASK-009
type: task
title: 退役 v0.2 分发链条目并把自举断言切到 0.5.0
status: done
depends_on: []
links: []
---

## Description

根目录自举层（`Desktop/spec coding`）的断言与条目仍停在 v0.2 口径：`assertions.yaml` 里
`python check_dist_pkg_readme.py` 指向 v0.3 已删除的脚本（verify 时 rc=1）、
`version = "0\.2\.0"` 与 `pyproject.toml:3` 的 0.5.0 冲突、三条 `file_contains` 锁着已被撤回的
"分发副本一致性（门禁）"与"release 可下载技能包 zip"。条目侧 REQ-001/002/005、TASK-006/007
描述的分发包与 zip 成员均不存在。

做法：把上述五个条目置 `deprecated` 并在正文末尾追加带日期的退役说明（原文一字不改）；
新增 REQ-007 以当前真值承接仍成立的约束，新增本任务与 RAT-002 记录裁决；从
`assertions.yaml` 删除 1 条 command 与其 3 条 file_contains，版本正则改为 `0\.5\.0`，
补 `## v0.5.0` 与"纯 CLI + 生命周期钩子"两条当前事实断言，表头出处改指 REQ-003/004/006/007
与核对日期 2026-10-28；最后重建 `index.json` 并跑 `detect --fail-on HIGH` 与 `verify`。

Root cause: 断言与条目没有随 v0.3 的产品收缩同步退役，指向已删除产物的检查只能永远红。
Expected fix: 断言集合只引用当前树里存在的文件与命令；历史结论保留但显式标注退役。
What could break: 直接删条目会丢历史，故只改状态加注记；若日后恢复技能分发链，需重新评估
REQ-007 第 4 条而不是复活旧断言。
Acceptance that catches it: REQ-007 四条验收；`specripple verify` 在本目录 0 fail。
