# Implementation Plan: 混淆矩阵实训增加特异度与平衡准确率

**Branch**: `001-cm-metrics` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-cm-metrics/spec.md`

## Summary

在现有混淆矩阵实训（train_cm_01）的指标体系中新增「特异度」Specificity=TN/(TN+FP) 与「平衡准确率」BalancedAccuracy=(Recall+Specificity)/2。前端 `computeCmMetrics` 与工作台指标区随阈值同步输出两项新指标；后端权威快照 `_authoritative_final_result` 从最后一条 result_observed 事件固化 `specificity`/`balancedAccuracy`，评估回读对新旧快照均兼容。数据集（1066 行四桶）、原有四项指标与完成门禁全部不变。

## Technical Context

**Language/Version**: Python 3.11（FastAPI 后端）+ TypeScript/Vue 3 前端
**Primary Dependencies**: FastAPI、Vue 3 + Vitest、pytest
**Storage**: PostgreSQL（既有实训事件/快照表，无 schema 变更；新字段存于 finalResult JSON）
**Testing**: Vitest（frontend）、pytest（backend/tests/unit）
**Target Platform**: Web（浏览器 + 服务端）
**Project Type**: Web application（backend/ + frontend/）
**Performance Goals**: 无新增性能要求（纯标量计算）
**Constraints**: 与既有确定性四桶数据集严格一致；旧快照零破坏
**Scale/Scope**: 单个实训任务的指标扩展，涉及前端指标计算/展示与后端快照/评估

## Constitution Check

`.specify/memory/constitution.md` 不存在，无项目级宪法约束需要检查。GATE 通过。

## Research（决策记录）

- **Decision**: 两个新指标与现有四项共用 `computeCmMetrics` / 后端 `_cm` 派生逻辑同一份四格结果。
  - Rationale: 保证 FR-7 一致性；避免各处重复实现漂移。
  - Alternatives: 在展示层单独计算 → 弃（三处口径易漂移）。
- **Decision**: 字段命名 `specificity`、`balancedAccuracy`（camelCase，中文标签「特异度」「平衡准确率」）。
  - Rationale: 与现有 `totalRows`/`resultSummary` 等命名一致。
  - Alternatives: `specificityRate`/`balancedAcc` → 弃（不符合现有风格）。
- **Decision**: 快照固化沿用现有「最后一条 result_observed + resultSummary 展开」机制，仅把新字段加入白名单键集合。
  - Rationale: 机制已被 data_split/outlier 复用，改动面最小，天然兼容旧记录（键不存在则不写入）。
  - Alternatives: 新增事件类型或新表 → 弃（超范围且破坏兼容）。
- **Decision**: 分母为 0 时取 0，与现有 precision/recall/f1 的退化约定一致。
- **Decision**: 评估规则（rubrics/_rule_evaluation）对新字段只做透出与一致性，不改变维度判定。

## Data Model（finalResult 契约变更）

CmMetrics（前端 TS 接口 `frontend/src/components/sandbox/confusionMatrix.ts`）与后端快照事实新增：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `specificity` | number ∈ [0,1] | TN+FP=0 时取 0 | TN/(TN+FP) |
| `balancedAccuracy` | number ∈ [0,1] | 不产生 NaN | (Recall+Specificity)/2 |

参考值（1066 行四桶数据集）：
- t=0.5: tp=562, fp=143, fn=125, tn=236 → specificity=236/379≈0.6227, balancedAccuracy≈0.7202
- t=0.6: tp=450, fp=107, fn=237, tn=272 → specificity=272/379≈0.7177, balancedAccuracy≈0.6864
- t=1.0（退化）: tp=0, fp=0, fn=687, tn=379 → specificity=1.0, balancedAccuracy=0.5

旧快照：两字段缺失 → 按可选处理，回读/评估不报错。

## Project Structure

```text
backend/
├── app/
│   ├── services/training.py          # _authoritative_final_result 白名单加 specificity/balancedAccuracy
│   ├── training/guidance.py          # result_observed 反馈文案带上两项新指标（可选）
│   └── evaluation/providers/training.py  # 复算/评估透出新指标（可选）
└── tests/unit/test_cm_metrics_acceptance.py   # 本次新增验收测试

frontend/
└── src/components/sandbox/
    ├── confusionMatrix.ts            # CmMetrics 增字段 + computeCmMetrics 计算
    ├── ConfusionMatrixWorkbench.vue  # 指标区展示两项新指标
    └── cmMetricsAcceptance.spec.ts   # 本次新增验收测试

specs/001-cm-metrics/
├── spec.md / plan.md / tasks.md
```

**Structure Decision**: 沿用既有 backend/ + frontend/ 双端结构；无新增目录、无 schema 迁移。

## Quickstart（验证方式）

1. 前端：`cd frontend && npx vitest run src/components/sandbox/cmMetricsAcceptance.spec.ts`
2. 后端：`cd backend && python -m pytest tests/unit/test_cm_metrics_acceptance.py`
3. 期望：实现完成后两者全绿；实现前按 TDD 应失败（本阶段只交付测试）。
