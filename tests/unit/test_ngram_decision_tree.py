"""Three-way feature parity, native one-class behavior, and query-free tree rebuilds."""

from copy import deepcopy
import inspect
from random import Random
from types import SimpleNamespace

import pytest

pytest.importorskip("sklearn")
from sklearn.tree import DecisionTreeClassifier
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression

from string_isonoise.core import algorithm, detection_oracle, disagreement
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.evaluation import ngram_linear_svm as svm, ngram_logistic_regression as lr
from string_isonoise.evaluation import ngram_decision_tree as dt
from string_isonoise.evaluation import ngram_decision_tree_development as dev
from string_isonoise.io import evidence_digest, write_json, write_jsonl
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
    return dt.build_ngram_decision_tree(T, ctx, config=dt.NgramDecisionTreeConfig(pair))


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
def test_identical_actual_fit_matrices_three_classifiers(sample, pair, monkeypatch):
    T, ctx = sample
    old = deepcopy(T)
    captured = {}

    def observe(cls):
        original = cls.fit

        def fit(self, X, y, *args, **kwargs):
            captured[cls] = (X.copy(), list(y))
            return original(self, X, y, *args, **kwargs)

        monkeypatch.setattr(cls, "fit", fit)

    for cls in (LinearSVC, LogisticRegression, DecisionTreeClassifier):
        observe(cls)
    tree = build(T, ctx, pair)
    s = svm.build_ngram_linear_svm(T, ctx, config=svm.NgramLinearSVMConfig(pair))
    logistic = lr.build_ngram_logistic_regression(T, ctx, config=lr.NgramLogisticRegressionConfig(pair))
    for other in (s, logistic):
        assert all(dev.compare_features(tree, other, sorted(T)).values())
    X, y = captured[DecisionTreeClassifier]
    assert X.format == "csr" and X.dtype.name == "float64" and X.shape[0] == len(T)
    for cls in (LinearSVC, LogisticRegression):
        assert (X != captured[cls][0]).nnz == 0 and y == captured[cls][1]
    assert y == [T[x].value for x in sorted(T)] and T == old
    assert dt.ExactCharacterCounts is svm.ExactCharacterCounts is lr.ExactCharacterCounts
    assert dt.length_features is svm.length_features is lr.length_features


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
def test_exact_characters_lengths_and_training_only_vocabulary(sample, pair):
    T, ctx = sample
    model = build(T, ctx, pair)
    text = ctx.serialize(("A! \t\na", "?  Z"))
    expected = [text[i : i + n] for n in range(pair[0], pair[1] + 1) for i in range(len(text) - n + 1)]
    assert model.vectorizer.build_analyzer()(text) == expected
    if pair[0] == 1:
        vocab = model.vectorizer.vocabulary_
        assert all(c in vocab for c in ["A", "a", "!", "?", " ", "\t", "\n", "_"])
        assert model.vectorizer.transform([text])[0, vocab[" "]] == 3
    assert model.matrix([("abc", "D")])[:, -3:].toarray().tolist() == [[3, 1, 5]]
    before = dict(model.vectorizer.vocabulary_)
    model(("Ωheld", "Ωout"))
    assert model.vectorizer.vocabulary_ == before and not any("Ω" in x for x in before)
    small = build({ctx.f: F, ("QQQ", "QQQ"): P}, ctx, pair)
    assert not any("Z" in x for x in small.vectorizer.vocabulary_)


def test_single_component_lengths():
    ctx = Grammar2FixContext.from_input(("aaa",), "aaa")
    model = build({ctx.f: F, ("ZZZ",): P}, ctx)
    assert model.matrix([("a b",)])[:, -2:].toarray().tolist() == [[3, 3]]


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
@pytest.mark.parametrize("label", [P, F])
def test_native_one_class_fit_no_fallback(sample, pair, label, monkeypatch):
    T, ctx = sample
    Tx = {x: y for x, y in T.items() if y is label}
    old = deepcopy(Tx)
    seen = []
    original = DecisionTreeClassifier.fit

    def observed(self, X, y, *args, **kwargs):
        seen.append((X.copy(), list(y)))
        return original(self, X, y, *args, **kwargs)

    monkeypatch.setattr(DecisionTreeClassifier, "fit", observed)
    model = build(Tx, ctx, pair)
    assert type(model.classifier) is DecisionTreeClassifier and len(seen) == 1
    assert seen[0][0].shape[0] == len(Tx) and set(seen[0][1]) == {label.value}
    assert model.classifier.classes_.tolist() == [label.value]
    assert model.predict_many(list(T) + [("unseen", "probe")]) == [label] * (len(T) + 1)
    assert dt.tree_complexity(model.classifier) == dict(
        tree_depth=0, node_count=1, leaf_count=1, split_feature_count=0
    )
    assert model.fit_record["one_class_behavior"] == "NATIVE_CLASSIFIER_BEHAVIOUR"
    assert Tx == old and not dt.feature_importance(model)["nonzero"]


def test_empty_or_empty_vocabulary_explicit():
    ctx = Grammar2FixContext.from_input(("a",), "a")
    with pytest.raises(dt.UnsupportedNgramDecisionTreeTraining, match="EMPTY_TRAINING_SET"):
        build({}, ctx)
    with pytest.raises(dt.UnsupportedNgramDecisionTreeTraining, match="NGRAM_FEATURES_UNAVAILABLE"):
        build({("a",): F}, ctx, (3, 3))


@pytest.mark.parametrize("pair", svm.DEVELOPMENT_RANGES.values())
def test_replay_predictions_tree_metadata_and_fingerprint(sample, pair):
    T, ctx = sample
    models = [build(T, ctx, pair) for _ in range(3)]
    for m in models:
        assert all(dev.compare_features(m, models[0], sorted(T)).values())
        assert m.predict_many(T) == models[0].predict_many(T)
        assert dt.tree_complexity(m.classifier) == dt.tree_complexity(models[0].classifier)
        assert dt.tree_fingerprint(m.classifier) == dt.tree_fingerprint(models[0].classifier)
        assert m.classifier.get_params() == dt.NgramDecisionTreeConfig(pair).classifier_parameters()
        assert m.fit_record["class_order"] == models[0].fit_record["class_order"]


def test_labels_mapping_and_importance(sample):
    T, ctx = sample
    model = build(T, ctx)
    assert model(ctx.f) is F and model(("ZZZ", "ZZ")) is P
    assert model.classifier.classes_.tolist() == ["Fail", "Pass"]
    assert all(isinstance(p, Label) for p in model.predict_many(T))
    assert model.predict_many(T) == [Label(p) for p in model.classifier.predict(model.matrix(list(T)))]
    for y in Label:
        assert Label(y.value) is y
    info = dt.feature_importance(model)
    assert sum(r["importance"] for r in info["nonzero"]) == pytest.approx(1)
    assert [r["name"] for r in info["length_features"]] == svm.length_feature_names(ctx)
    assert len(info["top_ngram_features"]) <= 10 and info["diagnostic_only"]


def test_query_guards(sample):
    from string_isonoise.oracle import trusted_oracle
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle

    T, ctx = sample
    with dev.query_free_guard():
        assert build(T, ctx)(ctx.f) is F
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


def test_tx_ti_and_algorithm2_preserve_inputs_defaults(sample):
    T, ctx = sample
    before = deepcopy(T)
    with dev.query_free_guard():
        od = build(T, ctx)
        for name, Tx, details in dev.tx_variants(T, ctx, od, set()):
            model = build(Tx, ctx)
            assert model(details.get("target", ctx.f)) in Label
            if name == "Ti-like":
                assert details["target"] not in Tx and Tx[details["neighbour"]] is od(details["neighbour"])
        target = dev.general_inputs(T, ctx)[0]
        seen = []

        def learner(Ti, context):
            assert target not in Ti
            seen.append(dict(Ti))
            return build(Ti, context)

        score = disagreement.calculate_string_disagreement(
            LabelledTest(target, T[target]), od, T, 1, ctx, Random(dev.MUTATION_SEED), learner=learner
        )
        assert len(seen) == 1 and score in (0, 1)
    assert T == before
    for fun in (algorithm.string_isonoise, disagreement.calculate_string_disagreement):
        assert inspect.signature(fun).parameters["learner"].default is detection_oracle.build_detection_oracle
    assert detection_oracle.BuildDetectionOracle is detection_oracle.build_detection_oracle


def test_metrics_and_fixed_config():
    truth = {("a",): P, ("b",): P, ("c",): F, ("d",): F}
    pred = {("a",): P, ("b",): F, ("c",): F, ("d",): F}
    m = dev.metrics(pred, truth)
    assert (
        m["accuracy"] == 0.75
        and m["fail_metrics"]["f1"] == 0.8
        and m["confusion_matrix"]["values"] == [[1, 1], [0, 2]]
    )
    assert dev.metrics({("a",): P}, {("a",): P})["fail_metrics"]["recall"] is None
    with pytest.raises(TypeError):
        dt.NgramDecisionTreeConfig()
    with pytest.raises(ValueError):
        dt.NgramDecisionTreeConfig((1, 4))
    expected = DecisionTreeClassifier(random_state=17).get_params()
    assert dt.NgramDecisionTreeConfig((1, 1)).classifier_parameters() == expected


def test_evaluator_reference_replay_and_no_validation_training(tmp_path, monkeypatch, sample):
    T, ctx = sample
    suite = {("ΩUNSEEN", "held"): P, ("aaax", "aaay"): F}
    source = tmp_path / "source"
    sroot = tmp_path / "svm"
    lroot = tmp_path / "logistic"
    subject = "is_valid_parenthesization"
    (source / subject).mkdir(parents=True)
    baseline = dev.build_pta_rpni_candidate(T, ctx)
    rows = [
        dict(
            input=x,
            serialized=ctx.serialize(x),
            true_label=y,
            og_prediction=y,
            od_prediction=baseline(x).value,
        )
        for x, y in suite.items()
    ]
    monkeypatch.setattr(dev, "load_frozen", lambda *a: (SimpleNamespace(T=T, context=ctx), {}, rows, suite))
    monkeypatch.setattr(dev, "DEVELOPMENT_RANGES", {"char-1": (1, 1)})
    for root, model, key in [
        (
            sroot,
            svm.build_ngram_linear_svm(T, ctx, config=svm.NgramLinearSVMConfig((1, 1))),
            "ngram_linear_svm_prediction",
        ),
        (
            lroot,
            lr.build_ngram_logistic_regression(T, ctx, config=lr.NgramLogisticRegressionConfig((1, 1))),
            "ngram_logistic_regression_prediction",
        ),
    ]:
        saved = dict(
            training=dev.metrics({x: model(x) for x in T}, T),
            held_out=dev.metrics({x: model(x) for x in suite}, suite),
            fit_record=model.fit_record,
            arbitrary_tx=[dict(variant=n, **d) for n, _, d in dev.tx_variants(T, ctx, model, set(suite))],
            timing={},
        )
        write_json(
            root / subject / "metrics.json",
            dict(
                provenance=dict(
                    Tclean_sha256=evidence_digest(T),
                    validation_sha256=evidence_digest(suite),
                    source_files={},
                ),
                baseline=dev.metrics({x: baseline(x) for x in suite}, suite),
                og=dev.metrics(suite, suite),
                baseline_timing={},
                variants={"char-1": saved},
            ),
        )
        for path, data in [
            (root / subject / "char-1/training_cases.jsonl", T),
            (root / subject / "per_case_predictions.jsonl", suite),
        ]:
            write_jsonl(path, [dict(input=x, configuration="char-1", **{key: model(x)}) for x in data])
    original = dev.build_ngram_decision_tree
    builds = []

    def checked(Tx, context, **kwargs):
        assert not set(Tx) & set(suite)
        builds.append(dict(Tx))
        return original(Tx, context, **kwargs)

    monkeypatch.setattr(dev, "build_ngram_decision_tree", checked)
    before = deepcopy(T)
    with dev.query_free_guard():
        result = dev.evaluate_subject(source, sroot, lroot, subject, tmp_path / "output")
    r = result["variants"]["char-1"]
    assert builds and T == before and r["svm_outputs_match_frozen"] and r["logistic_outputs_match_frozen"]
    assert r["integration"]["success"] and all(x["construction_success"] for x in r["arbitrary_tx"])
    original_variants = dev.tx_variants
    monkeypatch.setattr(
        dev, "tx_variants", lambda *a: [("contaminated", T | suite, {})] + original_variants(*a)[1:]
    )
    with dev.query_free_guard(), pytest.raises(AssertionError, match="Validation data entered tree training"):
        dev.evaluate_subject(source, sroot, lroot, subject, tmp_path / "bad")
