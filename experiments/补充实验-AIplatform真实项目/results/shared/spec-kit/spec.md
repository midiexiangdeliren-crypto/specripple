# Feature Specification: 混淆矩阵实训增加特异度与平衡准确率

**Feature Branch**: `001-cm-metrics`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "老师希望在现有混淆矩阵实训里增加「特异度」和「平衡准确率」。学生调节阈值时，应能在现有操作界面和原指标一起看到二者。记录结果、完成实训以及评估回看时应该使用一致的值，旧实训记录应继续可读、可评估。不改变原有指标、数据集和完成流程。"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 调节阈值时同步看到两项新指标 (Priority: P1)

学生在混淆矩阵工作台（步骤 s2_metrics「分类指标与阈值权衡」）拖动阈值滑块时，界面在现有精确率/召回率/F1/准确率旁边同时显示「特异度」和「平衡准确率」，数值随阈值即时变化，与当前混淆矩阵四格一致。

**Why this priority**: 这是老师需求的核心——学生必须在操作界面直接看到两项新指标，否则功能不成立。

**Independent Test**: 在工作台把阈值调到任意档位，检查特异度 = TN/(TN+FP)、平衡准确率 = (召回率+特异度)/2，且与页面上的混淆矩阵数值吻合。

**Acceptance Scenarios**:

1. **Given** 学生处于 s2_metrics 步骤且阈值为默认 0.5（TP=562, FP=143, FN=125, TN=236），**When** 界面渲染指标区，**Then** 特异度显示为 236/379 ≈ 62.3%，平衡准确率显示为 (562/687+236/379)/2 ≈ 72.0%，且原有四项指标数值不变。
2. **Given** 学生把阈值调高到 0.6（TP=450, FP=107, FN=237, TN=272），**When** 指标刷新，**Then** 特异度上升为 272/379 ≈ 71.8%，平衡准确率 ≈ 68.6%，与阈值 0.5 时的值不同。
3. **Given** 学生点击「记录结果」，**When** 结果摘要生成，**Then** 摘要中同时包含特异度与平衡准确率，取值与界面当前显示一致。

### User Story 2 - 完成快照与评估回看使用一致的新指标 (Priority: P1)

学生提交完成实训后，后端权威快照固化特异度与平衡准确率；教师（或学生）在评估回看中看到的这两项值与实训时记录的值完全一致。

**Why this priority**: 与「记录结果、完成实训、评估回看一致」直接对应，是评测可信的前提。

**Independent Test**: 构造一次含 result_observed 事件的完成流程，校验冻结快照中包含与事件摘要一致的 specificity 与 balancedAccuracy 字段。

**Acceptance Scenarios**:

1. **Given** 事件流中最后一次 result_observed 的结果摘要包含特异度与平衡准确率，**When** 后端生成权威完成快照，**Then** 快照 finalResult 中包含 specificity 与 balancedAccuracy，且数值与摘要一致。
2. **Given** 学生提交的 finalResult 与事件派生的事实一致（含两项新指标），**When** 后端做事实一致性校验，**Then** 校验通过，完成流程与原来一致。
3. **Given** 评估规则基于新快照做规则评估，**When** 回看评估结果，**Then** 特异度与平衡准确率作为可展示指标出现，原有三维度评估结论不受影响。

### User Story 3 - 旧实训记录继续可读、可评估 (Priority: P2)

已有实训记录（完成快照中不含特异度/平衡准确率）在回看和评估时不报错、不失真；旧记录仍按原有四项指标展示与评估。

**Why this priority**: 保证兼容性，但不新增可见能力，故列于 P2。

**Independent Test**: 读取一份不含新字段的旧完成快照并执行评估规则，确认不抛错、评估维度与既有结论一致。

**Acceptance Scenarios**:

1. **Given** 一份不含 specificity/balancedAccuracy 的旧完成快照，**When** 评估回看加载该快照，**Then** 正常渲染，不因缺失新字段而报错。
2. **Given** 同一旧快照进入规则评估，**When** 评估执行，**Then** 评估结果与该快照在改动前得到的结论一致。

---

### Edge Cases

- **分母为零**：阈值极高导致 TP=0、FP=0（精确率与特异度分母为 0）时，指标按现有约定取 0（特异度在 TN 存在时仍可计算；仅在 TN+FP=0 的退化情况取 0），平衡准确率不得出现 NaN。
- **极端阈值 1.0**：全部判为负类，TP=0、FP=0、FN=687、TN=379，特异度=1.0，召回率=0，平衡准确率=0.5。
- **缺失新字段的旧事件/旧快照**：字段不存在时按「无该数据」处理，不阻塞读取与评估。
- **客户端值与事实不一致**：提交的特异度/平衡准确率与事件派生值不一致时，沿用现有事实一致性校验行为（拒绝完成）。

## Requirements *(mandatory)*

### Functional Requirements

- **FR-1**: 混淆矩阵工作台指标区 MUST 在现有指标（精确率、召回率、F1、准确率）旁同时显示「特异度」= TN/(TN+FP) 与「平衡准确率」= (召回率+特异度)/2。
- **FR-2**: 学生调节阈值时 MUST 即时刷新两项新指标，与混淆矩阵四格及现有指标使用同一份计算结果。
- **FR-3**: 「记录结果」生成的结果摘要 MUST 包含特异度与平衡准确率，与界面显示值一致。
- **FR-4**: 完成实训时，后端权威快照 MUST 从最后一条 result_observed 事件固化特异度（specificity）与平衡准确率（balancedAccuracy），与现有 threshold/accuracy/precision/recall/f1/matrix/totalRows 并列。
- **FR-5**: 提交的 finalResult 中若含特异度/平衡准确率，MUST 参与现有事实一致性校验；不含时按旧记录处理。
- **FR-6**: 评估回看 MUST 能展示快照中的两项新指标；快照不含新字段时 MUST 降级为原有展示且不报错。
- **FR-7**: 新指标计算 MUST 与现有指标共用同一套确定性数据集与四格推导，保证前端、后端快照与评估规则三者取值一致。
- **FR-8**: 现有四项指标、数据集（1066 行四桶）、完成门禁（至少调节一次阈值+记录一次结果）与诊断流程 MUST 保持不变。

### Key Entities *(include if feature involves data)*

- **分类指标结果（CmMetrics）**：现含 threshold、accuracy、precision、recall、f1、matrix(tp/fp/fn/tn)、totalRows；新增 specificity、balancedAccuracy 两个 0–1 区间标量。
- **完成快照 finalResult**：由事件固化的事实集合；新增可选字段 specificity、balancedAccuracy。
- **实训事件**：result_observed 的结果摘要承载界面当前全部指标（含新两项），是快照固化与评估回看的唯一事实来源。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-1**: 阈值滑块任一档位下，界面特异度与平衡准确率均等于由当前四格按公式计算的理论值（误差为 0）。
- **SC-2**: 同一次实训中，「记录结果」摘要、完成快照 finalResult、评估回看展示的三处特异度/平衡准确率数值完全一致。
- **SC-3**: 不含新字段的旧快照在回看与评估流程中 100% 正常完成，无新增错误。
- **SC-4**: 新增指标不改变既有四项指标、数据集与完成流程；既有相关测试全部保持通过。

## Assumptions

- **特异度定义**：Specificity = TN/(TN+FP)，以「普通酒」为负类；与精确率/召回率同用四格推导，分母为 0 时取 0（沿用现有取 0 约定）。
- **平衡准确率定义**：Balanced Accuracy = (Recall + Specificity)/2；分母退化时仍为两分量均值的标量，不产生 NaN。
- **字段命名**：沿用现有 camelCase 约定，新增字段名为 `specificity` 与 `balancedAccuracy`；中文标签为「特异度」「平衡准确率」。
- **展示位置**：两项新指标加入现有指标卡片/列表区域，不新开页面或步骤。
- **兼容策略**：旧快照缺字段视为可选数据，评估规则对新字段只做展示与一致性校验，不改变维度判定逻辑。
- **范围边界**：不改数据集（1066 行四桶）、阈值范围/步长/预设、诊断题与完成门禁；不动其他实训任务。
