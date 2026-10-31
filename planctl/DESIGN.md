# planctl 设计说明：管住"计划文档越堆越多"

## 1 问题

用 agent 开发时，每一次执行都会产出一份计划/开发文档，agent 按它开发。问题在于：

- 文档完成后效果不好或理解有偏差，要改、要重写——**旧文档不会被清理**；
- 新文档也不引用旧文档，旧文档也不声明作废；
- 于是同一个主题下并存 N 份"看起来都有效"的计划，代码注释/AGENTS.md 还指着其中某一份；
- 下一个 agent 进来，读到的是哪一份，全凭运气。

**症状是"文件多"，病根是"没有权威源"**：没人（包括 agent）能回答"这个主题现在算数的是哪一份"。

## 2 为什么不沿用上一个产品的形态

上一版（specripple）的核心主张是"变更后把影响集传播到所有工件"，它的门禁强度取决于 LLM 对"哪些工件受影响"的判断。实测结果是：能写进断言的才有效，没写进断言的一律"假绿"；而"影响集"本身在强模型上不构成瓶颈。

这个问题的性质不同：它的核心不变量是**结构性的**——唯一性、指针完整性、引用有效性。这些都能用几十行代码机械判定，不需要任何语义理解。所以这一版只做能机械判的东西，把语义留给人和 agent。

## 3 状态模型

```
docs/plans/
  refund.md                       topic 文档 · status=active · version=2
  tasks/T-2026-10-18-x.md         任务计划 · status=active （一次性，必须 close）
  archive/
    refund@2026-09-30.md          status=superseded · superseded_by=docs/plans/refund.md
    T-2026-09-12-y.md             status=closed     · outcome=merged
```

| 对象 | 谁创建 | 何时消失 |
| --- | --- | --- |
| topic 文档 | `new-topic` / `adopt --disposition keep` | 永不删除；大改时原地升级 version，旧版进 archive |
| 任务计划 | `new-task` | `close` 时**移入** archive，并写 `superseded_by` 指向 topic |
| archive 文档 | `adopt`（迁移）/ `close` | 只读，不进校验主流程，但被校验其指针是否有效 |

字段（最小集）：

```yaml
# topic
kind: topic
topic: refund            # 唯一键：同一 topic 只允许一份 active
status: active
version: 2
updated: 2026-10-18
targets: [app/refund.py] # 代码漂移检测用
merged_from: [T-2026-10-18-align-code]

# task
kind: task
task: T-2026-10-18-align-code
topic: refund
status: active           # active | closed | abandoned
opened: 2026-10-18
targets: [app/refund.py]

# archive（由工具写入）
status: superseded | closed | abandoned
superseded_by: docs/plans/refund.md
superseded_at: 2026-10-18
outcome: merged | abandoned   # 任务计划才有
```

## 4 不变量（全部机械可判）

| 编号 | 级别 | 规则 | 为什么可机械判定 |
| --- | --- | --- | --- |
| E1 | error | 每个 `topic` 恰好一份 active 文档；`docs/plans/*.md` 缺 frontmatter 直接报错 | 读字段、计数 |
| E2 | error | archive 文档必须有 `superseded_by` + `superseded_at`，且 status 不能是 active | 字段存在性 |
| E3 | error | `superseded_by` 指向的文件必须存在 | 路径存在性 |
| E4 | error | 取代链必须 ≤8 跳走到 active，且无环 | 图遍历 |
| E5 | error | 任务计划引用的 topic 必须有对应主题文档 | 集合包含 |
| E6 | error | 任何活文件（md/py/ts/…）不得引用 archive 里的路径 | 正则扫描 |
| E7 | error | 任何 `docs/plans/…md` 引用必须指向存在的文件（搬家后的失效引用） | 路径存在性 |
| E8 | error | 任何活文件不得仍引用"被 planctl 搬走过"的旧路径（搬家账本逐条比对，含相对路径形式） | 账本 + 文本匹配 |
| W1 | warning | 打开超过 14 天的任务计划 | 日期差 |
| W2 | warning | topic 声明的 `targets` 在 `updated` 之后被 git 改过（漂移提示） | `git log -1 --format=%cs` |
| W3 | warning | 两个 topic 名高度相似（`refund` / `refund-window`） | difflib 相似度 |
| W4 | warning | 计划文档里的本地 markdown 链接不解析 | 路径存在性 |

E6/E7/E8 全部**按行**判定，`where` 形如 `path:line`，agent 拿到就能定位改哪一行。

### 4.1 唯一豁免：行内标记

有些引用**必须**保留旧路径——审计记录引用当时的事实、变更日志记录当时的位置。把它们改到新路径等于伪造记录。

```markdown
- 2026-10-09 核对：见 docs/plans/archive/README@2026-10-19.md:7   <!-- planctl:allow 引用当时路径 -->
```

`planctl:allow` 只豁免**它所在的那一行**。没有目录级豁免、没有 frontmatter 开关——想豁免就必须在引用旁边写下理由，谁都可以 grep 出来复核。

你要的两种"过时信号"都在：**显式声明**（E2/E3/E4：人/agent 说"作废/被取代"）+ **代码漂移提示**（W2：代码变了而文档没动）。W2 只是提示，不自动归档——因为"代码改了但文档仍然对"很常见，自动归档会制造噪声。

## 5 生命周期

```bash
planctl init                                   # 建目录
planctl new-topic --topic refund --targets app/refund.py
planctl new-task  --topic refund --task T-2026-10-18-x --targets app/refund.py
#   ... agent 按任务计划改代码 ...
planctl close --task T-2026-10-18-x --outcome merged --summary "统一 30 天"
planctl check                                  # 提交前必须 rc=0
```

`close --outcome merged` 会一次性做完四件事：bump topic 的 version、写 `updated`、把任务号加进 `merged_from`、在 topic 的「变更记录」追加一行；然后把任务文件移到 archive 并写全指针。merge 前要求任务结论真实填写：缺 `## 结论` 段、段内为空、或仍是 `new-task` 的模板占位符都会被拒；标点不受限制，正文里用反引号提到该标题也不算结论段。`--outcome abandoned` 只归档不合并（"想了但没做/做废了"也要留痕，否则它又会变成一堆没人管的旧文档）。

## 6 遗留堆积怎么处理：`adopt`

真实仓库里已经堆着的旧文档不会自己长 frontmatter，所以有一个迁移命令：

```bash
# 保留一份作为权威，其余全部归档并指向它
planctl adopt --file docs/plans/refund-fix-2026-09.md --topic refund --disposition keep --targets app/refund.py
planctl adopt --file docs/plans/refund-redesign.md --topic refund --disposition superseded \
                --superseded-by docs/plans/refund.md --version 3
```

`demo/` 就是这条路径的现场：迁移前 5 份计划互相矛盾、代码注释指着其中一份；迁移后 1 份 active + 4 份带指针的 archive，`check` 还顺手抓出了"代码注释仍指向已归档文档"。

### 6.1 已有的归档目录不能被搬（真实迁移换来的规则）

第一次拿真实仓库跑迁移时，`adopt` 把 5 份**本来就在 `align-kit/docs/archive/pre-skill-product/` 里**的旧规划搬进了 `docs/plans/archive/`。后果：

- 那个目录的 `CHECKSUMS.sha256` 逐行写着这 4 份文件的 sha256，路径一搬，校验清单全部失效（而且 `.sha256` 当时不在扫描后缀里，`check` 一声不响）；
- 该目录的 `README.md` 是这 4 份文件的索引，表格里的文件名全部指空。

所以 `adopt` 现在有一条硬拒绝：**源文件路径里只要出现名为 `archive` 的目录，就不许搬**。已经归档的东西就该原地不动，由 active 主题文档去引用它。这条规则不是"更安全"，是"否则一定坏"——任何带清单/索引的归档目录被搬动都会静默失效。

## 7 agent 侧必须遵守的四条

见 `AGENTS-snippet.md`，核心是：

1. 开工前读 `docs/plans/<topic>.md`；**archive 不算依据**。
2. 任何改动都挂在一份任务计划下，不允许绕过记录直接改主题文档。
3. 计划被推翻时，必须 `close --outcome abandoned` 或 `adopt --disposition superseded`，**不允许新开一份与旧的并存**。
4. 提交前 `planctl check` 必须 rc=0。

这四条之所以可能被遵守，是因为每一步都有对应的命令产物（文件移动 + 指针），而不是"请记得更新文档"这种口头约定。

## 8 已知局限（必须承认的）

1. **同 topic 唯一 ≠ 内容正确**：它只保证不会有两份都自称有效，不保证 active 那份写对了。内容对不对仍要靠人和测试。
2. **topic 划分靠约定**：`refund` 与 `refund-window` 是两个 topic 还是同一个，工具只能给 W3 提示，最终靠命名约定。
3. **W2 依赖 git 与提交时间**：未提交的改动不会触发漂移提示；跨时区/回填日期会误报。
4. **E6/E7/E8 是文本匹配**：引用写成"见退款文档"这种自然语言就查不到；只能覆盖显式路径，且只扫 `SCAN_SUFFIXES` 里的后缀。
5. **E8 依赖搬家账本** `.planctl-moves.json`：账本被删或没入版本库，就退化成只能查 E6/E7。
6. **豁免标记是自愿的**：`planctl:allow` 拦不住"agent 想图省事就把整行标掉"。它只保证豁免留痕、可 grep、可 review，不保证理由成立。
7. **archive 会持续变长**（这是刻意的）：换来的是"任何时候都能回答它被谁取代"。
8. **不做语义去重**：两份 topic 文档内容 80% 重复但 topic 名不同，工具不会报警（W3 只在名字像时报警）。

## 9 与上一个产品的关系

- 复用：状态机 + 悬空引用检查 + 单一命令门禁 + "先报告后修"的骨架。
- 不共用：影响集传播、语义冲突消解、LLM 判断。这一版没有任何一步依赖 LLM 判断对错。
- 因此它的失败模式是可预期的（漏报语义重复），而不是不可控的（假绿）。

## 10 触发器：为什么门禁挂在 Stop 上

前面 1–9 定义的都是"什么问题算不一致"。但如果检查只在你主动想起来的时候跑，它回答的是"你愿不愿意查"，不是"仓库一不一致"。三次对照实验里最清楚的一条数据是：**同一个任务，给了明确要求的那组 3/3 都去修了引用，没给要求的那组 3/3 都没修**——能力在，触发不在。

所以对外的接口不是 `check`，而是**阶段结束这个时刻**。

### 10.1 挂在哪里

| 事件 | 覆盖的场景 |
| --- | --- |
| `Stop` | 主 agent 认为自己做完了一轮 |
| `SubagentStop` | 子代理收工（多代理开发时，阶段完成发生在这里） |

不用 `PostToolUse`：每次写文件都验一次，既慢又会把 agent 打断在半句话上。也不只靠 pre-commit：agent 经常不 commit。

### 10.2 阻断的语义

钩子返回 `permissionDecision: deny` + `blocking`，运行时不会"打印一行日志然后放行"，而是把 `reason` 当成下一轮的用户指令**重新唤起 agent**。这是触发器与提醒的唯一实质差别：提醒可以不理，阻断必须处理。

`reason` 里必须同时给出三样东西，否则 agent 会乱改：

1. 每条 finding 的 `code + path:line + 原文`；
2. 该 code 的修法（`FIX_HINTS`），比如 E6 是"改指活跃版本，或若确属历史记录行尾加 `planctl:allow`"；
3. 明确的禁止项——"不要改 baseline.json 绕过"。

### 10.3 三个必须有的保险

**基线**。真实仓库接入时一定有历史遗留（迁移实测里首次 `check` 就有 18 处"文档搬了引用没搬"）。如果第一次就把全部问题丢给 agent，它要么疲于奔命，要么把钩子关掉——后者更常见。所以首跑只记基线、不拦；之后只拦基线之外的。

**棘轮**。基线不是永久豁免。每次运行用 `当前集合 ∩ 基线` 覆盖它：修好的问题自动移出，于是**重新弄坏会再被拦**。基线只减不增。

**次数上限**。默认 3 次。agent 断在"我修不好"的时候，无限阻断等于把会话锁死；第四次放行，把未解决项写进 `.planctl-hook/OPEN.md` 留证。这是个刻意的降级：宁可留一个可见的未解决记录，也不留一个不可用的仓库。

### 10.4 指纹为什么不含行号

`Finding.where` 是 `path:line`。如果指纹含行号，任何一次正文编辑都会让**同一个**问题看起来是新的，基线永远命中不了，于是每次保存都会被拦。所以指纹是 `code|path|message`，行号只在 `reason` 里给人看。

### 10.5 配置目录写两处的原因

运行时从产品配置里解析项目配置目录，默认 `.codebuddy`，而桌面端自己的数据目录是 `.workbuddy`，构建之间并不总一致。只写错的那一处会产生最坏的失败模式：**看起来装好了，实际永远不跑**。所以两处都写，并用 `last_block_ts`（默认 5 秒窗口）对同一次 Stop 的重复触发去重，避免重复调用把 3 次预算烧成 1.5 次。

### 10.6 仍不做的

- 不自动改文件。改引用前要先判断"这条引用是活的，还是在叙述历史"，这一步是语义判断，不属于机械层。
- 不阻断 warning。`check` 的 W1–W4 全是信号，不是事实；用 warning 拦停会让门禁变成噪音源。
- 不做增量扫描。`check` 是纯本地文件遍历，毫秒级，缓存带来的失效风险不值得省这点时间。

## 10 触发器：为什么门禁挂在 Stop 上

前面 1–9 定义的都是"什么问题算不一致"。但如果检查只在你主动想起来的时候跑，它回答的是"你愿不愿意查"，不是"仓库一不一致"。三次对照实验里最清楚的一条数据是：**同一个任务，给了明确要求的那组 3/3 都去修了引用，没给要求的那组 3/3 都没修**——能力在，触发不在。

所以对外的接口不是 `check`，而是**阶段结束这个时刻**。

### 10.1 挂在哪里

| 事件 | 覆盖的场景 |
| --- | --- |
| `Stop` | 主 agent 认为自己做完了一轮 |
| `SubagentStop` | 子代理收工（多代理开发时，阶段完成发生在这里） |

不用 `PostToolUse`：每次写文件都验一次，既慢又会把 agent 打断在半句话上。也不只靠 pre-commit：agent 经常不 commit。

### 10.2 阻断的语义

钩子返回 `permissionDecision: deny` + `blocking`，运行时不会"打印一行日志然后放行"，而是把 `reason` 当成下一轮的用户指令**重新唤起 agent**。这是触发器与提醒的唯一实质差别：提醒可以不理，阻断必须处理。

`reason` 里必须同时给出三样东西，否则 agent 会乱改：

1. 每条 finding 的 `code + path:line + 原文`；
2. 该 code 的修法（`FIX_HINTS`），比如 E6 是"改指活跃版本，或若确属历史记录行尾加 `planctl:allow`"；
3. 明确的禁止项——"不要改 baseline.json 绕过"。

### 10.3 三个必须有的保险

**基线**。真实仓库接入时一定有历史遗留（迁移实测里首次 `check` 就有 18 处"文档搬了引用没搬"）。如果第一次就把全部问题丢给 agent，它要么疲于奔命，要么把钩子关掉——后者更常见。所以首跑只记基线、不拦；之后只拦基线之外的。

**棘轮**。基线不是永久豁免。每次运行用 `当前集合 ∩ 基线` 覆盖它：修好的问题自动移出，于是**重新弄坏会再被拦**。基线只减不增。

**次数上限**。默认 3 次。agent 断在"我修不好"的时候，无限阻断等于把会话锁死；第四次放行，把未解决项写进 `.planctl-hook/OPEN.md` 留证。这是个刻意的降级：宁可留一个可见的未解决记录，也不留一个不可用的仓库。

### 10.4 指纹为什么不含行号

`Finding.where` 是 `path:line`。如果指纹含行号，任何一次正文编辑都会让**同一个**问题看起来是新的，基线永远命中不了，于是每次保存都会被拦。所以指纹是 `code|path|message`，行号只在 `reason` 里给人看。

### 10.5 配置目录写两处的原因

运行时从产品配置里解析项目配置目录，默认 `.codebuddy`，而桌面端自己的数据目录是 `.workbuddy`，构建之间并不总一致。只写错的那一处会产生最坏的失败模式：**看起来装好了，实际永远不跑**。所以两处都写，并用 `last_block_ts`（默认 5 秒窗口）对同一次 Stop 的重复触发去重，避免重复调用把 3 次预算烧成 1.5 次。

### 10.6 仍不做的

- 不自动改文件。改引用前要先判断"这条引用是活的，还是在叙述历史"，这一步是语义判断，不属于机械层。
- 不阻断 warning。`check` 的 W1–W4 全是信号，不是事实；用 warning 拦停会让门禁变成噪音源。
- 不做增量扫描。`check` 是纯本地文件遍历，毫秒级，缓存带来的失效风险不值得省这点时间。

## 11 一个根目录多个项目

真实的接入场景并不总是"一个仓库一个项目"。本次直接装在工作区根目录时才发现：根目录没有 `docs/plans`，`check` 在 E0 处 `return`，钩子也在 `if not (root / PLANS).is_dir(): return 0` 处静默退出。**安装成功、配置正确、永远不跑**——和 §10.5 那个配置目录写错的情况是同一类失败，只是这次是逻辑层的。

### 11.1 判定顺序

```
root/docs/plans 存在  ->  只治理 root（旧行为，零变化）
不存在               ->  discover_projects(root)，逐个 check
一个都没有           ->  E0 warning（真的没什么可治理）
```

这条"就近优先"的规则是有意的保守选择：如果根目录自己就是一个项目，就不去猜它下面的子目录算不算独立项目。否则一个大仓库里 `vendor/`、`examples/` 随便放个 `docs/plans` 都会突然开始拦截。

### 11.2 引用必须按项目锚定

`check_references` 原来用 `root / ref` 判断存在性。单项目时这是对的；多项目时 `beta/README.md` 里的 `docs/plans/x.md` 会被解析到 `<root>/docs/plans/x.md`，于是**每个子项目都产出一堆假的 E7 断链**。

所以锚点从"根"改成"文件所属的项目根"。这里不能偷懒用 `(referrer.parent / ref)`：相对路径在文档里通常是相对项目根写的，不是相对文件所在目录。

实测验证方式：同一批目录分别用单项目视角和根目录视角各跑一次，错误数必须逐项目相等（A-1：4 = 4，B1-1：0 = 0，spec-coding-migration：0 = 0）。

### 11.3 一个被 O(n²) 掩盖的性能坑

改成多项目后检查变成 8.6 秒。profile 显示 `_relative_to_file` 被调用 **441,333 次**——它挂在"每个文件 × 每一行 × 每条搬家记录"的最内层循环里。但它只依赖文件名，与行无关，提到文件层即可：44 万次降到 1 万次以内，8.6s → 1.9s。

顺手把 `iter_text_files` 里的 `path.resolve().relative_to(root.resolve())` 换成 `path.relative_to(root)`（前者每个文件两次 syscall，且 root 已经 resolve 过），失败时才回退。

这也修正了 §10.6 的说法：**不再是毫秒级**。单项目 0.4s 以内，29 个项目 1.9s。钩子超时设 30s，余量足够；但如果哪天真要治理上百个项目，该做的是限制扫描范围，而不是加缓存。

### 11.4 基线在多项目下的语义

基线是一条扁平集合，指纹里带项目前缀。含义没变：老仓库接入时的既有债务不拦，新增的才拦。副作用是：**新出现一个带脏 `docs/plans` 的子目录会被判为"新增问题"**。这是想要的行为——新项目进来就该被 adopt，而不是白名单自动放过。
