"""ngram_linear_svm representation, isolation, Tx and development evaluator regression checks."""
from copy import deepcopy
from functools import partial
import inspect
from pathlib import Path
from random import Random
from types import SimpleNamespace

import pytest
pytest.importorskip("sklearn")

from string_isonoise import GRAMMAR2FIX_COMMIT
from string_isonoise.core import algorithm, detection_oracle, disagreement
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.evaluation import ngram_linear_svm_development as dev, bg_candidate as frozen
from string_isonoise.evaluation.ngram_linear_svm import (
    NgramLinearSVMConfig, DEVELOPMENT_RANGES, ExactCharacterCounts, UnsupportedNgramLinearSVMTraining, build_ngram_linear_svm,
)
from string_isonoise.io import evidence_digest, read_jsonl, write_json, write_jsonl
from string_isonoise.models import Label, LabelledTest

P, F = Label.PASS, Label.FAIL


@pytest.fixture
def sample():
    ctx = Grammar2FixContext.from_input(("aaa", "aaa"), "aaa_aaa")
    T = {ctx.f: F, ("aaaa", "aaa"): F, ("aa", "aaa"): F,
         ("ZZ", "ZZ"): P, ("ZZZ", "ZZ"): P, ("ZZZZ", "ZZ"): P}
    return T, ctx


def build(T, ctx, pair=(1, 2)):
    return build_ngram_linear_svm(T, ctx, config=NgramLinearSVMConfig(pair))


@pytest.mark.parametrize("pair", DEVELOPMENT_RANGES.values())
def test_exact_character_counts(pair):
    s = "Aa_!  \t\nB"
    vector = ExactCharacterCounts(analyzer="char", lowercase=False, ngram_range=pair, binary=False)
    matrix = vector.fit_transform([s])
    expected = {}
    for n in range(pair[0], pair[1] + 1):
        for i in range(len(s) - n + 1):
            gram = s[i:i+n]
            expected[gram] = expected.get(gram, 0) + 1
    actual = {g: matrix[0, col] for g, col in vector.vocabulary_.items()}
    assert actual == expected
    if pair[0] == 1:
        assert actual["A"] == actual["a"] == 1 and actual[" "] == 2


def test_training_only_vocabulary_and_prediction_immutability(sample):
    T, ctx = sample
    model = build(T, ctx)
    before = dict(model.vectorizer.vocabulary_)
    assert all(g in before for g in ("a", "Z", "_"))
    model(("UNSEENΩ", "xyz"))
    assert model.vectorizer.vocabulary_ == before
    assert "Ω" not in before and "UN" not in before
    reduced = build({ctx.f: F, ("QQ", "QQ"): P}, ctx)
    assert "Z" not in reduced.vectorizer.vocabulary_  # removed Tx data cannot survive


def test_lengths_and_sparse_dimensions(sample):
    T, ctx = sample
    model = build(T, ctx)
    matrix = model.matrix([("abc", "D")])
    assert matrix.format == "csr"
    assert matrix[:, -3:].toarray().tolist() == [[3, 1, 5]]
    assert model.fit_record["feature_dimension"] == len(model.vectorizer.vocabulary_) + 3
    assert model.fit_record["length_features"] == ["component_1_length", "component_2_length", "serialized_length"]
    single = Grammar2FixContext.from_input(("aaa",), "aaa")
    model = build({("aaa",): F, ("ZZZ",): P}, single)
    assert model.matrix([("a b",)])[:, -2:].toarray().tolist() == [[3, 3]]


def test_class_roundtrip_cannot_reverse_and_returns_labels(sample):
    T, ctx = sample
    model = build(T, ctx)
    assert set(model.classifier.classes_) == {"Pass", "Fail"}
    for label in Label:
        assert Label(label.value) is label
    assert model(ctx.f) is F and model(("ZZZ", "ZZ")) is P
    assert all(isinstance(model(x), Label) for x in T)
    assert model.fit_record["class_mapping"] == {"Pass": "Pass", "Fail": "Fail"}


@pytest.mark.parametrize("labels", [[], [P], [F], [P, P], [F, F]])
def test_one_class_no_synthetic_fallback(labels, sample):
    _, ctx = sample
    T = {(str(i), "a"): y for i, y in enumerate(labels)}
    with pytest.raises(UnsupportedNgramLinearSVMTraining, match="NGRAM_LINEAR_SVM_REQUIRES_TWO_CLASSES"):
        build(T, ctx)
    assert len(T) == len(labels)


def test_empty_vocabulary_is_explicit():
    ctx = Grammar2FixContext.from_input(("a",), "a")
    with pytest.raises(UnsupportedNgramLinearSVMTraining, match="NGRAM_LINEAR_SVM_NGRAM_FEATURES_UNAVAILABLE"):
        build({("a",): F, ("b",): P}, ctx, (3, 3))


@pytest.mark.parametrize("pair", DEVELOPMENT_RANGES.values())
def test_same_config_reproducible_and_input_unchanged(sample, pair):
    T, ctx = sample
    before = deepcopy(T)
    models = [build(T, ctx, pair) for _ in range(3)]
    assert T == before
    assert all(m.vectorizer.vocabulary_ == models[0].vectorizer.vocabulary_ for m in models)
    assert all(m.fit_record["feature_dimension"] == models[0].fit_record["feature_dimension"] for m in models)
    assert all(m.predict_many(list(T) + [("held", "out")]) == models[0].predict_many(list(T) + [("held", "out")])
               for m in models)
    assert models[0].fit_record["ngram_range"] == pair
    assert models[0].fit_record["classifier_parameters"]["random_state"] == 17


def test_query_free_and_guard_is_effective(sample):
    from string_isonoise.oracle.trusted_oracle import QuixBugsOracle, _execute
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    T, ctx = sample
    with dev.query_free_guard():
        model = build(T, ctx)
        assert model(ctx.f) in Label
        for function, args in [(QuixBugsOracle.__call__, (None, ctx.f)),
                               (QuixBugsOracle.run, (None, "buggy", ctx.f)),
                               (QuixBugsOracle.run, (None, "golden", ctx.f)),
                               (CompleteOracle.__call__, (None, ctx.f))]:
            with pytest.raises(AssertionError):
                function(*args)
        from string_isonoise.oracle import trusted_oracle
        assert trusted_oracle._execute is not _execute
        with pytest.raises(AssertionError):
            trusted_oracle._execute()


def test_arbitrary_temporary_and_one_class_boundary(sample):
    T, ctx = sample
    old = dict(T)
    with dev.query_free_guard():
        od = build(T, ctx)
        variants = dev.tx_variants(T, ctx, od, set())
        for name, Tx, details in variants[:4]:
            if len(set(Tx.values())) < 2:
                with pytest.raises(UnsupportedNgramLinearSVMTraining):
                    build(Tx, ctx)
                continue
            model = build(Tx, ctx)
            assert model(details.get("target", ctx.f)) in Label
            if name == "Ti-like":
                assert details["target"] not in Tx
                assert Tx[details["neighbour"]] is od(details["neighbour"])
                assert details["neighbour"] not in T
        assert set(variants[-1][1].values()) == {F}
        assert ctx.f in variants[-1][1]
        with pytest.raises(UnsupportedNgramLinearSVMTraining):
            build(variants[-1][1], ctx)
    assert T == old


def test_real_disagreement_learner_injection(sample):
    T, ctx = sample
    learner = partial(build_ngram_linear_svm, config=NgramLinearSVMConfig((1, 3)))
    target = sorted(set(T) - {ctx.f})[0]
    seen = []
    def injected(Ti, context):
        assert target not in Ti
        seen.append(Ti)
        return learner(Ti, context)
    with dev.query_free_guard():
        count = disagreement.calculate_string_disagreement(
            LabelledTest(target, T[target]), learner(T, ctx), T, 1, ctx, Random(dev.MUTATION_SEED), learner=injected)
    assert len(seen) == 1 and count in (0, 1)
    assert inspect.signature(algorithm.string_isonoise).parameters["learner"].default is detection_oracle.build_detection_oracle
    assert inspect.signature(disagreement.calculate_string_disagreement).parameters["learner"].default is detection_oracle.build_detection_oracle
    assert detection_oracle.BuildDetectionOracle is detection_oracle.build_detection_oracle
    assert "ngram_linear_svm" not in Path(detection_oracle.__file__).read_text().lower()


def test_metrics_small_expected_and_absent_fail_na():
    truth = {("a",): P, ("b",): P, ("c",): F, ("d",): F}
    prediction = {("a",): P, ("b",): F, ("c",): F, ("d",): F}
    m = dev.metrics(prediction, truth)
    assert m["accuracy"] == 0.75
    assert m["fail_metrics"]["precision"] == 2/3 and m["fail_metrics"]["recall"] == 1
    assert m["fail_metrics"]["f1"] == 0.8
    assert m["pass_metrics"]["precision"] == 1 and m["pass_metrics"]["recall"] == 0.5
    assert m["confusion_matrix"]["values"] == [[1, 1], [0, 2]]
    assert not m["one_class_prediction_collapse"]
    m = dev.metrics({("a",): P}, {("a",): P})
    assert all(m["fail_metrics"][key] is None for key in ("precision", "recall", "f1"))


def test_configuration_mandatory_fixed_and_recorded(sample):
    with pytest.raises(TypeError):
        NgramLinearSVMConfig()
    with pytest.raises(ValueError):
        NgramLinearSVMConfig((1, 4))
    T, ctx = sample
    model = build(T, ctx)
    assert model.fit_record["ngram_range"] == (1, 2)
    assert model.classifier.get_params() == NgramLinearSVMConfig((1, 2)).classifier_parameters()


def test_overlap_neighbour_is_not_resampled(sample):
    T, ctx = sample
    od = build(T, ctx)
    variants = dev.tx_variants(T, ctx, od, set())
    neighbour = variants[3][2]["neighbour"]
    blocked = dev.tx_variants(T, ctx, od, {neighbour})[3]
    assert blocked[1] is None and "overlaps" in blocked[2]["error"]


def test_evaluator_never_trains_on_validation(tmp_path, monkeypatch, sample):
    T, ctx = sample
    suite = {("qqq", "xxx"): P, ("aaax", "aaay"): F}
    subject = "is_valid_parenthesization"  # loader fixture only; no real subject execution
    source = tmp_path / "source"
    folder = source / subject
    baseline = dev.build_pta_rpni_candidate(T, ctx)
    saved = dict(subject=subject, grammar2fix_commit=GRAMMAR2FIX_COMMIT, run={"outcome": "completed"},
                 context={"f": ctx.f, "fmin": ctx.fmin}, provenance={"evidence_sha256": evidence_digest(T)},
                 training=dev.prediction_statistics(baseline, T)[0],
                 od_held_out=dev.prediction_statistics(baseline, suite)[0],
                 og_held_out=dev.prediction_statistics(suite.__getitem__, suite)[0],
                 validation={"held_out_size": 2, "true_pass": 1, "true_fail": 1})
    write_json(folder / "diagnostic.json", saved)
    write_jsonl(folder / "cases.jsonl", [dict(input=x, serialized=ctx.serialize(x), true_label=y,
                od_prediction=baseline(x), og_prediction=y, od_correct=baseline(x) is y, og_correct=True)
                for x, y in suite.items()])
    monkeypatch.setattr(frozen, "load_evidence", lambda path: SimpleNamespace(T=T, context=ctx, metadata={"subject": subject}))
    monkeypatch.setattr(dev, "DEVELOPMENT_RANGES", {"char-1": (1, 1)})
    actual = dev.build_ngram_linear_svm
    builds = []
    def safe(Tx, context, **kwargs):
        assert not set(Tx) & set(suite)
        builds.append(dict(Tx))
        return actual(Tx, context, **kwargs)
    monkeypatch.setattr(dev, "build_ngram_linear_svm", safe)
    before = deepcopy(T)
    with dev.query_free_guard():
        report = dev.evaluate_subject(source, subject, tmp_path / "output", {"repository_commit": "test", "python": "test"})
    assert builds and T == before
    assert report["variants"]["char-1"]["integration"]["success"]
    assert len(read_jsonl(tmp_path / "output/per_case_predictions.jsonl")) == len(suite)
    # Reusing the frozen loader also refuses contamination in saved artifacts.
    rows = read_jsonl(folder / "cases.jsonl")
    rows[0]["input"] = list(ctx.f)
    write_jsonl(folder / "cases.jsonl", rows)
    with pytest.raises(AssertionError, match="overlap"):
        dev.load_frozen(source, subject)
