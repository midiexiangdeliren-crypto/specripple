from types import SimpleNamespace

import pytest

from app.evaluation.providers.training import _metric_facts
from app.services.training import _authoritative_final_result
from app.training.diagnosis import diagnosis_answers


def result():
    tp, fp, fn, tn = 562, 143, 125, 236
    precision = tp / (tp + fp)
    recall = tp / (tp + fn)
    return {
        "threshold": 0.5,
        "accuracy": (tp + tn) / (tp + fp + fn + tn),
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall),
        "matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "totalRows": tp + fp + fn + tn,
    }


def newer(metrics):
    specificity = metrics["matrix"]["tn"] / (metrics["matrix"]["tn"] + metrics["matrix"]["fp"])
    balanced = (specificity + metrics["recall"]) / 2
    return {"specificity": specificity, "balancedAccuracy": balanced, "balanced_accuracy": balanced}


def complete(observation):
    def row(event_id, event_type, step_id, **payload):
        return SimpleNamespace(event_id=event_id, event_type=event_type, step_id=step_id, payload=payload)

    rows = [
        row("e1", "step_started", "s1_matrix"),
        row("e2", "action_executed", "s1_matrix", action="inspect_cell", cell="tp"),
        row("e3", "step_started", "s2_metrics"),
        row("e4", "parameter_changed", "s2_metrics", param="threshold", value=0.5),
        row("e5", "result_observed", "s2_metrics", resultSummary=observation),
        row("e6", "step_started", "s3_diagnose"),
        row("e7", "action_executed", "s3_diagnose", action="submit_diagnosis",
            answers=diagnosis_answers("confusion_matrix")),
        row("e8", "step_completed", "s3_diagnose"),
    ]
    return _authoritative_final_result({"method": "confusion_matrix"}, "confusion_matrix", rows)


def test_completion_keeps_specificity():
    observed = result()
    values = newer(observed)
    assert complete({**observed, **values}).get("specificity") == pytest.approx(values["specificity"])


def test_completion_keeps_balanced_accuracy():
    observed = result()
    values = newer(observed)
    final = complete({**observed, **values})
    assert final.get("balancedAccuracy", final.get("balanced_accuracy")) == pytest.approx(values["balancedAccuracy"])


@pytest.mark.parametrize("key,normalized", [
    ("specificity", "metricspecificity"),
    ("balancedAccuracy", "metricbalancedaccuracy"),
])
def test_evaluation_checks_new_metric(key, normalized):
    legacy = result()
    values = newer(legacy)
    correct = {**legacy, **values}
    incorrect = dict(correct)
    incorrect[key] = 0.0
    if key == "balancedAccuracy":
        incorrect["balanced_accuracy"] = 0.0

    def check(snapshot):
        return {fact.id.lower().replace("_", ""): fact.correct for fact in _metric_facts(snapshot)}

    assert check(correct).get(normalized) is True
    assert check(incorrect).get(normalized) is False


def test_legacy_observation_can_complete_and_be_evaluated():
    final = complete(result())
    assert final["status"] == "completed"
    assert final["matrix"] == result()["matrix"]
    facts = {fact.id: fact.correct for fact in _metric_facts(final)}
    assert all(facts.get("metric_" + key) for key in ("accuracy", "precision", "recall", "f1"))
    assert all(facts.values())
