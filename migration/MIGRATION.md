# 真实文档堆迁移实测（spec coding → planctl）

对象：`Desktop/spec coding` 的完整副本（`spec-coding-migration/`，233 个文件，91 个 `.md`）。
原始目录未被触碰，所有操作在副本上完成，可整条重放：

```bash
python migration/real-migration.py      # 输出见 migration/real-migration.log
```

## 1 迁移了什么

只迁移"计划/方案/方向"这类会被后续决定覆盖的文档，不碰产品参考文档和测试夹具。

| 处置 | 数量 | 说明 |
| --- | --- | --- |
| 保留为 active 主题文档 | 9 | 实验设计 3 份、论文方向 3 份、开发核对 1 份、产品路线图与开发计划各 1 份 |
| 取代进 archive | 1 | `开发实现/README.md`（旧索引，被开发核对报告取代） |
| 拒绝搬动 | 5 | 已在 `align-kit/docs/archive/pre-skill-product/` 里的历史规划 |

结果：`docs/plans/` 下 **9 份 active + 1 份带指针的 archive**，另有 `tasks/` 空目录待用。
文件总数迁移前后都是 233（搬迁不删除）：新增 12 个路径（10 份文档 + plans 说明 + 搬家账本），内容被改写的 11 个文件，0 个文件丢失。

## 2 门禁抓到了什么

首次迁移（还没有归档守卫那一版）跑完后 `check` 报 **18 条 E6/E8**，分布在 10 个文件里，全部是"文档搬了、引用没搬"：

| 类型 | 数量 | 典型现场 |
| --- | --- | --- |
| E8 旧路径引用 | 16 | `align-kit/README.md:57` 仍写 `[docs/roadmap.md](docs/roadmap.md)`；`artifacts/spec/REQ-002.md:21` 仍写 `align-kit/docs/roadmap.md` |
| E6 指向归档文档 | 2 | `docs/plans/dev-implementation.md:35/53` 引用被归档的旧索引 |

其中 1 条（`artifacts/tasks/TASK-005.md:12`）随归档守卫上线而消失——它引用的文件本来就不该被搬。

这些引用里绝大多数是人眼不会去查的地方：`artifacts/` 下的审计条目、`assertions.yaml` 里的断言路径、`align-kit/README.md` 的相对 Markdown 链接。相对链接这一形态尤其关键——`[docs/roadmap.md](docs/roadmap.md)` 在文件搬走后照样"看起来没问题"。

## 3 这次迁移改出来的两条硬规则

### 3.1 已在 archive 里的文件不许搬

第一版直接把 `align-kit/docs/archive/pre-skill-product/` 下的 5 份文档搬进 `docs/plans/archive/`，后果是同目录的 `CHECKSUMS.sha256`（逐行写着这 4 份文件的 sha256）和 `README.md`（这 4 份文件的索引表）**同时静默失效**。

现在 `adopt` 遇到路径里含 `archive` 目录的直接拒绝：

```
!! refused: missing ... already lives inside an archive directory; leave it there and cite it
            from the active topic document
```

这 5 份原地不动，由 active 主题文档引用。规则可机械判定（看路径分段），不需要判断内容。

### 3.2 历史引用必须能豁免，且只豁免一行

`docs/plans/dev-implementation.md` 是 2026-10-09 的仓库真值核对记录，正文写的是"某文件第 35 行当时写了什么"。把这些路径改成新位置等于伪造记录；不改又会被 E8 拦。

于是加了唯一的豁免通道——**行内标记**：

```markdown
- `docs/plans/archive/README@2026-10-19.md:7` 的清单含 README.zh-CN.md <!-- planctl:allow 核对记录引用当时路径 -->
```

只豁免该行，没有目录级开关，理由必须写在引用旁边。本次迁移一共用了 4 处（2 处历史核对 + 2 处审计证据引用）。

## 4 迁移账单

| 动作 | 数量 |
| --- | --- |
| 被改写的引用行 | 11 个文件、共 31 行（其中 `assertions.yaml` 8 行、`align-kit/README.md` 3 行） |
| 加豁免标记 | 4 行 |
| 删除失效断言 | 1 条（它盯的文件已进 archive，校验对象不存在了） |
| 最终门禁 | `0 error(s), 0 warning(s)`，rc=0 |

Markdown 链接完整性：迁移后全仓库 18 条本地链接、9 条断链，**全部位于 `manual-tests/skill-run/` 的冻结夹具里**（迁移前就断，且刻意不改：那是技能包的快照副本）。迁移本身引入 0 条新断链。

## 5 这次没解决、必须承认的残留

1. **同目录兄弟引用不会被 E7 抓到**。`docs/plans/product-roadmap.md` 正文里写"已完成项移入 `docs/development-plan.md`"，这个路径不带 `docs/plans/` 前缀，E7 的正则匹配不到。本次靠迁移脚本显式补了 7 处（3 处主题文档 + 4 处归档索引）。
2. **`.sha256` 这类清单以前不在扫描后缀里**，所以第一版搬走文件时校验清单失效而门禁一声不响。已把 `.sha256` 加入 `SCAN_SUFFIXES`，但任何未列入的自定义清单格式仍是盲区。
3. **自然语言引用查不到**："见退款文档"这种写法不在覆盖范围内。
4. **豁免标记靠自觉**：agent 想省事可以把整行标掉。工具只保证留痕、可 grep、可 review，不保证理由成立。

## 6 结论

在这个真实仓库上，`planctl` 的实际价值不是"帮你写文档"，而是**搬完文档后把 18 处会静默腐烂的引用点出来**——其中 16 处是路径/链接、2 处是归档指向，人工复核的漏检率极高。

同时它也证明了另一面：**它只会指出引用失效，不会替你判断哪一份文档该保留**。本次"哪 9 份当权威、哪 1 份归档、哪 5 份不动"全部是人工决策，写在 `migration/real-migration.py` 的 `KEEP` / `SUPERSEDE` / `ARCHIVED_IN_PLACE` 三张表里。
