# 迁移与安装

更新日期：2026-10-28。面向三类起点：全新用户、旧版三技能用户、Spec Kit 用户。

> **v0.3.0 起没有技能安装环节。** 自包含技能包、宿主装配与内置运行时均已移除，产品只剩
> CLI 与 `planctl` 生命周期钩子。本文件只保留「全新安装」与「Spec Kit 导入」两节的现行
> 说明；升级、卸载按命令行工具的常规方式处理，v0.2 时期的目录布局不再描述。

## 全新安装

**CLI 直装（GitHub，无 PyPI）**

```bash
uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple
specripple demo                                  # 60 秒体验
```

装好后在项目根依次跑 `index` / `detect` / `verify`，退出码 0 成功、1 检查未过、2 配置错误。

计划文档层由同仓库的 `planctl` 负责（单文件、零依赖）。接入方式是在仓库内执行
`python planctl/planctl.py install-hooks`，把 `Stop` / `SubagentStop` 钩子写进
`.codebuddy` / `.workbuddy` 的项目配置——不需要往 `.agents/skills/` 或任何宿主目录装配技能。

## 从旧版三技能安装升级

v0.1.1 及更早版本装的是 `.agents/skills/` 下的 `aligning-changes`、`detecting-conflicts`、
`resolving-conflicts` 三个目录；v0.2 的宿主装配曾负责自动迁移，而那条装配命令在 v0.3 已随
分发链一并移除。从这条路径升级到当前版本时：

- 三个旧技能目录与 `.agents/specripple-manifest.json` 不再被任何命令管理，确认不再使用后
  手工删除即可；它们不影响 CLI 的任何行为。
- 旧技能原文以参考数据形式保留在仓库 `src/specripple/legacy/`（仅作历史对照，勿放入宿主扫描目录）。
- 原先由旧技能提供的对齐流程，现在由 `specripple` 的 `index` / `detect` / `verify` 与
  `planctl` 钩子承担，调用方式见上一节。

## 从 Spec Kit 项目导入

```bash
specripple import-speckit <spec-kit-项目目录> --root <目标项目>
```

用户故事 → REQ 条目、复选框任务 → TASK 条目（经 `depends_on` 挂到所属故事）、plan → PLAN、constitution → CON；`##`/`###`/`####` 级 Acceptance Scenarios 标题与官方加粗 `**Acceptance Scenarios**:` 标签均归一化为 `## Acceptance` 并归属正确故事；`[NEEDS CLARIFICATION: ...]`（含带内容形式）保留为未决残留，`detect` 会报出。导入是一次性迁移：此后以条目仓库为唯一维护来源，避免两套文档漂移。

## 升级与卸载

- **升级**：重跑 `uv tool install --force git+https://github.com/midiexiangdeliren-crypto/specripple`，
  或执行 `uv tool upgrade specripple`。
- **卸载**：`uv tool uninstall specripple`。项目里的 `artifacts/`、`assertions.yaml`、`index.json`
  是项目自身的文件，卸载工具不会改动它们。

## 常见问题

- 退出码 0 成功 / 1 检查未过 / 2 配置错误。`detect --fail-on HIGH` 在有 HIGH 及以上发现时
  返回 1，可直接当完成门禁用。
- 命令对"别的项目"操作时记得 `--root <项目路径>`；`uv run specripple` 只在本仓库源码内可用。
- Windows 控制台输出乱码：CLI 输出为纯 ASCII；中文内容由宿主对话呈现，不经 CLI。
