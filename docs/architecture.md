# 架构

更新日期：2026-10-30（v0.5.0；`docs/plans/` 入仓并完成首次完整闭环、`.planctlignore` 扫描范围）。本文描述当前实现；历史规划见 `docs/archive/pre-skill-product/`。

## 定位

specripple 是面向规格驱动仓库的**确定性对齐层**：需求变更后，列出影响依据、遗漏风险和可执行验收结果。分工原则：LLM 循环、文件编辑、对话判断交给宿主 Agent；specripple 只做零 LLM、可重复验证的确定性工作（索引、影响计算、规则检出、断言核对）。工具输出的是"有依据的候选集"，不把"图上不可达"混同于"确认不受影响"。

## 组件总览

```
specripple（本仓库）
├── src/specripple/            # Python CLI 包（uv 管理，零 LLM 依赖）
│   ├── cli.py                 # 命令入口（typer）
│   ├── repo.py / impact.py    # 条目解析、索引、影响 BFS
│   ├── detect.py / verify.py  # 规则层检出、断言核对
│   ├── speckit_import.py      # Spec Kit 产物转换
│   ├── demo.py                # 临时目录端到端示例
│   └── legacy/                # 改造前旧技能的原文存档（历史数据，不参与运行）
├── planctl/                   # 生命周期门禁：单文件、零依赖、Stop 钩子触发
│   ├── planctl.py             # 计划层 / 条目层 / 绑定层 / 证据层 / 变更层
│   ├── inject_drift.py        # P2 的可证伪验证：对照组 + 4 类断言漂移
│   ├── inject_scope.py        # P3 的可证伪验证：对照组 + 7 类改动面漂移
│   ├── demo/REVIEW.sample.md  # 由真实运行产出的 REVIEW 样例
│   └── tests/                 # 计划 / 规格 / 证据 / 变更四组用例，外加 Windows 编码回归
├── tests/                     # pytest（黄金快照、端到端子进程、发版事实一致性）
├── artifacts/                 # 本仓库自己的条目仓库（REQ/TASK/RAT/CON）
├── assertions.yaml            # 本仓库自己的验收断言（specripple verify 读它）
├── docs/plans/                # 计划层：主题计划 + tasks/ 与 archive/
├── docs/specs/                # 代码级条目（planctl 的 scope/accept 层）+ .lock.json
├── .planctlignore             # 声明非活文件前缀：只影响引用扫描与项目发现
├── REVIEW.md                  # planctl review 的产物：证据表与越界结论
└── docs/                      # 本文档 + development-plan / migration / roadmap + archive/
```

`.specmap.json`、`docs/specs/<topic>.lock.json` 与 `REVIEW.md` 由工具生成：前两个是
`bind`/`freeze` 的产物，`REVIEW.md` 是 `review` 的产物。`index.json` 同样是派生物，
被 `.gitignore` 排除，随时可重建。生成物不进入变更集：根目录的 `.specmap.json`、
`REVIEW.md`、`SPEC-DELTA.md` 都是门禁自己的输出。

`.planctlignore` 是项目声明"非活文件"的根相对前缀清单，只被 E6–E8 引用扫描与项目发现读取；
隐藏目录（`.git`、`.venv`、`.pytest-tmp*`、`.workbuddy`）默认不算活文件。`docs/plans` 与
`docs/specs` 永远加载——权威文档不能被忽略掉。

## 接入方式（v0.3.0 起只有一条）

v0.2.0 曾把产品做成宿主技能（`build-skill` 打包 + `init --host` 装配 + 内置 runtime），
这条链路在 v0.3.0 整体移除：不再生成 `.agents/skills/` 内容，不再写 `.agents/specripple-manifest.json`，
不再有宿主专有薄壳。

现在的接入点是两样东西：

1. **CLI** — `uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple`，
   退出码 0 / 1 / 2 即结论。对别的仓库操作用 `--root`。
2. **`planctl` 的 `Stop` / `SubagentStop` 钩子** — `python planctl/planctl.py install-hooks`
   写进 `.codebuddy` / `.workbuddy` 的项目配置，agent 宣布完成时自动对齐计划与规格。

## planctl 的五层（都是机械判定）

| 层 | 管什么 | 命令 | 是否 spawn 进程 |
| --- | --- | --- | --- |
| 计划 | 每个主题只有一份 active 计划，旧的有 `superseded_by` 指针 | `check --level l0`（E0–E8、W1–W4） | 否（除了 W2 查 git log） |
| 条目 | `docs/specs/` 里每个 `## REQ-NNN` 的字段、唯一性、scope 存在性 | `spec-check`（E9/E10） | 否 |
| 绑定 | 条目 ↔ 代码符号的行区间、同一符号不得两个 active owner | `bind` → `.specmap.json` | 否 |
| 变更 | 本轮 diff 是否落在**变更条目**的 scope 内、预算是否超、公共签名是否被动 | `delta` / `check --level l2`（E11/E15/E17/E18） | 否（一次 diff + 一次 AST） |
| 证据 | 验收命令真跑、真读 scope、断言没被改宽、未变更条目是否回归 | `review` / `check --level l3`（E12/E13/E14/E16） | **是** |

刻意的分工：**钩子里只跑不 spawn 进程的层**（到"变更"为止），全量验收放 CI。`check` 默认停在 `--level l2`，
并在输出里明确打印"N active item(s) NOT verified"——"没跑过"必须读得出来，不能被当成通过。

变更层的关键是分类基线：**相对上次提交的规格**，不是 `lock.json`。人先改 accept 再 `freeze`，
拿 lock 当基线会在最需要看见变化的那一刻报"没有变化"。于是 lock 只服务 E14（"这是我们同意过的断言吗"），
提交服务 E11/E15（"这一轮要求了什么"）。

`freeze` 是人的动作：它把断言与断言文件的摘要冻结进 `docs/specs/<topic>.lock.json`，之后任何改动都要求人再冻一次。
`expand` 也是：scope 只能申请扩大，批准后才写回文档——爆炸半径从"agent 的自由裁量"变成"一次可视的批准动作"。

## 仓库自举（2026-10-28 起）

本仓库现在用这两层约束自己，而不是只把工具发给别人：

- `artifacts/` + `assertions.yaml` 在仓库根，`specripple index / detect / verify` 直接在这里跑；
  断言里既有文档事实（README、CHANGELOG、迁移文档的说法），也有实现侧回归（demo、pytest 套件、
  归档字节冻结脚本 `tools/check_archive_checksums.py`）。
- `docs/specs/windows-encoding.md` 是第一个真实主题：两条 active 条目（Windows 解码、v0.5.0 版本事实），
  scope 指向 `planctl/planctl.py` 的具体函数与整文件；`freeze` 之后由 `REVIEW.md` 给出证据表。
- `.github/workflows/ci.yml` 跑两道门：三平台 pytest 矩阵，以及一个自举作业
  （`index` → `detect --fail-on HIGH` → `planctl review` → `verify` → `spec-check` → `check --level l2`）。
  CI 里没有钩子，门禁是显式命令，退出码即结论。
- 2026-10-30 起 `docs/plans/` 也在仓库根：三个主题（`review-title`、`gate-generated-outputs`、
  `gate-scan-scope`）各走完 计划 → 规格 → 红测试 → 实现 → 冻结 → 评审，任务归档在
  `docs/plans/archive/`。计划层第一次真正运行，`check --level l2` 不再返回 E0 警告。

历史快照 `spec-coding-migration/`（2026-10-19 提交 f94ea19）保留原样，只读不维护；现行版本以仓库根为准。

## 分发

不发布 PyPI（维护者决策），两条获取方式产出的都是**同一个 CLI**：

- `uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple` — 装到 PATH
- `uvx --from git+https://github.com/midiexiangdeliren-crypto/specripple specripple <cmd>` — 一次性运行，不落地

退出语义统一：0 成功 / 1 检查未过 / 2 配置错误。对其他仓库操作时用 `--root` 指定。

## 命令与数据

条目仓库 `artifacts/**/*.md`：一条一文件，YAML frontmatter（id 形如 `REQ|TASK|PLAN|CON|RAT-三位数字`、type、status、depends_on、links）+ EARS 正文 + `## Acceptance`（Given/When/Then）。`index.json` 是可重建派生物。

- `index`：解析校验、重建索引；重复 id / 字段非法非零退出。
- `impact <ID>`：显式 links 出边 + 反向 depends_on 的 BFS 闭包，输出影响集与证据链（到达路径）。局限：只沿已存在边遍历，缺链区域不会自动出现——调用方把影响集当"候选集"用，未覆盖区域要显式记录"已检查/未确认"。
- `detect`：规则层 D1—D6（悬空引用 CRITICAL / 重复 id CRITICAL / 状态机违规 HIGH / 结构违规 MEDIUM / 未决残留 HIGH / 术语未定义 LOW），支持 `--fail-on CRITICAL|HIGH|MEDIUM|LOW` 作为完成门禁。兼容 Spec Kit 官方标记（`**Acceptance Scenarios**:`、带内容的 `[NEEDS CLARIFICATION: ...]`）。
- `verify`：读项目根 `assertions.yaml`（必须恰好含 fail_to_pass / pass_to_pass 两组），五个检查器 file_exists / file_contains / file_not_contains / regex_match / command（shell 命令钉住真实行为），任何失败退出 1，配置错误退出 2。
- `import-speckit <src>`：Spec Kit spec/plan/tasks/constitution → 条目仓库；`##`/`###`/`####` 级 Acceptance Scenarios 标题与官方加粗标签都归一化为 `## Acceptance` 且归属当前故事；黄金快照测试锁定行为。
- `demo`：内置示例（含真代码与 command 断言）复制到临时目录端到端跑通。

## 对齐工作流（宿主执行）

改需求 → `index` → `detect`（报告模式）+ `impact` → 按确定性链接补候选、逐项三态结论（已修改 / 已检查无需修改 / 尚未确认；"图上不可达 ≠ 确认不受影响"）→ 按 L0—L3 路由编辑（宿主强项）→ 冲突一次一题消解并落 rationale（带推荐与理由，不批量拍板）→ 门禁 `detect --fail-on HIGH` + `verify` 全绿 → 报告区分 passed-this-acceptance / failed / evidence-insufficient 三种结论。断言调整须有理由（需求变化写明），不许删断言换绿灯。

## 宿主兼容事实（实测）

- Codex CLI：真机实测通过（自主传播 + 交互消解 + 代码/测试同轮同步）；沙箱可能拦截 apply-patch 辅助程序，agent 通常自行退到 `~/.codex/.sandbox-bin/` 副本。
- DeepSeek Harness（≥0.1.5）：零适配——把 CLI 调用约定写进 AGENTS.md 即可；MCP 经 profile `cordis.patch.yml` 的 `dsh-mcp-client` 挂载（Windows 下 `cmd /c` 包装）。
- Claude Code：通过 shell 或 MCP 调 CLI，未生成专有文件；真机实测暂缓（维护者决策）。
- Copilot / Cursor：依赖其原生读取 AGENTS.md 获取调用约定，未实测。
