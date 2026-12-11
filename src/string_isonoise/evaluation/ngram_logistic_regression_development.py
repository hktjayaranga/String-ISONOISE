"""Frozen-data classifier comparison; imports unchanged SVM diagnostic helpers."""

from pathlib import Path
from random import Random
import platform
import subprocess
import time

import numpy as np
import scipy
import sklearn

from .pta_rpni_candidate import build_pta_rpni_candidate
from ..core.disagreement import calculate_string_disagreement
from ..core.trusted_set import general_inputs
from ..grammar2fix.dfa_adapter import verify_upstream
from ..io import evidence_digest, json_value, read_json, read_jsonl, write_json, write_jsonl
from ..models import Label, LabelledTest
from .ngram_linear_svm import DEVELOPMENT_RANGES, NgramLinearSVMConfig, build_ngram_linear_svm
from .ngram_linear_svm_development import (
    SUBJECTS,
    REPETITIONS,
    MUTATION_SEED,
    duration_summary,
    load_frozen,
    metrics,
    query_free_guard,
    sha,
    tx_variants,
)
from .ngram_logistic_regression import (
    NgramLogisticRegressionConfig,
    UnsupportedNgramLogisticRegressionTraining,
    build_ngram_logistic_regression,
)

TIMING_KEYS = (
    "vectorizer_fit_transform_seconds",
    "feature_assembly_seconds",
    "classifier_training_seconds",
    "total_build_seconds",
    "prediction_seconds",
)
SIZE_KEYS = (
    "training_examples",
    "vocabulary_size",
    "number_length_features",
    "length_features",
    "feature_dimension",
    "sparse_shape",
    "sparse_nnz",
    "ngram_nnz",
)


def compare_features(logistic, svm, inputs):
    left, right = logistic.matrix(inputs), svm.matrix(inputs)
    return dict(
        vocabulary_equal=logistic.vectorizer.vocabulary_ == svm.vectorizer.vocabulary_,
        dimension_equal=left.shape == right.shape,
        matrix_equal=left.shape == right.shape and (left != right).nnz == 0,
        structure_equal=all(logistic.fit_record[k] == svm.fit_record[k] for k in SIZE_KEYS),
    )


def evaluate_subject(source, svm_source, subject, output):
    evidence, saved, rows, suite = load_frozen(source, subject)
    T, ctx = evidence.T, evidence.context
    before = evidence_digest(T)
    reference = read_json(svm_source / subject / "metrics.json")
    assert reference["provenance"]["Tclean_sha256"] == before
    assert reference["provenance"]["validation_sha256"] == evidence_digest(suite)
    source_files = {str(p): sha(p) for p in (source / subject).rglob("*") if p.is_file()}
    assert source_files == reference["provenance"]["source_files"]
    provenance = dict(
        subject=subject,
        Tclean_sha256=before,
        validation_sha256=evidence_digest(suite),
        source_files=source_files,
        context=dict(f=ctx.f, fmin=ctx.fmin),
        svm_metrics_file=str(svm_source / subject / "metrics.json"),
        svm_metrics_sha256=sha(svm_source / subject / "metrics.json"),
        configuration_file=str(output.parent / "configuration.json"),
    )
    write_json(output / "data_identity.json", provenance)
    baseline = build_pta_rpni_candidate(T, ctx)
    old = {x: baseline(x) for x in suite}
    og = {tuple(r["input"]): Label(r["og_prediction"]) for r in rows}
    assert all(old[tuple(r["input"])].value == r["od_prediction"] for r in rows)
    assert metrics(old, suite) == reference["baseline"]
    assert metrics(og, suite) == reference["og"]
    known_file = source.parent / "step5-step6-lcs-diagnosis-verified" / subject / "false_pass_traces.jsonl"
    known = read_jsonl(known_file) if subject in SUBJECTS[:2] else []
    if subject in SUBJECTS[:2]:
        assert {tuple(r["input"]) for r in known} == {
            x for x in suite if suite[x] is Label.FAIL and old[x] is Label.PASS
        }
    result = dict(
        subject=subject,
        provenance=provenance,
        baseline=reference["baseline"],
        og=reference["og"],
        historical_baseline_timing=reference["baseline_timing"],
        variants={},
    )
    all_cases, all_known, all_fits, all_tx, all_replay, comparisons = [], [], [], [], [], []
    inputs = sorted(T) + sorted(suite)
    for name, pair in DEVELOPMENT_RANGES.items():
        print(f"{subject}: {name}", flush=True)
        config = NgramLogisticRegressionConfig(pair)
        svm_saved = reference["variants"][name]
        svm = build_ngram_linear_svm(T, ctx, config=NgramLinearSVMConfig(pair))
        svm_train = dict(zip(sorted(T), svm.predict_many(sorted(T))))
        svm_held = dict(zip(sorted(suite), svm.predict_many(sorted(suite))))
        assert metrics(svm_train, T) == svm_saved["training"], "SVM training regression; stop"
        assert metrics(svm_held, suite) == svm_saved["held_out"], "SVM held-out regression; stop"
        for split, preds in [
            (svm_source / subject / name / "training_cases.jsonl", svm_train),
            (svm_source / subject / "per_case_predictions.jsonl", svm_held),
        ]:
            for r in read_jsonl(split):
                if r["configuration"] == name:
                    assert preds[tuple(r["input"])].value == r["ngram_linear_svm_prediction"]
        identity = dict(
            subject=subject,
            configuration=name,
            ngram_range=pair,
            configuration_file=str(output.parent / "configuration.json"),
            provenance_file=str(output / "data_identity.json"),
        )

        def fit(Tx, context, state):
            assert not set(Tx) & set(suite), "Validation data entered training"
            fingerprint = evidence_digest(Tx)
            try:
                model = build_ngram_logistic_regression(Tx, context, config=config)
            except Exception as exc:
                all_fits.append(
                    dict(
                        identity,
                        state=state,
                        success=False,
                        training_examples=len(Tx),
                        exception_type=type(exc).__name__,
                        error=str(exc),
                    )
                )
                if not isinstance(exc, UnsupportedNgramLogisticRegressionTraining):
                    write_json(output / "fitting_failure.json", all_fits)
                raise
            assert evidence_digest(Tx) == fingerprint
            all_fits.append(dict(identity, state=state, success=True, **model.fit_record))
            return model

        model = fit(T, ctx, "primary-warmup")
        feature_identity = compare_features(model, svm, sorted(T))
        assert all(feature_identity.values()), "Classifier comparison has different feature matrices"
        for k in SIZE_KEYS:
            assert json_value(model.fit_record[k]) == svm_saved["fit_record"][k]
        train = dict(zip(sorted(T), model.predict_many(sorted(T))))
        held = dict(zip(sorted(suite), model.predict_many(sorted(suite))))
        training_metrics, held_metrics = metrics(train, T), metrics(held, suite)
        cases = [
            dict(
                identity,
                input=x,
                serialized=ctx.serialize(x),
                true_label=y,
                baseline_prediction=old[x],
                ngram_linear_svm_prediction=svm_held[x],
                ngram_logistic_regression_prediction=held[x],
                OG_prediction=og[x],
                baseline_correctness=old[x] is y,
                ngram_linear_svm_correctness=svm_held[x] is y,
                ngram_logistic_regression_correctness=held[x] is y,
                baseline_change="unchanged" if old[x] is held[x] else f"{old[x].value} -> {held[x].value}",
                svm_change="unchanged"
                if svm_held[x] is held[x]
                else f"{svm_held[x].value} -> {held[x].value}",
            )
            for x, y in sorted(suite.items())
        ]
        all_cases.extend(cases)
        fixes = []
        for r in known:
            x = tuple(r["input"])
            assert r["true_label"] == suite[x].value == "Fail"
            case = next(c for c in cases if c["input"] == x)
            fixes.append(
                dict(
                    case,
                    outcome="fixed_by_ngram_logistic_regression"
                    if held[x] is Label.FAIL
                    else "still_false_pass",
                    saved_trace_file=str(known_file),
                    saved_trace_sha256=sha(known_file),
                )
            )
        all_known.extend(fixes)
        training_cases = [
            dict(
                identity,
                input=x,
                serialized=ctx.serialize(x),
                true_label=y,
                ngram_linear_svm_prediction=svm_train[x],
                ngram_logistic_regression_prediction=train[x],
                correct=train[x] is y,
            )
            for x, y in sorted(T.items())
        ]
        write_jsonl(output / name / "training_cases.jsonl", training_cases)
        write_jsonl(
            output / name / "training_misclassified.jsonl", [r for r in training_cases if not r["correct"]]
        )
        expected = model.predict_many(inputs)
        replay, times = [], []
        for i in range(REPETITIONS):
            again = fit(T, ctx, f"measured-rebuild-{i + 1}")
            start = time.perf_counter()
            predictions = again.predict_many(inputs)
            prediction_seconds = time.perf_counter() - start
            replay.append(
                dict(
                    vocabulary_equal=again.vectorizer.vocabulary_ == model.vectorizer.vocabulary_,
                    feature_dimension_equal=again.fit_record["feature_dimension"]
                    == model.fit_record["feature_dimension"],
                    predictions_equal=predictions == expected,
                    class_order_equal=again.classifier.classes_.tolist()
                    == model.classifier.classes_.tolist(),
                    parameters_equal=again.classifier.get_params() == model.classifier.get_params(),
                    predictions=predictions,
                )
            )
            times.append(dict(again.fit_record, prediction_seconds=prediction_seconds))
        reproducible = all(all(r[k] for k in r if k.endswith("_equal")) for r in replay)
        reproducibility = "SEEDED_REPRODUCIBLE" if reproducible else "NONDETERMINISTIC"
        all_replay.append(
            dict(
                identity,
                classification=reproducibility,
                repetitions=replay,
                vocabulary=model.vectorizer.vocabulary_,
                class_order=model.classifier.classes_.tolist(),
            )
        )
        timing = dict(
            repetitions=REPETITIONS,
            warmup=1,
            prediction_examples=len(inputs),
            **{k: duration_summary([r[k] for r in times]) for k in TIMING_KEYS},
        )
        variants = []
        for index, (variant, Tx, details) in enumerate(tx_variants(T, ctx, model, set(suite))):
            # Reuse exact SVM helper with LR OD, changing descriptive metadata only.
            if "label_source" in details:
                details = dict(
                    details, label_source="ngram_logistic_regression OD built only from full Tclean"
                )
            previous = svm_saved["arbitrary_tx"][index]
            for field in ("removed", "target", "neighbour", "mutation_seed"):
                if field in details:
                    assert json_value(details[field]) == previous[field], "Tx/mutation protocol changed"
            row = dict(identity, variant=variant, **details, query_free=True)
            if Tx is None:
                row.update(construction_success=False, prediction_callable=False)
            else:
                row.update(
                    training_examples=len(Tx),
                    true_pass=sum(y is Label.PASS for y in Tx.values()),
                    true_fail=sum(y is Label.FAIL for y in Tx.values()),
                    one_class=len(set(Tx.values())) < 2,
                    Tx_sha256=evidence_digest(Tx),
                )
                try:
                    rebuilt = fit(Tx, ctx, variant)
                    probe = details.get("target", ctx.f)
                    row.update(
                        construction_success=True,
                        prediction_callable=True,
                        prediction=rebuilt(probe),
                        probe=probe,
                        **{k: rebuilt.fit_record[k] for k in SIZE_KEYS},
                        fit_record=rebuilt.fit_record,
                    )
                except UnsupportedNgramLogisticRegressionTraining as exc:
                    row.update(
                        construction_success=False,
                        prediction_callable=False,
                        vocabulary_size=None,
                        feature_dimension=None,
                        exception_type=type(exc).__name__,
                        error=str(exc),
                    )
            variants.append(row)
        all_tx.extend(variants)
        target = general_inputs(T, ctx)[0]
        injected_calls = []

        def injected(Ti, context):
            assert target not in Ti
            rebuilt = fit(Ti, context, "algorithm2-temporary")
            injected_calls.append(
                dict(
                    training_examples=len(Ti),
                    target_absent=True,
                    Tx_sha256=evidence_digest(Ti),
                    prediction=rebuilt(target),
                )
            )
            return rebuilt

        try:
            score = calculate_string_disagreement(
                LabelledTest(target, T[target]), model, T, 1, ctx, Random(MUTATION_SEED), learner=injected
            )
            integration = dict(success=True, N=1, calls=injected_calls, structural_disagreement_count=score)
        except UnsupportedNgramLogisticRegressionTraining as exc:
            integration = dict(success=False, N=1, error=str(exc), calls=injected_calls)
        record = dict(
            identity,
            training=training_metrics,
            held_out=held_metrics,
            fit_record=model.fit_record,
            feature_identity=feature_identity,
            svm_outputs_match_frozen=True,
            known_false_pass_fixed=sum(r["outcome"] == "fixed_by_ngram_logistic_regression" for r in fixes),
            known_false_pass_total=len(fixes),
            reproducibility=reproducibility,
            timing=timing,
            arbitrary_tx=variants,
            integration=integration,
        )
        result["variants"][name] = record
        comparisons.append(dict(identity, ngram_linear_svm=svm_saved, ngram_logistic_regression=record))
        write_json(output / name / "metrics.json", record)
    assert evidence_digest(T) == before
    write_json(output / "metrics.json", result)
    write_jsonl(output / "per_case_predictions.jsonl", all_cases)
    write_jsonl(output / "known_false_pass_results.jsonl", all_known)
    artifacts = dict(
        training_metrics={n: v["training"] for n, v in result["variants"].items()},
        held_out_metrics={n: v["held_out"] for n, v in result["variants"].items()},
        arbitrary_tx_results=all_tx,
        temporary_ti_results=[r for r in all_tx if r["variant"] == "Ti-like"],
        one_class_boundary_results=[r for r in all_tx if r["variant"].startswith("TN-boundary")],
        reproducibility=all_replay,
        all_fit_records=all_fits,
        warnings=[r for r in all_fits if not r["success"] or r.get("warnings")],
        feature_size=[
            {k: r[k] for k in ("subject", "configuration", "state", *SIZE_KEYS)}
            for r in all_fits
            if r["success"]
        ],
        timing={
            n: dict(
                logistic_regression=v["timing"],
                linear_svm=reference["variants"][n]["timing"],
                pta_rpni=reference["baseline_timing"],
                historical_comparators=True,
            )
            for n, v in result["variants"].items()
        },
        direct_comparison=comparisons,
    )
    for name, value in artifacts.items():
        write_json(output / f"{name}.json", value)
    return result


def run_development(source, svm_source, output):
    source, svm_source, output = (p.resolve() for p in (source, svm_source, output))
    for frozen in (source, svm_source):
        if output == frozen or output in frozen.parents or frozen in output.parents:
            raise ValueError("Output must be separate from frozen artifacts")
    if (output / "summary.json").exists():
        raise ValueError("Refusing to overwrite existing results")
    for file, expected in read_json(svm_source / "artifact_index.json")["files"].items():
        assert sha(svm_source / file) == expected, f"SVM frozen artifact changed: {file}"
    svm_config = read_json(svm_source / "configuration.json")
    assert sklearn.__version__ == svm_config["sklearn"]
    assert svm_config["repetitions"] == REPETITIONS and svm_config["warmup"] == 1
    config = dict(
        repository_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        python=platform.python_version(),
        sklearn=sklearn.__version__,
        scipy=scipy.__version__,
        numpy=np.__version__,
        platform=platform.platform(),
        seed=17,
        repetitions=REPETITIONS,
        warmup=1,
        classifier_class="sklearn.linear_model.LogisticRegression",
        classifier_parameters=NgramLogisticRegressionConfig((1, 1)).classifier_parameters(),
        ngram_ranges=DEVELOPMENT_RANGES,
        scaling="raw counts and lengths; none",
        source=str(source),
        svm_source=str(svm_source),
        svm_configuration_sha256=sha(svm_source / "configuration.json"),
        feature_definition="Imported exact SVM character counts and component/serialized length functions",
        prediction="standard LogisticRegression.predict; no custom threshold",
        protocol_sha256=sha("docs/NGRAM_LOGISTIC_REGRESSION_DEVELOPMENT_PROTOCOL.md"),
        source_hashes={
            str(p): sha(p)
            for p in [
                Path(__file__),
                Path(__file__).with_name("ngram_logistic_regression.py"),
                Path(__file__).with_name("ngram_linear_svm.py"),
                Path(__file__).with_name("ngram_linear_svm_development.py"),
            ]
        },
        engineering_choices_not_source_prescribed=True,
        final_range_selected=None,
    )
    write_json(output / "configuration.json", config)
    verify_upstream()
    results = {}
    with query_free_guard():
        for subject in SUBJECTS:
            if subject == "levenshtein" and not (source / subject / "baseline/evidence.jsonl").exists():
                diagnostic = read_json(source / subject / "diagnostic.json")
                assert diagnostic["run"]["outcome"] == "timeout"
                results[subject] = dict(status="BLOCKED_EXISTING_BASELINE_TIMEOUT", diagnostic=diagnostic)
            else:
                results[subject] = evaluate_subject(source, svm_source, subject, output / subject)
    summary = dict(
        candidate="ngram_logistic_regression",
        implementation_complete=True,
        evaluation_complete=True,
        query_free=True,
        classification="REQUIRES_METHODOLOGY_DECISION",
        classification_reasons=[
            "Final n-gram selection remains unfrozen",
            "One-class policy remains unresolved",
        ],
        final_ngram_range_not_frozen=True,
        svm_results_preserved=True,
        subjects=results,
    )
    write_json(output / "summary.json", summary)
    usable = [s for s in results if "variants" in results[s]]
    for filename in ("per_case_predictions.jsonl", "known_false_pass_results.jsonl"):
        write_jsonl(output / filename, [r for s in usable for r in read_jsonl(output / s / filename)])
    for filename in (
        "training_metrics",
        "held_out_metrics",
        "arbitrary_tx_results",
        "temporary_ti_results",
        "one_class_boundary_results",
        "reproducibility",
        "all_fit_records",
        "warnings",
        "feature_size",
        "timing",
        "direct_comparison",
    ):
        write_json(
            output / f"{filename}.json", {s: read_json(output / s / f"{filename}.json") for s in usable}
        )
    return summary
