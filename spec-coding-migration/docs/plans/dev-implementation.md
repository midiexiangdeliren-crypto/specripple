---
kind: topic
topic: dev-implementation
status: active
version: 1
updated: 2026-10-09
targets: []
merged_from: []
---
# 开发方向文档与仓库真值核对报告

核对日期：2026-10-09。对象：`Desktop\spec coding`（论文与开发文档 + `align-kit` 仓库检出 + `manual-tests` 实测留痕）。方法：走 specripple 技能的路径 C（普通项目最小条目化）建立条目集与验收，再把偏差逐条改到绿。裁决口径由维护者给定：**改文档表述以匹配真值，不动仓库真值**（不补打标签、不发 release、不改版本号、不提交推送）。

## 一、真值基线（实测）

| 事实 | 取证方式 | 结果 |
| --- | --- | --- |
| 版本 0.2.0 | `pyproject.toml:3` / `src/specripple/__init__.py:3` | 0.2.0，与文档一致 |
| git 标签 | `git tag -l` + `git ls-remote --tags origin` | 只有 v0.1.0 / v0.1.1，**无 v0.2.0** |
| GitHub release | releases 页面 | "There aren't any releases here."，**无任何 zip** |
| 分支状态 | `git status -sb` | `main == origin == c9d5c5a`，17 提交 |
| 分发产物 | `dist/` | 只有技能包目录 + `specripple-skill-v0.2.0.zip`；`dist/` 在 `.gitignore` 内 |
| LICENSE / CI | 仓库根 | **都没有**（.gitignore 无 .github，无 LICENSE 文件） |
| 测试套件 | `cd align-kit && uv run --no-sync pytest -q` | 150 passed in 60.17s，rc=0 |
| 三个实测仓 | `verify` / `detect --fail-on HIGH` | code-run 7、codex-run 43、skill-run/proj 7 全 PASS；detect 0 finding ×3 |
| 旧技能原文存档 | `git show e49998a / 6d996a4` + `cmp` | `src/specripple/legacy/` 四份字节一致 |
| 归档正文完整性 | `git show 1dd3103:<path>` 与工作区 sha256 逐一比对 | 四份一致；仓库外原件已永久不可取回 |

## 二、偏差与修法（第一层：仓库内文档）

1. `CHANGELOG.md:6` 写 `## v0.2.0 (git tag v0.2.0, …)`——该标签不存在 → 改为 `checkpoint commit 1dd3103 …; tag and release pending maintainer`。
2. `README.md:19`、`docs/migration.md:20`、`docs/architecture.md:33` 三处给出"从 GitHub release 下/取 zip"的取包路径——渠道不存在 → 只保留 `build-skill --out dist` 自构建，release 标注为"待维护者发版后补充"。
3. `docs/development-plan.md:12` 写检查点"（未推送）"，同文件 :19 写"已推送至 main"——自相矛盾，真值为已推送 → 统一为已推送并写明提交号，保留"标签仍为 v0.1.0/v0.1.1"。 <!-- planctl:allow 核对记录引用当时路径 -->
4. `docs/development-plan.md:25` 与 `docs/roadmap.md:16` 把"无遥测、无网络调用声明"列为待办——`README.md:70` 早已声明 → 从待办移入已完成并给出出处（销账）。 <!-- planctl:allow 核对记录引用当时路径 -->
5. `docs/archive/pre-skill-product/README.md:5` 与 `开发实现/README.md:7` 的当前有效文档清单含 `README.zh-CN.md`——该文件自 c9d5c5a 起不存在 → 删除，改为"仅中文版"。 <!-- planctl:allow 核对记录引用当时路径 -->
6. 图上不可达、按关键词补入：`docs/archive/pre-skill-product/对齐层-开发执行计划.md:79` 称 codex-run "五个提交留痕"，`git log` 实测 4 个（374a061 / 2e2243f / 8bd5580 / d945732）。归档正文按"字节级原样、不修订"约定不动，误差只记在同目录 README 的状态表（索引层）。
7. 归档完整性声明混用了可核实与不可核实的部分（同日补做，见 REQ-006）：`docs/archive/pre-skill-product/README.md:3` 称四份正文"sha256 与原件一致"。实测可核实的只是"自归档起未修订"——逐份 `git show 1dd3103:<path>` 与工作区 sha256 一致（`260668fa3fe2de6c` / `1a6df34344bb1542` / `b2e4acdabb427fb0` / `8c09ea3a6f5bea24`），且 `git log --all` 对这四个路径只有一行新增；"与原件一致"不可核实——原件在仓库外的 `开发实现/`，09-20 由旧工作区脚本 `recycle-old-docs.ps1` 用 `SendToRecycleBin` 删除，本轮枚举回收站仅 19 项且全为 10-07 之后的无关文件，四份 md 与三个 docx 均不可取回。修法：新建 `CHECKSUMS.sha256` 冻结基线 + `check_archive_checksums.py`（清单哈希与归档提交 blob 双检），README 声明改为可复核口径并显式标注旧口径停用原因。

## 三、第二层偏差：分发包是构建快照

仓库 README 改绿之后，`dist/specripple/runtime/README.md` 与 zip 内同名成员仍是 09-20 的旧快照——实测旧包成员 `'GitHub release' in text` 为 **True**，即"仓库全绿、分发包照发旧说明"。处理：`build-skill --out dist --force` 重建（54 文件，zip 指纹 `4b2bcfea05227301` → `5e525e55b46381a8`），并用新包自带入口跑真实回归 `scripts/run.py verify --root manual-tests/skill-run/proj` → PASS (7 assertions)，rc=0。缺口已登记为待办：`development-plan` 第 2 节"分发副本一致性门禁"、`roadmap` 近期表"分发副本一致性"（判据"副本与源文件不一致即失败"）。

## 四、验收配置（本轮新建）

`Desktop\spec coding\artifacts\`：REQ-001（发版事实表述与真值一致）、REQ-002（已完成项销账）、REQ-003（文档清单与实际文件名一致）、REQ-004（结论可重跑取证）、REQ-005（缺口进计划文档）、REQ-006（归档完整性声明可机器复核）、CON-001（四条纪律）、RAT-001（改表述 vs 补真值的裁决）、TASK-001…008（全部 done）。根 `assertions.yaml`：fail_to_pass 15 条（9 条文档表述 + 2 条比对脚本 command + 2 条登记核对 + 1 条清单存在 + 1 条口径句子，checker 分布 file_not_contains 7 / regex_match 2 / command 2 / file_contains 3 / file_exists 1），pass_to_pass 14 条（5 条跑真实检查的 command 断言 + 9 条钉住既有真值）。

最终门禁：`index` 16 条 rc=0；`detect --root . --fail-on HIGH` 0 finding rc=0；`verify --root .` **PASS (29 assertions)** rc=0。改前红态为 `FAIL (10 of 23 failed)`。

防"永真"自检：`check_dist_pkg_readme.py` 两次改坏输入均 exit 1（展开目录 + zip 都塞旧文案 → 指名目录差异；只塞 zip → 指名 zip 成员差异）；REQ-005 两条 file_contains 用删掉 bullet 的临时副本复跑 → `FAIL (2 of 3)`，rc=1；`check_archive_checksums.py` 两条分支各测一次（只动清单、测完逐字节还原：某条哈希改一个字符 → `[1] sha256 differs from manifest`；把归档当日已被修订的 README 以其自身正确哈希列入清单 → 清单分支过、blob 分支报 `[5] bytes differ from the archive commit blob`），还原后 `ARCHIVE FROZEN: 4 file(s) match manifest and archive commit`，rc=0。

## 五、候选三态结论

已修改：第二节 7 项 + 第三节分发副本。落盘面为仓库内 7 个 `.md`（`git diff --numstat` 每文件增删 1–5 行）加新增的 `docs/archive/pre-skill-product/CHECKSUMS.sha256`（未跟踪，待维护者入库），仓库外为 `开发实现/README.md` 一处、根目录两个核对脚本（`check_dist_pkg_readme.py` / `check_archive_checksums.py`）与整套条目集。 <!-- planctl:allow 核对记录引用当时路径 -->

已检查、无需修改：align-kit 实现侧（8 个命令、D1–D6 严重度、五个 checker、legacy 原文、版本号、测试与三包回归）实测与文档一致；`development-plan` 第 3 节 v0.2 五项文档标为待办且 grep 无实现；`roadmap` 发版/CI/LICENSE 与仓库无标签无 release 无 LICENSE 的事实一致；architecture 的"Claude Code 真机实测暂缓"属实；归档四份正文自 `1dd3103` 起未被修订（已钉）。

已核实为不可得（不再是待查项）：归档前位于 `开发实现/` 的四份 md 原件——09-20 经 `SendToRecycleBin` 删除，本轮枚举回收站仅 19 项且均为 10-07 之后的无关文件，比对无从进行；相应声明已停用并换成可复核口径。

尚未确认：三元 Bonsai 项目（`infer_ada_ternary`）目录不在 Desktop 与 E:，其 14→36 断言的应用记录仍是记录值、不可复跑；回收站枚举同样未见到该目录，缺的证据是项目本体或当时的原始日志副本。

## 六、复跑取证

```bash
cd "C:/Users/22143/Desktop/spec coding"
uv run --project align-kit --no-sync specripple index --root .
uv run --project align-kit --no-sync specripple detect --root . --fail-on HIGH   # rc=0
uv run --project align-kit --no-sync specripple verify --root .                  # rc=0, 29
python check_dist_pkg_readme.py                                                  # rc=0
python check_archive_checksums.py                                                # rc=0
cd align-kit && uv run --no-sync pytest -q                                       # 150 passed
```

注意 `command` 检查器以项目根为 cwd，跨项目跑子仓测试须写 `cd align-kit && …`；`uv run --project align-kit pytest` 会在父目录收集用例并 exit 3。verify 日志含中文路径时按二进制处理，核对 PASS/FAIL 须 `grep -a` 或直接读文件。

## 七、留给维护者

7 个 `.md` 未提交（`docs/`、`CHANGELOG.md`、`README.md`），另有仓库内新增未跟踪文件 `docs/archive/pre-skill-product/CHECKSUMS.sha256`（四份正文的冻结基线哈希，需决定是否入库）；代码与测试零改动；提交/推送/打标签/发 release 按约定由维护者执行。`check_archive_checksums.py` 以归档提交 `1dd3103` 为比对基准，若仓库历史被重写它会报 `ERROR ... rc=2` 而不是静默通过。已装旧包的宿主需重新复制 zip 或 `specripple init` 重装才会刷新内嵌 README。本机 `core.autocrlf=true`，提交时 git 会提示 LF→CRLF 规范化。
