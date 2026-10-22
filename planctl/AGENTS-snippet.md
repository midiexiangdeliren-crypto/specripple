# AGENTS.md 片段：计划文档纪律

**先装钩子，再考虑这段文字。** `python planctl.py install-hooks` 之后，`check` 会在每轮结束时自动跑，不一致就会拦住收工——这段纪律不依赖 agent 记得。下面这段文字只在两种情况下有意义：钩子装不了（比如运行时没有 hook 机制），或者你想让 agent 在**动手前**就按正确方式做事，而不是做完被打回。

把下面这段贴到项目根 `AGENTS.md`（或 `.agents/skills/*/SKILL.md` 的硬规则区）。它只约束"文档生命周期"，不涉及具体业务。

```markdown
## 计划文档纪律（planctl）

- 开工前，先读 `docs/plans/<topic>.md`。没有就建；`docs/plans/archive/` 里的任何文档
  都不是开发依据，只能用来理解历史。
- 每一次改动都必须挂在一份任务计划下：`planctl new-task --topic <topic> --targets <文件…>`。
  不允许绕过任务计划直接大改主题文档。
- 任务结束时必须收口：`planctl close --task <id> --outcome merged|abandoned --summary "<一句话>"`。
  留着一个 open 的任务计划等于给下一个人留一个坑。
- 计划被推翻时，只能"取代"或"放弃"，不能"并存"：
  - 换方案 → 新方案写进同一份主题文档，旧文档 `planctl adopt --disposition superseded --superseded-by …`
  - 不做了 → `planctl close --outcome abandoned`
- 提交前跑 `planctl check`，必须 rc=0。E1–E7 任何一条报错都不许提交；
  W2 漂移提示必须在本轮里答复（要么改文档，要么说明为什么不用改）。
- 引用计划文档时写显式路径；文档搬家后必须同步所有引用（E6/E7 会抓）。
```

## 为什么是这四条

| 规则 | 挡住的失败模式 |
| --- | --- |
| 只读 active | agent 读了 archive 里的旧方案，按已废弃的规则开发 |
| 必须挂任务计划 | 改动没有记录，事后无法回答"这个决定是哪来的" |
| 结束必须 close | 任务计划永远 open，堆积成第二堆垃圾 |
| 只能取代不能并存 | 同一主题多份计划并存，下一个人不知道该信谁 |
| check 门禁 | 上面四条全靠自觉，这条把它们变成会失败的命令 |
| Stop 钩子 | 把"会失败的命令"变成"跑不完就不能收工"，不再依赖 agent 想起来执行 |
