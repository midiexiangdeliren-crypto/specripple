---
kind: task
task: T-2026-10-30-close-conclusion
topic: close-conclusion
status: closed
opened: 2026-10-30
targets: [planctl/planctl.py, planctl/tests/test_planctl.py]
outcome: merged
closed: 2026-10-30
superseded_at: 2026-10-30
superseded_by: docs/plans/close-conclusion.md
merged_into_version: 2
---
# 任务：T-2026-10-30-close-conclusion

主题文档：docs/plans/close-conclusion.md

## 计划

背景：2026-10-30 用 `planctl close --outcome merged` 收口三条任务时，`cmd_close` 的判据是
“结论段里出现任何全角左括号即视为未填写”。三份真实结论（含“（本地）、（CI）”等正常标点）
全部被拒，只能改写成不含括号的句子绕过。同一判据还有反向漏洞：任务没有 `## 结论` 段、
且正文不含全角括号时，merge 会直接成功，归档文件里只留下“（未记录）”。

改什么：抽出 `conclusion_text(body)`，取 `## 结论` 到下一个二级标题之间的正文；merge 时
拒绝三种情况——没有该段、段内为空、段内仍含 `new-task` 模板占位符
`（收工时必须写：实际做了什么、和计划的偏差）`。其余标点一律放行。`abandoned` 语义不变。
顺手去掉 `cmd_close` 里重复的 `mkdir` 行。

验收：`test_planctl.py` 新增四条用例——含全角括号的结论可关闭；缺失结论段且无括号时拒绝；
模板占位符残留时拒绝；`abandoned` 无结论仍可关闭。规格条目 `docs/specs/close-conclusion.md`
的 accept 用 `-k conclusion` 跑这组用例，并先在实际修复前的 HEAD 上确认新用例变红。

## 结论

实际做了什么：新增 `conclusion_text(body)`，取 `## 结论` 到下一个二级标题之间的正文；merge
关闭改为拒绝“无结论段、结论为空、仍含模板占位符”三种情况，其余标点（含全角括号）一律
放行；`abandoned` 语义不变；删掉 `cmd_close` 里重复的 `mkdir` 行。`test_planctl.py` 新增
四条用例，accept 用 `-k conclusion` 共 5 条（含原有缺结论用例）。

红证：在修复前的代码上运行同一组用例，2 failed / 3 passed——含全角括号的结论被误拒，
缺结论段且无括号的任务反而被放行；修复后 5 passed。`bind` 后 `freeze --topic close-conclusion`
冻结 SPEC-401（1 条 accept、6 个签名），`check --level l2` 0 error / 0 warning，
`spec-check` 7 条目 0/0。

和计划的偏差：无行为偏差。第一次 bind 时把整个 `test_planctl.py` 写进 SPEC-401 的 scope，
与 SPEC-101 的整文件声明撞 E10；改为逐条声明四个新测试函数后通过。该任务自身的结论里
保留了全角括号，关闭成功，正好作为新判据的实跑验证。

## 勘误（2026-10-30，归档后）

实际新增五条用例：补测暴露首版 `conclusion_text` 用 `find("## 结论")` 会被任务“计划”里
对标题的引用抢先命中，故增补 `test_close_conclusion_uses_the_heading_line_not_an_inline_mention`
并改为整行匹配。`-k conclusion` 合计六条，修复后 6 passed，重新冻结记录 7 个签名。
上文“四条用例 / 共 5 条 / 5 passed / 6 个签名”是归档当时的文本，保留原文不动。
