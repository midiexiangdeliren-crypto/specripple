---
kind: topic
topic: close-conclusion
status: active
version: 4
updated: 2026-11-17
targets: [planctl/planctl.py, planctl/tests/test_planctl.py]
merged_from: [T-2026-10-30-close-conclusion]
---
# close-conclusion

## 现行结论

`planctl close --outcome merged` 只在任务结论缺失、为空、或仍是 `new-task` 模板占位符时拒绝。
结论里出现全角括号属于正常中文标点，必须原样通过。结论段按整行匹配 `## 结论`：正文里用
反引号提到这个标题不算结论段。`--outcome abandoned` 不要求结论，归档时补“（未记录）”。

背景：2026-10-30 首次完整闭环收口三条任务时，三份结论都因为含“（”被判成未填占位符，
`close` 三次返回 rc=1；当时的绕法是改写措辞。判定应该认占位符本身，而不是某个标点字符。
首个修法仍用 `find("## 结论")`，会被任务“计划”里对标题的引用抢先命中——这一点在补测时
暴露，改为整行正则匹配。

## 变更记录

- 2026-10-30 v1：建立主题文档。
- 2026-10-30 v2：close 只认占位符不认标点，结论段按整行匹配；五条新增回归（`-k conclusion` 合计六条）；SPEC-401 冻结（来自任务 T-2026-10-30-close-conclusion）
- 2026-11-11 v3：复核 W2 漂移——`planctl.py` 与 `test_planctl.py` 在 11-03 因条目级 Git 基线（b5c7a88）改动，`close` 的判定路径与本主题结论未变，无需改写
- 2026-11-17 v4：复核 W2 漂移——`planctl.py` 在 11-17 因“每条 accept 独占 basetemp”（e1f8e6e）改动；那一处只改 accept 的执行环境，`close` 的结论判定不经过该路径，结论仍成立
