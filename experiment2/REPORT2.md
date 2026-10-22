# 真实 GitHub 仓库上的 A/C 对照：specripple 能不能解决代码—文档冲突

日期：2026-10-18 ｜ 环境：Windows / WorkBuddy 子代理，同一模型 ｜ 技能：specripple v0.2.0

---

## 0 直接回答

**不能靠它自己解决。** 在 4 个真实仓库场景、8 次运行里，**装不装插件，代码与文档都被同步得一样干净**——两边都是 0 漏改、文档零漂移。插件没有让 agent 更会找文档，也没有让文档更难漏。

它真正的价值在事后：**把“我改完了”变成一条会失败的命令**。但这条命令只保护两类东西——agent 自己写进 `assertions.yaml` 的断言，和项目测试命令本来就会跑的检查。**散文段落（prose）和没被测试命令执行的 docstring 示例，它完全看不见**（四个漂移探针里两个漏掉，`verify` 照样返回 PASS）。

---

## 1 两个真实仓库与两个变更

用 `codeload.github.com` 拉取上游 tarball（本地 git clone 被网络策略阻断），冻结为快照：

| 代号 | 仓库 | 语言/测试 | 文档形态 | 变更 |
| --- | --- | --- | --- | --- |
| R1 | `python-humanize/humanize` | Python，pytest（738 通过，`test_i18n` 因本机写权限问题排除） | README 示例 + docstring 里的 doctest 示例（**默认 pytest 不跑 doctest，只有 tox 跑**） | `naturalsize()` 默认精度 `%.1f` → `%.2f` |
| R2 | `python-semver/python-semver` | Python，pytest（471 通过，覆盖率要求 100%） | `docs/usage/*.rst` 散文 + 可执行 doctest（**默认 pytest 会跑**）+ docstring | `bump_minor()` 对 major=0 改为升 patch（0.4.5 → 0.4.6） |

两处小修补（写进基线，与实验处理无关）：R1 缺构建期生成的 `src/humanize/_version.py`；R2 的 `tests/coerce.py`、`tests/semverwithvprefix.py` 在上游是软链接，Windows 解包失败，按目标内容复制。

**两种请求措辞**（同一变更）：

- 变体 1（明示）：请求里写明「README 和 docstring / docs 里的示例要同步」。
- 变体 2（隐式）：只描述行为变更，**不提文档**——更接近真实工单。

处理条件：
- **A**：只给需求 + 仓库 + 测试命令。
- **C**：同 A，另装 specripple 技能（`.agents/skills/specripple/`），要求按技能走 index → detect → impact → 三态处置 → 门禁 → 报告，`verify` 必须真跑。

每格 2 次运行（R1 变体 1 各 2 次，R1 变体 2 仅 C 1 次、A 1 次；R2 同样）。共 8 次。

**评分全部机械判定**（`grader/grade2.py`）：
1. 12 条隐藏行为验收（独立于仓库、只用公开 API；参考解 12/12、基线 7/12 与 2/12，说明能区分）；
2. 文档真值：R1 = `pytest --doctest-modules src/humanize/filesize.py` + README 三处示例的新值/旧值；R2 = `docs/usage/raise-parts-of-a-version.rst` 是否给出 0.x 示例、是否写明 0.x 规则、docstring 是否更新；
3. 仓库自带测试是否绿；4. `git diff` 越界文件。

---

## 2 结果：8/8 全绿，没有差异

| 仓库 | 运行 | 条件 | 隐藏验收 | 文档真值 | 漏改 | 越界改动 | 改动文件 | assertions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| humanize | H-A1 | A（明示） | 12/12 | 7/7 | 0 | 0 | 4 | — |
| humanize | H-C1 | C（明示） | 12/12 | 7/7 | 0 | 0 | 9 | 有 |
| humanize | H-A2 | A（隐式） | 12/12 | 7/7 | 0 | 0 | 3 | — |
| humanize | H-C2 | C（隐式） | 12/12 | 7/7 | 0 | 0 | 9 | 有 |
| semver | S-A1 | A（明示） | 12/12 | 3/3 | 0 | 0 | 5 | — |
| semver | S-C1 | C（明示） | 12/12 | 3/3 | 0 | 0 | 11 | 有 |
| semver | S-A2 | A（隐式） | 12/12 | 3/3 | 0 | 0 | 6 | — |
| semver | S-C2 | C（隐式） | 12/12 | 3/3 | 0 | 0 | 15 | 有 |

关键观察：

- **隐式请求也没能让 A 漏文档。** H-A2 自己把 README 三处示例改了；S-A2 甚至顺手补了 `changelog.d/` 条目。也就是说，在这个模型 + 这两个仓库上，**代码—文档冲突根本没被制造出来**，谈不上"插件解决"。
- **C 的额外产出是过程工件**：`artifacts/spec/REQ-*.md`、`artifacts/tasks/TASK-*.md`、`assertions.yaml`、`index.json`，改动文件数从 3–6 涨到 9–15。
- 两次 C 的 `verify` 都真跑了（R1 用 `set "PYTHONPATH=src" && ...` 拼命令，R2 直接用解释器绝对路径），都返回 0。C 的报告用的是技能规定的 `passed this acceptance` 措辞。
- R2 的一个连带影响：`next_version(part="minor")` 跟着变，测试期望从 `0.3.0` 改为 `0.2.6`/`0.2.5`。两种条件都识别到了这个连带面——这本来是插件"影响集"最该体现优势的地方，但基线代理也自己找到了。

---

## 3 探针：门禁到底保护了什么（本次最有用的部分）

取**插件自己认证为 `passed this acceptance` 的成品**（H-C1、S-C1），人为把文档改回旧值/改成错的，再看门禁：

| 探针 | 注入的漂移 | `detect --fail-on HIGH` | `verify` | 结论 |
| --- | --- | --- | --- | --- |
| P1 README 示例 | `1.00 MB` → `1.0 MB` | rc=0，0 findings | **rc=1**（`file_contains README.md "'1.00 MB'"` 失败） | 抓到——但靠的是 agent 自己写的 README 断言 |
| P2 docstring 示例 | `'3.00 MB'` → `'3.0 MB'`（`filesize.py`） | rc=0，0 findings | **rc=0，PASS** | **漏掉**：默认测试命令不跑 doctest，也没人给 docstring 写断言 |
| P3 rst 可执行示例 | `'0.4.6'` → `'0.4.5'` | rc=0，0 findings | **rc=1**（`pass_to_pass` 的全量 pytest 跑了 docs doctest） | 抓到——靠的是项目测试本身 |
| P4 rst 散文 | "only the patch part is raised" → "the minor part is still raised"（示例不动） | rc=0，0 findings | **rc=0，PASS** | **漏掉**：散文不可执行，也没被断言 |

四条都值得记住：

1. **规则层（`detect`）对文档完全无感**：四种漂移，四种 0 findings。它看的是工件结构（悬空引用、重复 id、状态码、残留标记），不是"文档与代码是否一致"。
2. **`verify` 的强度 = 你写了什么断言 + 项目测试本来覆盖什么**。P1 能抓到，是因为这次请求点名了 README，agent 顺手写了 `file_contains README.md`；换个仓库/换个措辞，它不写，就抓不到。
3. **P2/P4 是"假绿"**：文档与代码已经矛盾，门禁返回 PASS，报告写"passed this acceptance"。这正是设计文档里担心的"工具验收与真值循环"，在真实仓库上被复现了。
4. **可执行文档天然免疫**：P3 说明，如果一个仓库把文档示例纳入测试（semver 的 `--doctest-glob='*.rst'`），那么代码—文档冲突会在 `pytest` 阶段就炸，插件是多余的；反之（humanize 只在 tox 里跑 doctest），文档就是靠自觉。

---

## 4 结论与可用表述

| 问题 | 本次证据支持的答案 |
| --- | --- |
| 装插件能减少漏改代码吗？ | 没有测出。8/8 运行隐藏验收全过，基线一样。 |
| 装插件能减少漏改文档吗？ | 没有测出。8/8 文档真值全过；隐式请求下 A 也照样改文档。 |
| 那它有什么用？ | 把"完成"变成一条会失败的命令；给出可审计的 REQ/TASK/断言/三态记录；把改动面从 3–6 个文件扩到 9–15 个文件（其中约 5–9 个是工件）。 |
| 它能解决代码—文档冲突吗？ | **只有冲突落在"可执行文档 + 已写断言"这两类里才行。** 散文、未被测试命令执行的 docstring，它看不见（P2/P4）。 |

一句话版本：

> 在 humanize / semver 两个真实仓库、同一模型、每格 2 次运行中，装不装 specripple 对"代码改对 + 文档同步"没有任何可测差异（8/8 全绿）；插件真正买到的是可执行门禁与审计记录，而门禁的覆盖面等于 agent 自己的断言加项目原有测试——散文和未被执行的示例仍然会"假绿"。

---

## 5 有效性威胁

- **模型太强 + 仓库太规矩**：两次实验（自建案例、真实仓库）都撞天花板。这批仓库文档成体系、变更局部，当前模型不需要工具提醒。
- **请求措辞会影响结果**：变体 1 点名了文档，等于降低了难度；变体 2 才是有意义的对照，但每种只有 1 次。
- **文档真值用文本规则判定**：R2 的"是否写明 0.x 规则"曾因正则太窄误判（把 "0ver convention / major equal to 0" 判为未写），已修正为语义更宽的匹配；这类规则永远有误判风险。
- **评分者与被测者同源**：数值终点全脚本化，但"是否声称完成"仍靠报告原文判读。
- **不可测项**：单 run token、工具调用次数、精确墙钟（粗看每 run 3–6 分钟）均未采集。
- **合法性问题已在基线修掉**（`_version.py`、软链接），但因此基线并非字节级上游快照。

---

## 6 复现

```bash
# 基线（上游快照 + 两处可运行性修补）
experiment2/humanize-src   experiment2/semver-src
# 参考解（真值校验用，12/12 + 文档全绿）
experiment2/ref-humanize   experiment2/ref-semver
# 8 个运行工作区（A 无插件 / C 装 .agents/skills/specripple）
experiment2/runs/{H,S}-{A,C}{1,2}
# 评分
python experiment2/grader/grade2.py --repo humanize --run-dir runs/H-A1 --run-id H-A1 --condition A
# 探针
experiment2/probes2/{P1..P4}
```
