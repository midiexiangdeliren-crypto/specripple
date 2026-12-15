# 实验记录

按研究问题索引实验报告、协议、评分和复核材料。早期实验沿用原目录编号，便于核对冻结记录。

## 交付可靠性与验收门禁

| 实验 | 记录 | 主要观测 |
| --- | --- | --- |
| 简述与详细规格对照 | [报告](../experiment5/results/REPORT5.md) | 各组整项通过为 0/8、7/8、8/8。 |
| Spec Kit 工作流对照 | [报告](../experiment9/results/REPORT9.md) | 非交互 Spec Kit 通过 118/134 项隐藏验收，整项通过 0/8。 |
| AI 自拟门禁复查 | [分析](03-AI自拟门禁复查/分析.md) | 两组固定相同起点，外部验收均为 118/134。 |
| Spec Kit 交互澄清 | [报告](<04-Spec Kit交互澄清/results/REPORT.md>) | 八次试跑获得 34 个回答，隐藏验收为 96/134。 |
| Specripple 真实门禁配对 | [报告](05-Specripple真实门禁配对/results/REPORT.md) | 96/134 到 105/134 的增量集中于一次原始回归修复。 |
| Specripple 与普通 pytest 对照 | [报告](06-Specripple新任务与普通pytest对照/results/REPORT.md) | 三次人为缩窄命令均被门禁拦截。 |
| 跨模型自写测试 | [报告](../experiment6/results/REPORT6.md) | 模型自测通过的交付仍可能未通过隐藏验收。 |
| 测试覆盖与独立性 | [报告](../experiment7/results/REPORT7.md) | 固定交付物后比较不同测试套件及验收口径。 |
| 行为缺陷与崩溃 | [报告](../experiment8/results/REPORT8.md) | 基本运行检查捕捉到 20/26 个崩溃，放过了 42/42 个可运行的行为缺陷。 |

## 补充试跑

| 实验 | 记录 |
| --- | --- |
| Spec Kit 首次开发验收 | [报告](<补充实验-Spec Kit首次开发验收/results/REPORT.md>) |
| Spec Kit 需求变更验收 | [报告](<补充实验-Spec Kit需求变更验收/results/REPORT.md>) |
| 需求变更影响追踪 | [报告](补充实验-需求变更影响追踪/results/REPORT.md) |
| AIplatform 真实项目 | [报告](补充实验-AIplatform真实项目/results/REPORT.md) |
| AIplatform 架构变更 | [报告](补充实验-AIplatform架构变更/results/REPORT.md) |
| AIplatform 持久同步重构 | [报告](补充实验-AIplatform持久同步重构/results/REPORT.md) |
| Specripple 需求变更补测 | [报告](补充实验-Specripple需求变更补测/results/REPORT.md) |

## 早期探索

早期研究的订单变更、真实开源项目、冲突文档和门禁回放记录见 [研究记录总览](../RESEARCH.md)。历史迁移的原始快照与日志见 [迁移记录](../migration/MIGRATION.md)。

## 复核

本目录下的 `results/cli/` 保存每次调用的状态、模型信息和可用的最终回复。完整会话、调试输出、截图和 AIplatform 的实现副本仅保留在本地。个人目录已用 `<USER_HOME>` 替换。

冻结清单中的哈希对应实验当时的原件。部分脚本已调整插件定位路径，库存变更实验的旧规格链接已指向首次开发的对应文件，脱敏后的文件和调用摘要无法用原件哈希校验。复跑需要准备对应版本的 WorkBuddy、插件环境和实验底座，请在独立副本中运行，避免覆盖现有结果。
