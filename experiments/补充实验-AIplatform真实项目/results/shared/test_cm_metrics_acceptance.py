"""验收测试（specs/001-cm-metrics）：混淆矩阵实训新增「特异度」与「平衡准确率」。

直接调用生产入口 `_authoritative_final_result` / `_rule_evaluation`，覆盖：
- US2：result_observed 摘要含 specificity/balancedAccuracy 时，权威快照固化两字段且值一致；
  客户端 finalResult 与事实不一致时按 FINAL_RESULT_FACT_MISMATCH 拒绝。
- US3：不含新字段的旧事件流照常完成、快照不含新字段，规则评估结论与既有基线一致。
"""

from types import SimpleNamespace

import pytest

from app.core.errors import AppError
from app.services.training import _authoritative_final_result
from app.training.diagnosis import diagnosis_answers
from app.training.evaluation_runtime import _rule_evaluation


def _row(event_id: str, event_type: str, step_id: str, **payload) -> SimpleNamespace:
    return SimpleNamespace(
        event_id=event_id, event_type=event_type, step_id=step_id, payload=payload
    )


def _cm_summary(threshold: float, *, with_new_fields: bool = True) -> dict:
    """由四桶数据集推导结果摘要（与前端/既有单测同一套确定性数据）。"""
    buckets = [
        (562, 0.5, 1.0, True),
        (125, 0.15, 0.5, True),
        (143, 0.5, 0.9, False),
        (236, 0.0, 0.45, False),
    ]
    tp = fp = fn = tn = 0
    for n, lo, hi, positive in buckets:
        for i in range(n):
            score = lo + (i + 0.5) / n * (hi - lo)
            predicted = score > threshold
            if positive and predicted:
                tp += 1
            elif positive:
                fn += 1
            elif predicted:
                fp += 1
            else:
                tn += 1
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    summary = {
        "threshold": threshold,
        "accuracy": (tp + tn) / (tp + fp + fn + tn),
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0,
        "matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "totalRows": tp + fp + fn + tn,
    }
    if with_new_fields:
        specificity = tn / (tn + fp) if (tn + fp) else 0.0
        summary["specificity"] = specificity
        summary["balancedAccuracy"] = (recall + specificity) / 2
    return summary


def _cm_rows(threshold: float, *, with_new_fields: bool = True):
    metrics = _cm_summary(threshold, with_new_fields=with_new_fields)
    return [
        _row("e1", "step_started", "s1_matrix"),
        _row("e2", "action_executed", "s1_matrix", action="inspect_cell", cell="tp"),
        _row("e3", "step_started", "s2_metrics"),
        _row("e4", "parameter_changed", "s2_metrics", param="threshold", value=threshold),
        _row("e5", "result_observed", "s2_metrics", resultSummary=metrics),
        _row("e6", "step_started", "s3_diagnose"),
        _row("e7", "action_executed", "s3_diagnose", action="submit_diagnosis",
             answers=diagnosis_answers("confusion_matrix")),
        _row("e8", "step_completed", "s3_diagnose"),
    ], metrics


class TestSnapshotFreezesNewMetrics:
    def test_snapshot_includes_specificity_and_balanced_accuracy(self):
        rows, metrics = _cm_rows(0.5)
        facts = _authoritative_final_result(
            {"method": "confusion_matrix"}, "confusion_matrix", rows
        )
        assert facts["method"] == "confusion_matrix"
        assert facts["threshold"] == 0.5
        # 原有指标保持不变
        assert facts["matrix"] == metrics["matrix"]
        assert facts["precision"] == pytest.approx(metrics["precision"])
        assert facts["recall"] == pytest.approx(metrics["recall"])
        # 新指标与事件摘要一致
        assert facts["specificity"] == pytest.approx(metrics["specificity"])
        assert facts["balancedAccuracy"] == pytest.approx(metrics["balancedAccuracy"])

    def test_snapshot_values_track_threshold(self):
        facts_50 = _authoritative_final_result(
            {"method": "confusion_matrix"}, "confusion_matrix", _cm_rows(0.5)[0]
        )
        facts_60 = _authoritative_final_result(
            {"method": "confusion_matrix"}, "confusion_matrix", _cm_rows(0.6)[0]
        )
        # 阈值升高 → 特异度上升（更少误报）、平衡准确率下降（召回损失占优）
        assert facts_60["specificity"] > facts_50["specificity"]
        assert facts_60["balancedAccuracy"] < facts_50["balancedAccuracy"]

    def test_client_fact_mismatch_rejected(self):
        rows, metrics = _cm_rows(0.6)
        bad = {"method": "confusion_matrix", "specificity": metrics["specificity"] + 0.1}
        with pytest.raises(AppError) as exc:
            _authoritative_final_result(bad, "confusion_matrix", rows)
        assert exc.value.status_code == 409
        assert exc.value.code == "FINAL_RESULT_FACT_MISMATCH"

    def test_client_result_matching_events_passes(self):
        rows, metrics = _cm_rows(0.6)
        client = {"method": "confusion_matrix", **metrics}
        facts = _authoritative_final_result(client, "confusion_matrix", rows)
        assert facts["specificity"] == pytest.approx(metrics["specificity"])
        assert facts["balancedAccuracy"] == pytest.approx(metrics["balancedAccuracy"])


class TestLegacyRecordCompatibility:
    def test_old_flow_freezes_without_new_fields(self):
        rows, _ = _cm_rows(0.6, with_new_fields=False)
        facts = _authoritative_final_result(
            {"method": "confusion_matrix"}, "confusion_matrix", rows
        )
        assert "specificity" not in facts
        assert "balancedAccuracy" not in facts
        assert facts["matrix"] == {"tp": 450, "fp": 107, "fn": 237, "tn": 272}

    def test_legacy_snapshot_evaluates_as_before(self):
        rows, _ = _cm_rows(0.6, with_new_fields=False)
        facts = _authoritative_final_result(
            {"method": "confusion_matrix"}, "confusion_matrix", rows
        )
        evidence_ids = [r.event_id for r in rows]
        snapshot = {
            "sessionId": "trs_legacy",
            "status": "completed",
            "snapshotVersion": "completion-v1",
            "taskRequirements": [
                {"id": f"requirement_{i}", "summary": s, "status": "satisfied",
                 "evidenceRefs": [*evidence_ids, "result_final"]}
                for i, s in enumerate(
                    [
                        "认识混淆矩阵四个格子的含义",
                        "至少调节一次分类阈值并观察指标变化",
                        "提交包含阈值与分类指标的完成快照",
                    ],
                    start=1,
                )
            ],
            "expectedStepOrder": ["s1_matrix", "s2_metrics", "s3_diagnose"],
            "eventSummaries": [
                {"eventId": r.event_id, "stepId": r.step_id, "sequenceNo": i,
                 "summary": r.event_type}
                for i, r in enumerate(rows, start=1)
            ],
            "finalResult": facts,
            "artifacts": [],
        }
        overall, dimensions = _rule_evaluation(snapshot)
        assert overall == "excellent"
        assert all(d["level"] == "excellent" for d in dimensions)
