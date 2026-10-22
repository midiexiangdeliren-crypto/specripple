# 计划文档

- `docs/plans/<topic>.md`：主题文档，每个 topic 只允许一份 active。
- `docs/plans/tasks/<task>.md`：任务计划，一次性；结束后必须 close 并归档。
- `docs/plans/archive/`：被取代或已结束的文档，只读，不得作为开发依据。 <!-- planctl:allow 引用归档原文作为证据 -->

提交前执行 `planctl check`，必须 rc=0。
