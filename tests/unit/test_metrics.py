import pytest
from string_isonoise.evaluation.detection_metrics import (
    precision_recall_f1,
    precision_at_k,
    predicted_noisy_set,
)
from string_isonoise.evaluation.query_metrics import query_metrics
from string_isonoise.models import AlgorithmRunResult, Correction, IterationTrace, Label, Status


def test_set_metrics_and_ranking():
    m = precision_recall_f1({1, 2}, {2, 3})
    assert m["precision"] == m["recall"] == m["f1"] == 0.5
    assert precision_at_k([1, 2, 3], {2, 3}, 2) == 0.5
    assert precision_recall_f1(set(), set())["f1"] == 0


def test_detection_outputs_are_explicit():
    result = AlgorithmRunResult(
        {},
        lambda x: Label.PASS,
        [Correction(("a",), Label.PASS, Label.FAIL)],
        1,
        Status.COMPLETED,
        {},
        [IterationTrace(1, {}, [("b",)], [("b",)]), IterationTrace(2, {}, [("c",)], [("c",)])],
    )
    assert predicted_noisy_set(result, "confirmed_corrections") == {("a",)}
    assert predicted_noisy_set(result, "first_suspicious") == {("b",)}
    assert predicted_noisy_set(result, "union_suspicious") == {("b",), ("c",)}
    with pytest.raises(ValueError):
        predicted_noisy_set(result, None)


def test_query_accounting():
    assert query_metrics(2, 1)["noisy_labels_per_query"] == 0.5
    assert query_metrics(0, 0)["noisy_labels_per_query"] == 0
    with pytest.raises(ValueError):
        query_metrics(2, 3)
