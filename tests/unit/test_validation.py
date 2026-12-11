import pytest
from string_isonoise.models import Label
from string_isonoise.evaluation import clean_validation
from string_isonoise.evaluation.clean_validation import held_out, validate_clean
from string_isonoise.evaluation.recovery_metrics import evaluate_oracle
from string_isonoise.exceptions import ConfigurationError, UnsuitableValidation


def test_classwise_metrics():
    labels = {("a",): Label.PASS, ("b",): Label.FAIL}
    m = evaluate_oracle(lambda x: Label.PASS, labels)
    assert m["Pass"]["precision"] == 0.5 and m["Pass"]["recall"] == 1
    assert m["Fail"]["f1"] == 0 and m["one_class_collapse"]


def test_no_leak_and_pending_gate(context, evidence):
    before = dict(evidence)
    report, suite = validate_clean(
        evidence, context, {("aa",): Label.FAIL, ("cc",): Label.FAIL, ("z",): Label.PASS}
    )
    assert suite == {("cc",): Label.FAIL, ("z",): Label.PASS} and evidence == before
    assert report["criterion_pending"] and report["overlap_removed"] == 1
    with pytest.raises(ConfigurationError):
        validate_clean(evidence, context, suite, final=True)


def test_overlap_unsuitable(evidence):
    with pytest.raises(UnsuitableValidation):
        held_out(evidence, evidence)


@pytest.mark.parametrize("label", [Label.PASS, Label.FAIL])
@pytest.mark.parametrize("remove_other_class", [False, True])
@pytest.mark.parametrize("final", [False, True])
def test_missing_ground_truth_class_is_unsuitable(
    context, evidence, monkeypatch, label, remove_other_class, final
):
    validation = {("held-out",): label}
    if remove_other_class:
        overlap = ("aa",) if label is Label.PASS else ("b",)
        validation[overlap] = label.flipped()

    def forbidden(*args, **kwargs):
        raise AssertionError("Unsuitable validation must stop before configuration/build/evaluation")

    monkeypatch.setattr(clean_validation, "validate_acceptance_config", forbidden)
    monkeypatch.setattr(clean_validation, "build_detection_oracle", forbidden)
    monkeypatch.setattr(clean_validation, "evaluate_oracle", forbidden)
    with pytest.raises(UnsuitableValidation, match="at least one Pass and at least one Fail"):
        validate_clean(evidence, context, validation, criteria=None, final=final)


def test_missing_final_criteria_stops_before_learner(context, evidence, monkeypatch):
    validation = {("pass",): Label.PASS, ("fail",): Label.FAIL}

    def forbidden(*args, **kwargs):
        raise AssertionError("Invalid configuration must stop before learner construction/evaluation")

    monkeypatch.setattr(clean_validation, "build_detection_oracle", forbidden)
    monkeypatch.setattr(clean_validation, "evaluate_oracle", forbidden)
    with pytest.raises(ConfigurationError, match="pilot-frozen clean acceptance rule"):
        validate_clean(evidence, context, validation, criteria=None, final=True)


def test_valid_configuration_precedes_learner(context, evidence, monkeypatch):
    validation = {("pass",): Label.PASS, ("fail",): Label.FAIL}
    calls = []
    original_validate = clean_validation.validate_acceptance_config

    def check_config(criteria, *, final):
        calls.append("configuration")
        original_validate(criteria, final=final)

    def build(T, ctx):
        calls.append("build")
        return validation.__getitem__

    def evaluate(oracle, suite):
        calls.append("evaluate")
        return evaluate_oracle(oracle, suite)

    monkeypatch.setattr(clean_validation, "validate_acceptance_config", check_config)
    monkeypatch.setattr(clean_validation, "build_detection_oracle", build)
    monkeypatch.setattr(clean_validation, "evaluate_oracle", evaluate)
    report, _ = validate_clean(evidence, context, validation, {"policy": "noncollapse_only"}, final=True)
    assert calls == ["configuration", "build", "evaluate"]
    assert report["accepted"]


@pytest.mark.parametrize("prediction", [Label.PASS, Label.FAIL])
def test_one_class_predictions_reject_learner(context, evidence, monkeypatch, prediction):
    validation = {("pass",): Label.PASS, ("fail",): Label.FAIL}
    monkeypatch.setattr(clean_validation, "build_detection_oracle", lambda *args: lambda x: prediction)
    report, suite = validate_clean(evidence, context, validation, {"policy": "noncollapse_only"}, final=True)
    assert suite == validation
    assert report["metrics"]["validation_classes"] == ["Fail", "Pass"]
    assert report["metrics"]["one_class_collapse"]
    assert not report["accepted"]
    assert report["reasons"] == ["one_class_collapse"]


def test_eligible_suite_need_not_be_balanced(context, evidence, monkeypatch):
    validation = {(f"pass-{i}",): Label.PASS for i in range(9)}
    validation[("fail",)] = Label.FAIL
    monkeypatch.setattr(clean_validation, "build_detection_oracle", lambda *args: validation.__getitem__)
    report, suite = validate_clean(evidence, context, validation, {"policy": "noncollapse_only"})
    assert suite == validation
    assert report["accepted"] and not report["metrics"]["one_class_collapse"]
    for label in ("Pass", "Fail"):
        for metric in ("precision", "recall", "f1"):
            assert report["metrics"][label][metric] == 1


@pytest.mark.parametrize("minimum,accepted", [(0.4, True), (0.6, False)])
def test_existing_numerical_criteria_still_apply(context, evidence, monkeypatch, minimum, accepted):
    validation = {("p1",): Label.PASS, ("p2",): Label.PASS, ("f1",): Label.FAIL, ("f2",): Label.FAIL}
    predictions = {**validation, ("p2",): Label.FAIL, ("f2",): Label.PASS}
    monkeypatch.setattr(clean_validation, "build_detection_oracle", lambda *args: predictions.__getitem__)
    # Thresholds are test fixtures, not selected research parameters.
    criteria = {"policy": "per_class_min_f1", "min_f1": {"Pass": minimum, "Fail": minimum}}
    report, _ = validate_clean(evidence, context, validation, criteria, final=True)
    assert not report["metrics"]["one_class_collapse"]
    assert report["accepted"] is accepted and report["criteria"] == criteria
    assert report["reasons"] == (
        []
        if accepted
        else [
            "Pass_f1_below_frozen_minimum",
            "Fail_f1_below_frozen_minimum",
        ]
    )
    for label in ("Pass", "Fail"):
        for metric in ("precision", "recall", "f1"):
            assert report["metrics"][label][metric] == 0.5
