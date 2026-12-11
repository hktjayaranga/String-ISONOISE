"""Exact classifier-input parity, query isolation and rebuilding regression tests."""

from copy import deepcopy
import inspect
from random import Random

import numpy as np
import pytest

pytest.importorskip("sklearn")
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC

from string_isonoise.core import algorithm, detection_oracle, disagreement
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.evaluation import ngram_linear_svm as svm
from string_isonoise.evaluation import ngram_logistic_regression as lr
from string_isonoise.evaluation import ngram_logistic_regression_development as dev
from string_isonoise.models import Label, LabelledTest

P, F = Label.PASS, Label.FAIL


@pytest.fixture
def sample():
    ctx = Grammar2FixContext.from_input(("aaa", "aaa"), "aaa_aaa")
    T = {
        ctx.f: F,
        ("aaaa", "aaa"): F,
        ("aa", "aaa"): F,
        ("ZZ", "ZZ"): P,
        ("ZZZ", "ZZ"): P,
        ("ZZZZ", "ZZ"): P,
        ("A! \t\na", "?  Z"): P,
    }
    return T, ctx


def build(T, ctx, pair=(1, 2)):
    return lr.build_ngram_logistic_regression(T, ctx, config=lr.NgramLogisticRegressionConfig(pair))


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
def test_actual_classifier_fit_matrices_identical(sample, pair, monkeypatch):
    T, ctx = sample
    before = deepcopy(T)
    captured = {}

    def observe(cls, name):
        original = cls.fit

        def fit(self, X, y, *args, **kwargs):
            captured[name] = (X.copy(), list(y))
            return original(self, X, y, *args, **kwargs)

        monkeypatch.setattr(cls, "fit", fit)

    observe(LinearSVC, "svm")
    observe(LogisticRegression, "lr")
    left = build(T, ctx, pair)
    right = svm.build_ngram_linear_svm(T, ctx, config=svm.NgramLinearSVMConfig(pair))
    assert all(dev.compare_features(left, right, sorted(T)).values())
    assert captured["lr"][0].format == "csr"
    assert (captured["lr"][0] != captured["svm"][0]).nnz == 0
    assert captured["lr"][1] == captured["svm"][1] == [T[x].value for x in sorted(T)]
    assert captured["lr"][0].shape[0] == len(T)  # no synthetic rows
    assert (left.matrix(sorted(T)) != captured["lr"][0]).nnz == 0
    assert T == before
    assert lr.ExactCharacterCounts is svm.ExactCharacterCounts
    assert lr.length_features is svm.length_features
    assert lr.length_feature_names is svm.length_feature_names


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
def test_character_identity_raw_counts_and_lengths(sample, pair):
    T, ctx = sample
    model = build(T, ctx, pair)
    analyzer = model.vectorizer.build_analyzer()
    text = ctx.serialize(("A! \t\na", "?  Z"))
    expected = [text[i : i + n] for n in range(pair[0], pair[1] + 1) for i in range(len(text) - n + 1)]
    assert analyzer(text) == expected
    if pair[0] == 1:
        assert all(c in model.vectorizer.vocabulary_ for c in ["A", "a", "!", "?", " ", "\t", "\n", "_"])
        row = model.vectorizer.transform([text])
        assert row[0, model.vectorizer.vocabulary_[" "]] == 3
    assert model.matrix([("abc", "D")])[:, -3:].toarray().tolist() == [[3, 1, 5]]


def test_single_component_duplicate_lengths_are_preserved():
    ctx = Grammar2FixContext.from_input(("aaa",), "aaa")
    model = build({ctx.f: F, ("ZZZ",): P}, ctx)
    assert model.matrix([("a b",)])[:, -2:].toarray().tolist() == [[3, 3]]


def test_vocabulary_current_tx_only_and_prediction_does_not_fit(sample):
    T, ctx = sample
    model = build(T, ctx)
    old = dict(model.vectorizer.vocabulary_)
    model(("Ωonly", "heldout"))
    assert model.vectorizer.vocabulary_ == old and "Ω" not in old and "Ωo" not in old
    reduced = build({ctx.f: F, ("QQ", "QQ"): P}, ctx)
    assert "Z" not in reduced.vectorizer.vocabulary_ and "A!" not in reduced.vectorizer.vocabulary_


@pytest.mark.parametrize("labels", [[], [P], [F], [P, P], [F, F]])
def test_one_class_rejected_before_fitting_no_fallback(sample, labels, monkeypatch):
    _, ctx = sample
    T = {(str(i), "z"): y for i, y in enumerate(labels)}
    before = deepcopy(T)
    monkeypatch.setattr(LogisticRegression, "fit", lambda *a, **k: pytest.fail("one-class fit attempted"))
    with pytest.raises(lr.UnsupportedNgramLogisticRegressionTraining, match="REQUIRES_TWO_CLASSES"):
        build(T, ctx)
    assert T == before


def test_empty_vocabulary_unsupported():
    ctx = Grammar2FixContext.from_input(("a",), "a")
    with pytest.raises(lr.UnsupportedNgramLogisticRegressionTraining, match="NGRAM_FEATURES_UNAVAILABLE"):
        build({ctx.f: F, ("z",): P}, ctx, (3, 3))


def test_label_orientation_standard_predict_no_custom_threshold(sample, monkeypatch):
    T, ctx = sample
    model = build(T, ctx)
    assert model(ctx.f) is F and model(("ZZZ", "ZZ")) is P
    assert list(model.classifier.classes_) == ["Fail", "Pass"]
    assert all(isinstance(y, Label) for y in model.predict_many(T))
    monkeypatch.setattr(
        model.classifier, "predict_proba", lambda *a: pytest.fail("probability threshold used")
    )
    assert model.predict_many(T) == [Label(y) for y in model.classifier.predict(model.matrix(list(T)))]
    for y in Label:
        assert Label(y.value) is y


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
def test_reproducibility_config_class_order(sample, pair):
    T, ctx = sample
    models = [build(T, ctx, pair) for _ in range(3)]
    for m in models:
        assert m.vectorizer.vocabulary_ == models[0].vectorizer.vocabulary_
        assert m.fit_record["feature_dimension"] == models[0].fit_record["feature_dimension"]
        assert m.predict_many(T) == models[0].predict_many(T)
        assert np.array_equal(m.classifier.classes_, models[0].classifier.classes_)
        assert m.classifier.get_params() == lr.NgramLogisticRegressionConfig(pair).classifier_parameters()
        assert m.fit_record["ngram_range"] == pair


def test_query_guards_on_build_prediction_and_execution(sample):
    from string_isonoise.oracle import trusted_oracle
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle

    T, ctx = sample
    with dev.query_free_guard():
        model = build(T, ctx)
        assert model(ctx.f) is F
        for function, args in [
            (trusted_oracle.QuixBugsOracle.__call__, (None, ctx.f)),
            (trusted_oracle.QuixBugsOracle.run, (None, "buggy", ctx.f)),
            (trusted_oracle.QuixBugsOracle.run, (None, "golden", ctx.f)),
            (trusted_oracle._execute, ()),
            (trusted_oracle._load_function, ()),
            (CompleteOracle.__call__, (None, ctx.f)),
        ]:
            with pytest.raises(AssertionError):
                function(*args)


def test_arbitrary_temporary_boundary_and_real_algorithm2(sample):
    T, ctx = sample
    before = deepcopy(T)
    with dev.query_free_guard():
        model = build(T, ctx)
        variants = dev.tx_variants(T, ctx, model, set())
        for name, Tx, details in variants[:4]:
            assert len(set(Tx.values())) == 2
            assert build(Tx, ctx)(details.get("target", ctx.f)) in Label
            if name == "Ti-like":
                assert details["target"] not in Tx
                assert Tx[details["neighbour"]] is model(details["neighbour"])
        with pytest.raises(lr.UnsupportedNgramLogisticRegressionTraining):
            build(variants[-1][1], ctx)
        seen = []
        target = dev.general_inputs(T, ctx)[0]

        def learner(Ti, context):
            assert target not in Ti
            seen.append(dict(Ti))
            return build(Ti, context)

        score = disagreement.calculate_string_disagreement(
            LabelledTest(target, T[target]), model, T, 1, ctx, Random(dev.MUTATION_SEED), learner=learner
        )
        assert len(seen) == 1 and score in (0, 1)
    assert T == before
    for function in [algorithm.string_isonoise, disagreement.calculate_string_disagreement]:
        assert (
            inspect.signature(function).parameters["learner"].default
            is detection_oracle.build_detection_oracle
        )
    assert detection_oracle.BuildDetectionOracle is detection_oracle.build_detection_oracle


def test_metric_conventions_match_existing():
    truth = {("a",): P, ("b",): P, ("c",): F, ("d",): F}
    preds = {("a",): P, ("b",): F, ("c",): F, ("d",): F}
    m = dev.metrics(preds, truth)
    assert m["accuracy"] == 0.75 and m["pass_metrics"]["recall"] == 0.5
    assert m["fail_metrics"]["precision"] == 2 / 3 and m["fail_metrics"]["f1"] == 0.8
    assert m["confusion_matrix"]["values"] == [[1, 1], [0, 2]]
    m = dev.metrics({("a",): P}, {("a",): P})
    assert m["fail_metrics"]["recall"] is None and m["fail_metrics"]["f1"] is None


def test_config_explicit_and_frozen():
    with pytest.raises(TypeError):
        lr.NgramLogisticRegressionConfig()
    with pytest.raises(ValueError):
        lr.NgramLogisticRegressionConfig((1, 4))
    p = lr.NgramLogisticRegressionConfig((1, 1)).classifier_parameters()
    assert p["solver"] == "liblinear" and p["C"] == 1 and p["class_weight"] is None
    assert p["random_state"] == 17 and p["max_iter"] == 1000


def test_mutation_overlap_does_not_resample(sample):
    T, ctx = sample
    od = build(T, ctx)
    neighbour = dev.tx_variants(T, ctx, od, set())[3][2]["neighbour"]
    assert dev.tx_variants(T, ctx, od, {neighbour})[3][1] is None


def test_evaluator_never_trains_on_validation(tmp_path, monkeypatch, sample):
    from types import SimpleNamespace
    from string_isonoise.io import evidence_digest, write_json, write_jsonl

    T, ctx = sample
    suite = {("UNSEENΩ", "held"): P, ("aaax", "aaay"): F}
    subject = "is_valid_parenthesization"  # Small fixture, no subject execution.
    source, reference = tmp_path / "source", tmp_path / "svm"
    (source / subject).mkdir(parents=True)
    codec_rows = [
        dict(input=x, serialized=ctx.serialize(x), true_label=y, og_prediction=y) for x, y in suite.items()
    ]
    monkeypatch.setattr(
        dev, "load_frozen", lambda *args: (SimpleNamespace(T=T, context=ctx), {}, codec_rows, suite)
    )
    monkeypatch.setattr(dev, "DEVELOPMENT_RANGES", {"char-1": (1, 1)})
    model = svm.build_ngram_linear_svm(T, ctx, config=svm.NgramLinearSVMConfig((1, 1)))
    baseline = dev.build_pta_rpni_candidate(T, ctx)
    for row in codec_rows:
        row["od_prediction"] = baseline(tuple(row["input"])).value
    saved = dict(
        training=dev.metrics({x: model(x) for x in T}, T),
        held_out=dev.metrics({x: model(x) for x in suite}, suite),
        fit_record=model.fit_record,
        arbitrary_tx=[
            dict(variant=n, **details) for n, _, details in dev.tx_variants(T, ctx, model, set(suite))
        ],
        timing={},
    )
    write_json(
        reference / subject / "metrics.json",
        dict(
            provenance=dict(
                Tclean_sha256=evidence_digest(T), validation_sha256=evidence_digest(suite), source_files={}
            ),
            baseline=dev.metrics({x: baseline(x) for x in suite}, suite),
            og=dev.metrics(suite, suite),
            baseline_timing={},
            variants={"char-1": saved},
        ),
    )
    for path, data in [
        (reference / subject / "char-1/training_cases.jsonl", T),
        (reference / subject / "per_case_predictions.jsonl", suite),
    ]:
        write_jsonl(
            path, [dict(input=x, configuration="char-1", ngram_linear_svm_prediction=model(x)) for x in data]
        )
    original = dev.build_ngram_logistic_regression
    builds = []

    def checked(Tx, context, **kwargs):
        assert not set(Tx) & set(suite)
        builds.append(dict(Tx))
        return original(Tx, context, **kwargs)

    monkeypatch.setattr(dev, "build_ngram_logistic_regression", checked)
    before = deepcopy(T)
    with dev.query_free_guard():
        result = dev.evaluate_subject(source, reference, subject, tmp_path / "output")
    assert builds and T == before
    assert result["variants"]["char-1"]["integration"]["success"]
    assert result["variants"]["char-1"]["svm_outputs_match_frozen"]
    original_variants = dev.tx_variants

    def contaminated(*args):
        return [("contaminated", T | suite, {})] + original_variants(*args)[1:]

    monkeypatch.setattr(dev, "tx_variants", contaminated)
    with dev.query_free_guard(), pytest.raises(AssertionError, match="Validation data entered training"):
        dev.evaluate_subject(source, reference, subject, tmp_path / "bad-output")
