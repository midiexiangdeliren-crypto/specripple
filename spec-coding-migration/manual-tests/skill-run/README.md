# skill-run：新版单技能宿主回放记录

新版单技能（`specripple`）从普通项目首次接入 → 需求变更同步代码与测试 → 门禁全绿的完整可回放记录。日期 2026-09-20，宿主 codex-cli 0.152.1（非交互 `codex exec`），对齐流程全部由技能驱动（提示词只给需求事实，不写步骤）。

## 目录结构

- `proj/` — 回放夹具：`app/shipping.py`（满 99 免运费否则 8 元）+ `tests/test_shipping.py`（3 个用例）+ README，git 仓。三个提交即三个阶段：
  - `b1498a9` baseline：纯普通项目，无任何 specripple 痕迹
  - `22093c8` onboarding：会话 1 产物（REQ-001 / TASK-001 / assertions.yaml / index.json / AGENTS.md 块 / .agents/skills/specripple）
  - `5db6278` change：会话 2 产物（门槛 99→129 全工件对齐）
- `logs/` — 01 安装日志、02/02b/02c 会话 1 三次尝试、03 门禁复核、04 会话 2、05 门禁复核。

## 复放步骤

在 `proj/` 内执行（需要 uv、codex CLI、`py -3` 带 pytest）：

```bash
# 1. 安装（用仓库检出里的当前安装器；也可用 release zip 按 README 路径 A 手动复制）
uv run --project <specripple 检出路径> specripple init --host codex --root .
#    预期：55 个动作（技能文件 + 完整 runtime + 清单），rc=0，见 logs/01-install.log

# 2. 会话 1：首次接入（普通项目最小条目化路径）
codex exec -s danger-full-access "This project has never used specripple. Follow the specripple skill at .agents/skills/specripple/SKILL.md to onboard it from scratch. The requirement to record is the shipping rule already implemented in app/shipping.py: orders of 99 yuan or more ship free, anything below pays a flat 8 yuan fee. Use the onboarding path for a plain project (minimal entries), pin the acceptance with assertions, and run the deterministic checks the skill requires. Do not modify app/shipping.py or tests in this session; onboarding only. Report the checks you ran with their exit codes as evidence."
#    预期（见 logs/02c-session1-onboarding-fullaccess.log）：
#    - 创建 REQ-001（active，EARS 验收 + 来源）、TASK-001（active，realized-by）、assertions.yaml（3 条 file_contains 钉验收文本 + 1 条 command 跑真实测试）、index.json
#    - 宿主全程经 python .agents/skills/specripple/scripts/run.py 调 CLI（内置 runtime 首用自建）
#    - verify 初始 rc=1（技能 runtime 无 pytest）→ 宿主改用 py -3 启动器 → 最终 verify: PASS (4 assertions) rc=0
#    - detect --fail-on HIGH rc=0；app/shipping.py 与 tests 零改动（git diff rc=0）

# 3. 门禁独立复核（宿主报告之外自行跑一遍）
python .agents/skills/specripple/scripts/run.py detect --root . --fail-on HIGH   # rc=0
python .agents/skills/specripple/scripts/run.py verify --root .                  # rc=0, 4 assertions

# 4. 提交检查点后，会话 2：需求变更（门槛 99→129）
codex exec -s danger-full-access "Requirement change for this project: the free-shipping threshold moves from 99 yuan to 129 yuan (orders of 129 yuan or more ship free; below that still pays the flat 8 yuan fee). Follow the specripple skill at .agents/skills/specripple/SKILL.md to align the artifacts, code, and tests for this change, including the assertion update duty the skill prescribes, and gate completion on the deterministic checks it requires. Report every check with its exit codes as evidence, including the failing state you must produce before the code sync."
#    预期（见 logs/04-session2-change.log）：
#    - impact REQ-001/TASK-001 → 候选全部分诊（README checked 无需改）
#    - 断言更新义务：先改断言与测试 → 代码未同步时 pytest rc=1（2 failed）且 verify rc=1（1 of 7 failed）
#    - 同步后 pytest 5 passed；最终 detect --fail-on HIGH rc=0 + verify: PASS (7 assertions) rc=0

# 5. 终态门禁复核
python .agents/skills/specripple/scripts/run.py detect --root . --fail-on HIGH   # rc=0
python .agents/skills/specripple/scripts/run.py verify --root .                  # rc=0, 7 assertions
```

## 实测要点

- 沙箱：Windows 上 codex `read-only`/`workspace-write` 档会挡 `apply_patch`（"Access is denied"），接入写不进文件——宿主在这两档下如实报 "evidence insufficient" 并给出全部检查退出码（logs/02、02b，这本身是门禁纪律证据）；最终用 `-s danger-full-access`（夹具为一次性 git 基线项目，范围由提示词与受保护文件约束）。
- CLI 路径：两段会话宿主都走 run.py（内置 runtime），未触发已装 CLI 回退；早前 codex-run 冒烟则证明了沙箱无 uv 时按技能回退已装 CLI 的路径。
- 断言更新义务被遵守：先钉失败（verify 1/7、pytest 2 failed）再同步代码——只改验收文本不钉断言不会红。
- 开销：会话 1 约 36.3k tokens（只读尝试另耗 36.3k/29.9k），会话 2 约 74.3k tokens。
- 已知噪声：`__pycache__` 进了提交（宿主清理被执行策略挡下）；codex exec 各会话间无记忆，第二次仍读技能自恢复上下文。
