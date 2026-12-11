"""Production learner contract, native classifier behavior and rebuild isolation."""

from dataclasses import replace
import inspect
from random import Random

import numpy as np
import pytest
from sklearn.tree import DecisionTreeClassifier

from string_isonoise.models import Label, LabelledTest
from string_isonoise.exceptions import InvalidEvidence
from string_isonoise.core import algorithm, disagreement
from string_isonoise.core.detection_oracle import (
    build_detection_oracle,
    update_detection_oracle,
    BuildDetectionOracle,
    UpdateDetectionOracle,
)
from string_isonoise.evaluation.ngram_linear_svm_development import query_free_guard

EXPECTED = dict(
    criterion="gini",
    splitter="best",
    max_depth=None,
    min_samples_split=2,
    min_samples_leaf=1,
    min_weight_fraction_leaf=0.0,
    max_features=None,
    random_state=17,
    max_leaf_nodes=None,
    min_impurity_decrease=0.0,
    class_weight=None,
    ccp_alpha=0.0,
    monotonic_cst=None,
)


def test_labels_parameters_and_public_contract(context, evidence):
    model = build_detection_oracle(evidence, context)
    assert type(model.classifier) is DecisionTreeClassifier
    assert model.classifier.get_params() == EXPECTED
    assert model.predict_many(sorted(evidence)) == [evidence[x] for x in sorted(evidence)]
    assert all(isinstance(y, Label) for y in model.predict_many([("UNSEEN",), ("",)]))
    assert model.predict_many([]) == []
    assert update_detection_oracle is BuildDetectionOracle is UpdateDetectionOracle is build_detection_oracle
    for function in (algorithm.string_isonoise, disagreement.calculate_string_disagreement):
        assert inspect.signature(function).parameters["learner"].default is build_detection_oracle


@pytest.mark.parametrize("label", list(Label))
def test_native_one_class(context, monkeypatch, label):
    fits = []
    original = DecisionTreeClassifier.fit

    def fit(self, X, y, *args, **kwargs):
        fits.append(list(y))
        return original(self, X, y, *args, **kwargs)

    monkeypatch.setattr(DecisionTreeClassifier, "fit", fit)
    model = build_detection_oracle({("x",): label, ("xx",): label}, context)
    assert fits == [[label.value, label.value]]
    assert type(model.classifier) is DecisionTreeClassifier
    assert model.classifier.classes_.tolist() == [label.value]
    assert model.classifier.get_depth() == 0 and model.classifier.get_n_leaves() == 1
    assert model.classifier.tree_.node_count == 1
    assert model.predict_many([("x",), ("unknown",), ("",)]) == [label] * 3


def test_empty_training_explicit(context):
    with pytest.raises(InvalidEvidence, match="EMPTY_TRAINING_SET"):
        build_detection_oracle({}, context)


def test_no_available_character_features_is_explicit(context):
    # Same unavailable-feature boundary as B3, with a domain-specific error.
    with pytest.raises(InvalidEvidence, match="NGRAM_FEATURES_UNAVAILABLE"):
        build_detection_oracle({("",): Label.FAIL}, context)


def test_raw_boolean_rejected(context):
    with pytest.raises(InvalidEvidence):
        build_detection_oracle({("a",): False}, context)


def test_fresh_tx_only_vocabulary(context):
    od = build_detection_oracle({("a",): Label.PASS, ("Z",): Label.FAIL}, context)
    on = build_detection_oracle({("a",): Label.PASS}, context)
    ot = build_detection_oracle({("a",): Label.PASS, ("β",): od(("β",))}, context)
    assert od.vectorizer.vocabulary_ == {"Z": 0, "a": 1}
    assert on.vectorizer.vocabulary_ == {"a": 0}
    assert ot.vectorizer.vocabulary_ == {"a": 0, "β": 1}
    before = dict(od.vectorizer.vocabulary_)
    od.predict_many([("Ω held-out-only",)])
    assert od.vectorizer.vocabulary_ == before
    assert len({id(m.vectorizer) for m in (od, on, ot)}) == 3
    assert len({id(m.vectorizer.vocabulary_) for m in (od, on, ot)}) == 3


def assert_same_tree(left, right):
    for attr in ("children_left", "children_right", "feature", "threshold", "value", "n_node_samples"):
        np.testing.assert_array_equal(
            getattr(left.classifier.tree_, attr), getattr(right.classifier.tree_, attr)
        )


def test_reproducible_order_and_fmin_independence(context, evidence):
    a = build_detection_oracle(evidence, context)
    b = build_detection_oracle(dict(reversed(list(evidence.items()))), context)
    c = build_detection_oracle(evidence, replace(context, fmin="ΩDIFFERENT"))
    probes = sorted(evidence) + [("novel",), ("Ω",), ("",)]
    for model in (b, c):
        assert a.vectorizer.vocabulary_ == model.vectorizer.vocabulary_
        assert_same_tree(a, model)
        assert a.predict_many(probes) == model.predict_many(probes)


def test_query_free_and_uses_context_serializer(context, evidence):
    serialized = []

    def serialize(x):
        serialized.append(x)
        return context.serialize(x)

    ctx = replace(context, serialize=serialize)
    serialized.clear()
    before = dict(evidence)
    with query_free_guard():
        model = build_detection_oracle(evidence, ctx)
        assert serialized == sorted(evidence)
        model(("novel",))
        assert serialized[-1] == ("novel",)
    assert evidence == before


def test_algorithm1_real_od_on_rebuilds(monkeypatch, context, evidence):
    # Observe the default builder's actual fit calls without replacing its outputs.
    original = DecisionTreeClassifier.fit
    fits = []

    def fit(self, X, y, *args, **kwargs):
        fits.append((self, X.copy(), list(y)))
        return original(self, X, y, *args, **kwargs)

    monkeypatch.setattr(DecisionTreeClassifier, "fit", fit)
    result = algorithm.string_isonoise(
        dict(evidence),
        LabelledTest(context.f, Label.FAIL),
        0,
        1,
        lambda x: Label.FAIL,
        context,
        Random(0),
        disagreement=lambda t, *a, **k: int(t.input == ("b",)),
    )
    assert result.QR == 1 and result.T[("b",)] is Label.FAIL
    # Initial OD, reduced ON, corrected OD, reduced ON after restart.
    assert [X.shape[0] for _, X, _ in fits] == [4, 3, 4, 3]
    assert len({id(model) for model, _, _ in fits}) == 4
    assert len(result.C) == 1 and result.V == {("b",): Label.FAIL}


def test_algorithm2_real_ot_fits_exact_ti(monkeypatch, context, evidence):
    from string_isonoise.core.detection_features import ExactCharacterCounts

    od = build_detection_oracle(evidence, context)
    fitted = []
    original = ExactCharacterCounts.fit_transform

    def fit(self, strings, y=None):
        fitted.append((self, list(strings)))
        return original(self, strings, y)

    monkeypatch.setattr(ExactCharacterCounts, "fit_transform", fit)
    before = dict(evidence)
    score = disagreement.calculate_string_disagreement(
        LabelledTest(("b",), Label.PASS),
        od,
        evidence,
        3,
        context,
        Random(0),
        mutator=lambda *a: ("Ω",),
    )
    assert score in range(4) and evidence == before
    assert len(fitted) == 3 and all(strings == ["a", "aa", "c", "Ω"] for _, strings in fitted)
    assert len({id(model) for model, _ in fitted}) == 3
    assert all(model is not od.vectorizer and "b" not in model.vocabulary_ for model, _ in fitted)
