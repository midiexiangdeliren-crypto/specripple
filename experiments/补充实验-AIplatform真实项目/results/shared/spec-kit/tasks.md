---
description: "Task list template for feature implementation"
---

# Tasks: 混淆矩阵实训增加特异度与平衡准确率

**Input**: Design documents from `specs/001-cm-metrics/`

**Prerequisites**: spec.md, plan.md

**Tests**: 验收测试已明确要求（前端 Vitest + 后端 pytest），测试先于实现（TDD）。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行（不同文件、无依赖）
- **[Story]**: 所属用户故事（US1/US2/US3，对应 spec.md）

## Phase 1: Setup

无需初始化——使用现有 Vitest 与 pytest 基础设施。本阶段为空。

## Phase 2: Foundational (Blocking Prerequisites)

- [ ] T001 在 `frontend/src/components/sandbox/confusionMatrix.ts` 的 `CmMetrics` 接口增加 `specificity`、`balancedAccuracy` 字段定义（类型 number，0–1），供 US1/US2 共用 [US1]

**Checkpoint**: 类型契约就绪，US1/US2 可并行实现。

## Phase 3: User Story 1 - 调节阈值时同步看到两项新指标 (P1) 🎯 MVP

**Goal**: 工作台指标区随阈值即时显示特异度与平衡准确率，与四格及原指标同源。

**Independent Test**: `npx vitest run src/components/sandbox/cmMetricsAcceptance.spec.ts` 验证任意阈值的公式取值与退化行为。

### Tests for User Story 1 ⚠️

- [ ] T002 [P] [US1] 编写前端验收测试 `frontend/src/components/sandbox/cmMetricsAcceptance.spec.ts`：直接调用生产入口 `buildCmDataset`/`computeCmMetrics`，断言 t=0.5 时 specificity=236/379、balancedAccuracy≈0.7202；t=0.6 时 specificity=272/379、balancedAccuracy≈0.6864；t=1.0 退化时 specificity=1、balancedAccuracy=0.5 且无 NaN；新指标与原指标同对象输出（先写测试，确认 FAIL）

### Implementation for User Story 1

- [ ] T003 [US1] 在 `frontend/src/components/sandbox/confusionMatrix.ts` 的 `computeCmMetrics` 中计算并返回两项新指标（依赖 T001、T002）
- [ ] T004 [US1] 在 `frontend/src/components/sandbox/ConfusionMatrixWorkbench.vue` 指标区展示「特异度」「平衡准确率」，复用 `cmPercent` 格式（依赖 T003）

**Checkpoint**: 阈值任一档位下界面两项新指标与公式值一致（T002 转绿）。

## Phase 4: User Story 2 - 完成快照与评估回看一致 (P1)

**Goal**: 后端权威快照固化并一致校验 specificity/balancedAccuracy，评估回看透出。

**Independent Test**: `python -m pytest tests/unit/test_cm_metrics_acceptance.py` 验证快照固化与一致性校验。

### Tests for User Story 2 ⚠️

- [ ] T005 [P] [US2] 编写后端验收测试 `backend/tests/unit/test_cm_metrics_acceptance.py`：直接调用 `_authoritative_final_result`，用含 specificity/balancedAccuracy 的 resultSummary 事件断言快照固化两字段且值一致；断言客户端 finalResult 与事实不一致时抛 FINAL_RESULT_FACT_MISMATCH；断言不含新字段的旧事件流照常固化（先写测试，确认 FAIL）

### Implementation for User Story 2

- [ ] T006 [US2] 在 `backend/app/services/training.py` `_authoritative_final_result` 的 confusion_matrix 分支白名单键集合加入 `specificity`、`balancedAccuracy`（依赖 T005）
- [ ] T007 [US2] 在 `backend/app/training/guidance.py` 的 result_observed 反馈文案中透出两项新指标百分比（依赖 T006）
- [ ] T008 [US2] 在 `backend/app/evaluation/providers/training.py` 中按需透出新指标，保持维度判定不变（依赖 T006）

**Checkpoint**: 记录结果、完成快照、评估回看三处取值一致（T005 转绿）。

## Phase 5: User Story 3 - 旧实训记录继续可读可评估 (P2)

**Goal**: 旧快照（无新字段）回看与评估零报错、结论不变。

**Independent Test**: 使用不含新字段的快照调用 `_rule_evaluation`/回读逻辑，与既有测试基线一致。

### Tests for User Story 3 ⚠️

- [ ] T009 [US3] 在 `backend/tests/unit/test_cm_metrics_acceptance.py` 追加旧快照兼容用例：无新字段的事件流生成快照不含 specificity/balancedAccuracy，`_rule_evaluation` 结论与既有基线一致（先写测试，确认 FAIL）

### Implementation for User Story 3

- [ ] T010 [US3] 核对 `backend/app/evaluation` 各处对新字段均为可选访问，必要时补 `get(key)` 防御（依赖 T009；若现有实现天然兼容则仅由测试证明）

## Phase 6: Polish & Cross-Cutting

- [ ] T011 运行既有相关测试确认零回归：`npx vitest run src/components/sandbox/confusionMatrix.spec.ts` 与 `python -m pytest tests/unit/test_confusion_matrix_training.py tests/integration/test_confusion_matrix_training_flow.py`
- [ ] T012 按 plan.md quickstart.md 完整跑通验收命令

---

## Dependencies & Execution Order

- T001 → T002 → T003 → T004（US1 链路）
- T005 → T006 → (T007, T008 可并行)（US2 链路）
- T009 → T010（US3，依赖 T006 完成后执行更有意义）
- T002 与 T005 可并行（不同文件）
- US1 与 US2 可并行推进；US3 最后收尾

## Parallel Opportunities

- T002 [P] 与 T005 [P]：前后端测试互不依赖，可同时编写并确认失败
- T007 与 T008：T006 完成后可并行

## Implementation Strategy

MVP = US1（界面可见两项新指标）。其次 US2（快照与回看一致），最后 US3（兼容收尾）。每阶段先确认新增测试 FAIL，实现后转绿，并保持既有测试通过。
