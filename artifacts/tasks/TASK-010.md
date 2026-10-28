---
id: TASK-010
type: task
title: 清理三份文档中已删除分发链的调用示例与待办
status: done
depends_on: []
links: []
---

## Description

按 REQ-008 登记的三处残影逐一处理，原则是"可执行说明只写现存命令，历史结论划删除线加注"：

- `docs/migration.md`：删除"方式二：技能包"整节（`build-skill --out dist`、
  `dist/specripple-skill-vX.Y.Z.zip`、解压复制、`scripts/run.py` 首次接入），
  "从旧版三技能安装升级"改写为"旧目录不再被任何命令管理，确认不用后手工删除"，
  "升级与卸载"由已删除的 `init` / `init --remove` / `--dry-run` 改为
  `uv tool install --force` / `uv tool upgrade` / `uv tool uninstall`，
  常见问题删掉 `run.py` 退出码 2/3 两条。
- `docs/roadmap.md`：发版判据由"release 可下载技能包 zip"改为"标签 + release 附件
  （`uv build` 的 wheel/sdist）"；"分发副本一致性"一行从近期表移除，表下新增撤回注并保留原文删除线。
- `docs/development-plan.md`：第 2 节"分发副本一致性门禁"整条划删除线并加撤回说明，
  CI 与 LICENSE 两条待办保持不动。

Root cause: v0.3 删除分发链时只加了顶部横幅，没有逐条撤下仍在教人执行旧命令的正文；
读者照做会得到"unknown command"。
Expected fix: 迁移文档只保留 CLI 直装与 Spec Kit 导入两节可执行步骤；两份计划文档的
分发项以撤回记录收尾，不再以未完成待办形式出现。
What could break: 旧技能用户失去自动迁移路径——这是产品收缩的既成事实，文档改为
手工删除说明；若日后恢复分发链，本任务的三处改写需随 REQ-008 一并复核。
Acceptance that catches it: REQ-008 三条验收，对应 assertions.yaml 新增的三条
`file_not_contains`。
