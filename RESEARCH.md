# planctl — research track

研究线，产品线见 [README.md](README.md)。这里记录一套关于"智能体交付时的文档状态"的实验、
一个机械门禁的实现，以及一条被自己的数据推翻的假设。

`planctl` 是生命周期钩子触发的**计划文档一致性门禁**。它在智能体说出"我做完了"的那一刻检查
文档图是否自洽；不自洽就拒绝该回合结束，把 findings 当作下一条指令喂回去。

单文件、零依赖、约 1.4k 行、39 个测试。

---

## 为什么做

智能体把代码改对了，却把 `docs/plans/refund-v2.md` 留在 `status: active`，旁边新写了
`refund-v3.md`。运行时不会报错，下一个读的人（人或 agent）会照着过期的那份干活。
在我们跑过的一次 233 文件迁移里，这类缺陷出现了 **18 次**，没有一次会被测试套件发现。

所以这个门禁不检查代码，只检查：**智能体宣布完成的那一刻，文档图是否自洽。**

## 它判定什么

| 码 | 规则 |
| --- | --- |
| E1 | 每份计划都有 front matter（`kind`/`topic`/`status`/`version`/`updated`）；每个 topic 恰好一份 `active` |
| E2 | 归档文档必须声明 `superseded_by` + `superseded_at` |
| E3 | `superseded_by` 指向的文件存在 |
| E4 | 取代链无环，且最终落到一份 `active` 文档 |
| E5 | 任务计划引用的 topic 存在 |
| E6 | 活跃文档不引用归档版本 |
| E7 | 被引用的计划路径存在 |
| E8 | 不引用被 `planctl` 搬动失效的旧路径 |

## 快速开始

```bash
python planctl/planctl.py init                 # 建 docs/plans 目录结构
python planctl/planctl.py new-topic refund     # 新建一份 topic 文档
python planctl/planctl.py check                # 手动跑一遍门禁
python planctl/planctl.py install-hooks        # 挂到 Stop / SubagentStop
```

安装会写入 `.codebuddy/settings.json`（以及 `.workbuddy/settings.json`），路径用**绝对**解释器与
绝对脚本路径，然后必须**重启宿主应用**——钩子是在会话初始化时下发给智能体运行时的，会话中途
安装会静默失效。

验证是否真的生效：

```bash
tail -1 .planctl-hook/heartbeat.log   # 每次真实调用一行
```

## 四道保险

在真实工作区装上这门禁，难的不是检查器。

1. **基线** — 首跑只记录不拦。我们这个工作区本身就有 **49 条既有违规**、分布在 29 个被发现的子项目里，
   没有基线的门禁根本装不上。
2. **棘轮** — 每跑一次，基线收缩为 `current ∩ known`。修好的自动移出，重新弄坏的算新增，照样拦。
3. **预算** — 每个会话最多拦 3 次，第 4 次放行并把未解决项写入 `.planctl-hook/OPEN.md` 留给人类。
4. **心跳** — 每次调用都追加一行。没有它，"仓库是干净的"和"门禁从没跑过"在日志里长得一模一样。

## 实验结论

| 实验 | 规模 | 结果 |
| --- | --- | --- |
| 1 | 9 次运行，自建底座，A/B/C | 9/9 满分，零差异 |
| 2 | 8 次运行，真实 `humanize` + `semver`，两种措辞 | 8/8 满分，零差异 |
| 3 | 18 次运行，6 种条件，4 份互相矛盾的计划 | **18/18 全是 14/14** |
| 回放 | 把门禁决策函数回放到实验三的 18 条终态 | `new-only` 阻断 **0/18**；`full` 阻断 6/18（全是 E1 格式） |
| 迁移 | 233 文件、91 份 markdown | 18 条静默失效引用，修 31 行 |

核心是一条负面结论，这也是本仓库存在的理由：

> 强模型本来就能自行消解矛盾文档（18/18）。能力已经内化；**触发**和**规范形式**没有内化。
> 而且在这些条件下，智能体从不*新增*断链——它只是不回收旧的那份——所以"只拦新增"的门禁
> 对这类失效是空操作。

第二个未被报告过的发现：安装完成后的 15 次运行里，宿主派发了 6 次 `Stop` 边界，但只拉起过
**1 次**门禁进程，且没有任何告警。安装不等于激活。见 `paper/` 附录 C。

## 目录

```
planctl/          the tool (single file) + 39 tests + design notes
paper/            main.md, 中文摘要, build.py, fig/*.svg, rendered html; plus two
                  standalone .tex drafts (false-green-measurement,
                  litreview-completion-trust) compiled with XeLaTeX
experiment/       study 1 report + machine-scored results
experiment2/      study 2 report + results
experiment3/      study 3: protocol, grader, 18 run final states
experiment4/      counterfactual replay of the gate over study 3
migration/        the 233-file migration write-up
spec-coding-migration/  plan documents produced by that migration
PAPER-VIABILITY.md      honest assessment of what is and is not publishable
```

生成论文：`python paper/build.py` → 自包含的 `paper/paper.html`（三张内联 SVG 图，可直接打印成 PDF）。
两篇独立的 `.tex` 草稿不走这个脚本：它们要用 XeLaTeX（`ctexart` / `ctex` 字体集）单独编译，
产物 PDF 是构建输出，不入库。

## 已知限制

- **不懂语义。** 文档写"15 分钟网格"、代码做 60 分钟，它完全看不见。8 个注入探针它只抓到 1 个；
  智能体自己写的断言抓到 5 个。
- **没有新增缺陷可拦。** 在记录的轨迹里智能体从不新增断链，所以最实用的部署形态（只拦新增）
  防的是一个它们不犯的错。
- **派发不可靠。** 6 次边界 → 1 次拉起，静默。这是宿主的性质而不是工具的性质，也正是门禁要自带
  心跳的原因。

## 状态

研究代码。门禁可用，且已装在本工作区；论文是草稿。缺的那个实验是带真实拒绝的现场 A/B——
图 1 里那条 re-entry 回路目前仍只是契约，尚未在生产中观察到。
