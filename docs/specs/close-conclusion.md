# close-conclusion

`planctl close --outcome merged` 的判据是“结论写了没有”，不是“结论里有没有某个标点”。

背景：2026-10-30 首次完整闭环收口三条任务时，三份结论都含全角括号，被 `cmd_close`
一律判为未填占位符，`close` 三次 rc=1，只能改写措辞绕过。同一判据还有反向漏洞：
任务没有 `## 结论` 段且正文不含全角括号时，merge 会直接成功，归档里只留“（未记录）”。

## SPEC-401 merged 关闭要求真实结论，标点不受限制

```spec
id: SPEC-401
status: active
owner: human
budget: 160
scope:
  - planctl/planctl.py#cmd_close
  - planctl/planctl.py#conclusion_text
  - planctl/planctl.py#CONCLUSION_PLACEHOLDER
  - planctl/tests/test_planctl.py#test_close_accepts_a_conclusion_with_full_width_parentheses
  - planctl/tests/test_planctl.py#test_close_rejects_task_without_a_conclusion_section
  - planctl/tests/test_planctl.py#test_close_rejects_a_leftover_template_conclusion
  - planctl/tests/test_planctl.py#test_close_conclusion_uses_the_heading_line_not_an_inline_mention
  - planctl/tests/test_planctl.py#test_close_abandoned_does_not_need_a_conclusion
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-401 planctl/tests/test_planctl.py -k conclusion
    expect: rc0
```

`conclusion_text(body)` 返回整行 `## 结论` 到下一个二级标题之间的正文；正文里用反引号
提到该标题（任务“计划”常这么做）不算结论段。merge 关闭时拒绝三种情况：没有结论段、
结论为空、结论里仍留着 `new-task` 生成的模板占位符
`（收工时必须写：实际做了什么、和计划的偏差）`。全角括号、冒号、破折号等正常中文标点
一律放行。`abandoned` 语义不变：不要求结论，归档时补“（未记录）”。

五条新增回归用例分别锁住：含全角括号可关闭、缺结论段被拒、模板残留被拒、标题只在正文里
被提到不算结论段、abandoned 可关闭（连同既有的“缺结论可关闭”用例，`-k conclusion` 共六条）。
