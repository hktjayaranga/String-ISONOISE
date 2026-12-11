"""Frozen-data ngram_linear_svm pilot. Does not execute subjects, OG, or Algorithm 1."""
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from random import Random
import hashlib
import platform
import statistics
import subprocess
import time
from unittest.mock import patch

import numpy as np
import scipy
import sklearn

from .pta_rpni_candidate import build_pta_rpni_candidate
from ..core.disagreement import calculate_string_disagreement
from ..core.mutation import mutate_string
from ..core.trusted_set import general_inputs
from ..grammar2fix.complete_oracle import CompleteOracle
from ..grammar2fix.dfa_adapter import verify_upstream
from ..io import evidence_digest, read_json, read_jsonl, write_json, write_jsonl
from ..models import Label, LabelledTest
from .bg_candidate import fixed_data_only, load_frozen
from .clean_diagnostics import prediction_statistics
from .ngram_linear_svm import NgramLinearSVMConfig, DEVELOPMENT_RANGES, UnsupportedNgramLinearSVMTraining, build_ngram_linear_svm

SUBJECTS = ("lcs_length", "longest_common_subsequence", "is_valid_parenthesization", "levenshtein")
REPETITIONS = 3
MUTATION_SEED = 7601


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def query_free_guard():
    from ..oracle import trusted_oracle

    def forbidden(*args, **kwargs):
        raise AssertionError("ngram_linear_svm must not request labels, execute subjects, or call OG")

    with fixed_data_only(), patch.object(CompleteOracle, "__call__", forbidden), \
            patch.object(trusted_oracle, "_execute", forbidden), \
            patch.object(trusted_oracle, "_load_function", forbidden):
        yield


def metrics(predictions, truth):
    result, _ = prediction_statistics(predictions.__getitem__, truth)
    result["confusion_matrix"] = {
        "labels": ["Pass", "Fail"], "rows": "true", "columns": "predicted",
        "values": [[sum(y is a and predictions[x] is b for x, y in truth.items())
                    for b in (Label.PASS, Label.FAIL)] for a in (Label.PASS, Label.FAIL)],
    }
    result["incorrect_count"] = sum(predictions[x] is not y for x, y in truth.items())
    result["one_class_prediction_collapse"] = result["one_class_collapse"]
    for key in ("pass_metrics", "fail_metrics"):
        if result[key]["support"] == 0:
            result[key].update(precision=None, recall=None, f1=None)
    return result


def duration_summary(values):
    return dict(seconds=values, median_seconds=statistics.median(values),
                minimum_seconds=min(values), maximum_seconds=max(values))


def tx_variants(T, context, od, held_inputs):
    eligible = general_inputs(T, context)
    if not eligible:
        raise ValueError("No non-trusted mutation target")
    target = eligible[0]
    reduced = {x: y for x, y in T.items() if x != target}
    variants = [("Tx-full", dict(T), {}), ("Tx-minus-one", reduced, {"removed": [target]}),
                ("Tx-minus-subset", {x: y for x, y in T.items() if x not in eligible[:3]},
                 {"removed": eligible[:3]})]
    neighbour = mutate_string(target, reduced, context, Random(MUTATION_SEED))
    details = dict(target=target, neighbour=neighbour, mutation_seed=MUTATION_SEED,
                   label_source="ngram_linear_svm OD built only from full Tclean")
    if neighbour in held_inputs:
        variants.append(("Ti-like", None, dict(details, error="Neighbour overlaps frozen validation")))
    else:
        pseudo = od(neighbour)
        variants.append(("Ti-like", reduced | {neighbour: pseudo},
                         dict(details, pseudo_label=pseudo)))
    removed = [x for x in eligible if T[x] is Label.PASS]
    variants.append(("TN-boundary-remove-all-general-Pass",
                     {x: y for x, y in T.items() if x not in removed}, {"removed": removed}))
    return variants


def evaluate_subject(source, subject, output, config_record):
    evidence, saved, rows, suite = load_frozen(source, subject)
    T, ctx = evidence.T, evidence.context
    before = evidence_digest(T)
    inputs = sorted(T) + sorted(suite)
    provenance = dict(subject=subject, repository_commit=config_record["repository_commit"],
                      python=config_record["python"], sklearn=sklearn.__version__,
                      Tclean_sha256=before, validation_sha256=evidence_digest(suite),
                      source_files={str(p): sha(p) for p in (source / subject).rglob('*') if p.is_file()},
                      context=dict(f=ctx.f, fmin=ctx.fmin))
    write_json(output / "data_identity.json", provenance)
    baseline = build_pta_rpni_candidate(T, ctx)  # Warmup also verifies historical predictions.
    assert prediction_statistics(baseline, T)[0] == saved["training"]
    assert prediction_statistics(baseline, suite)[0] == saved["od_held_out"]
    baseline_predictions = {x: baseline(x) for x in suite}
    og_predictions = {tuple(r["input"]): Label(r["og_prediction"]) for r in rows}
    assert prediction_statistics(og_predictions.__getitem__, suite)[0] == saved["og_held_out"]
    base_times = []
    for _ in range(REPETITIONS):
        start = time.perf_counter()
        build_pta_rpni_candidate(T, ctx)
        base_times.append(time.perf_counter() - start)
    result = dict(subject=subject, provenance=provenance,
                  baseline=metrics(baseline_predictions, suite), og=metrics(og_predictions, suite),
                  baseline_timing=duration_summary(base_times), variants={})
    known_path = source.parent / "step5-step6-lcs-diagnosis-verified" / subject / "false_pass_traces.jsonl"
    known = read_jsonl(known_path) if subject in SUBJECTS[:2] else []
    if known:
        expected = {x for x, y in suite.items() if y is Label.FAIL and baseline_predictions[x] is Label.PASS}
        assert {tuple(r["input"]) for r in known} == expected
        assert all(r["true_label"] == "Fail" and r["od_prediction"] == "Pass" for r in known)
    all_cases, all_known, all_tx, all_repro, all_timing = [], [], [], [], []
    for name, ngram_range in DEVELOPMENT_RANGES.items():
        print(f"  {subject}: {name}", flush=True)
        config = NgramLinearSVMConfig(ngram_range=ngram_range, seed=17)
        builder = partial(build_ngram_linear_svm, config=config)
        # This boundary applies to every full, filtered, and temporary construction.
        def fit(Tx, context):
            assert not set(Tx) & set(suite), "Validation leakage into candidate training"
            return builder(Tx, context)
        od = fit(T, ctx)  # Untimed warmup / primary metrics model.
        train_preds = dict(zip(sorted(T), od.predict_many(sorted(T))))
        held_preds = dict(zip(sorted(suite), od.predict_many(sorted(suite))))
        training, held = metrics(train_preds, T), metrics(held_preds, suite)
        identity = dict(subject=subject, configuration=name, ngram_range=ngram_range, seed=config.seed,
                        provenance_file="data_identity.json", global_configuration="../configuration.json")
        cases = []
        for x, y in sorted(suite.items()):
            old, new = baseline_predictions[x], held_preds[x]
            cases.append(dict(identity, input=x, serialized=ctx.serialize(x), true_label=y,
                              baseline_prediction=old, ngram_linear_svm_prediction=new, OG_prediction=og_predictions[x],
                              baseline_correctness=old is y, ngram_linear_svm_correctness=new is y,
                              prediction_changed=old is not new,
                              change_direction="unchanged" if old is new else f"{old.value} -> {new.value}"))
        all_cases.extend(cases)
        fixed = 0
        for r in known:
            x = tuple(r["input"])
            outcome = "fixed_by_ngram_linear_svm" if held_preds[x] is Label.FAIL else "still_false_pass"
            fixed += outcome == "fixed_by_ngram_linear_svm"
            all_known.append(dict(identity, input=x, serialized=ctx.serialize(x), true_label=suite[x],
                                  baseline_prediction=baseline_predictions[x], ngram_linear_svm_prediction=held_preds[x],
                                  OG_prediction=og_predictions[x], outcome=outcome,
                                  original_diagnostic_file=str(known_path), original_diagnostic_sha256=sha(known_path)))
        training_cases = [dict(identity, input=x, serialized=ctx.serialize(x), true_label=y,
                               ngram_linear_svm_prediction=train_preds[x], correct=train_preds[x] is y)
                          for x, y in sorted(T.items())]
        write_jsonl(output / name / "training_cases.jsonl", training_cases)
        write_jsonl(output / name / "training_misclassified.jsonl", [r for r in training_cases if not r["correct"]])
        expected_predictions = od.predict_many(inputs)
        repetitions, clocks = [], []
        for _ in range(REPETITIONS):
            candidate = fit(T, ctx)
            start = time.perf_counter()
            predictions = candidate.predict_many(inputs)
            elapsed = time.perf_counter() - start
            repetitions.append(dict(vocabulary_equal=candidate.vectorizer.vocabulary_ == od.vectorizer.vocabulary_,
                                    feature_dimension_equal=candidate.fit_record["feature_dimension"] == od.fit_record["feature_dimension"],
                                    predictions_equal=predictions == expected_predictions,
                                    predictions=predictions, fit_record=candidate.fit_record))
            clocks.append(dict(candidate.fit_record, prediction_seconds=elapsed))
        reproducible = all(r["vocabulary_equal"] and r["feature_dimension_equal"] and r["predictions_equal"]
                           for r in repetitions)
        repro = dict(identity, classification="SEEDED_REPRODUCIBLE" if reproducible else "NONDETERMINISTIC",
                     repetitions=repetitions, vocabulary=od.vectorizer.vocabulary_)
        all_repro.append(repro)
        timing = dict(identity, repetitions=REPETITIONS, warmup=1, prediction_examples=len(inputs),
                      **{key: duration_summary([r[key] for r in clocks]) for key in
                         ("vectorizer_fit_transform_seconds", "feature_assembly_seconds",
                          "classifier_training_seconds", "total_build_seconds", "prediction_seconds")})
        all_timing.append(timing)
        tx_results = []
        for variant, Tx, details in tx_variants(T, ctx, od, set(suite)):
            row = dict(identity, variant=variant, **details, query_free=True)
            if Tx is None:
                row.update(construction_success=False, prediction_callable=False)
            else:
                row.update(size=len(Tx), true_pass=sum(y is Label.PASS for y in Tx.values()),
                           true_fail=sum(y is Label.FAIL for y in Tx.values()), one_class=len(set(Tx.values())) < 2,
                           Tx_sha256=evidence_digest(Tx))
                try:
                    candidate = fit(Tx, ctx)
                    probe = details.get("target", ctx.f)
                    row.update(construction_success=True, prediction_callable=True, probe=probe,
                               prediction=candidate(probe), fit_record=candidate.fit_record)
                except UnsupportedNgramLinearSVMTraining as exc:
                    row.update(construction_success=False, prediction_callable=False,
                               exception_type=type(exc).__name__, error=str(exc), vocabulary_size=None,
                               feature_dimension=None)
            tx_results.append(row)
        all_tx.extend(tx_results)
        # A single clean structural trial through existing Algorithm 2; no Alg.1/noise.
        target = general_inputs(T, ctx)[0]
        observed = []
        def injected(Ti, context):
            candidate = fit(Ti, context)
            observed.append(dict(size=len(Ti), fit_record=candidate.fit_record))
            return candidate
        try:
            score = calculate_string_disagreement(LabelledTest(target, T[target]), od, T, 1, ctx,
                                                  Random(MUTATION_SEED), learner=injected)
            integration = dict(success=True, temporary_builds=observed, prediction_completed=True,
                               structural_disagreement_count=score, N=1)
        except UnsupportedNgramLinearSVMTraining as exc:
            integration = dict(success=False, error=str(exc), N=1)
        record = dict(identity, training=training, held_out=held, fit_record=od.fit_record,
                      known_false_pass_fixed=fixed, known_false_pass_total=len(known),
                      reproducibility=repro["classification"], timing=timing,
                      arbitrary_tx=tx_results, integration=integration)
        result["variants"][name] = record
        write_json(output / name / "metrics.json", record)
    assert evidence_digest(T) == before
    write_json(output / "metrics.json", result)
    for filename, records in [("per_case_predictions.jsonl", all_cases), ("known_false_pass_results.jsonl", all_known)]:
        write_jsonl(output / filename, records)
    for filename, records in [("arbitrary_tx_results.json", all_tx), ("reproducibility.json", all_repro),
                              ("timing.json", dict(baseline=result["baseline_timing"], variants=all_timing))]:
        write_json(output / filename, records)
    return result


def run_development(source, output):
    source, output = source.resolve(), output.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Output must be separate from frozen source")
    output.mkdir(parents=True, exist_ok=True)
    if (output / "summary.json").exists():
        raise ValueError("Refusing to overwrite an existing evaluation; choose a fresh ignored directory")
    config = dict(repository_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                  python=platform.python_version(), sklearn=sklearn.__version__, scipy=scipy.__version__, numpy=np.__version__,
                  platform=platform.platform(), seed=17, repetitions=REPETITIONS, warmup=1,
                  ngram_ranges=DEVELOPMENT_RANGES, classifier_class="sklearn.svm.LinearSVC",
                  classifier_parameters=NgramLinearSVMConfig((1, 1)).classifier_parameters(),
                  scaling="raw counts/lengths; no transform", source=str(source),
                  protocol_sha256=sha("docs/NGRAM_LINEAR_SVM_DEVELOPMENT_PROTOCOL.md"),
                  candidate_source_sha256=sha(Path(__file__).with_name("ngram_linear_svm.py")),
                  evaluator_source_sha256=sha(__file__), final_range_selected=None,
                  feature_configuration_selection_required=True,
                  character_normalization="none; sklearn whitespace replacement disabled",
                  length_features="each original component length + existing serialized length",
                  mutation_seed=MUTATION_SEED)
    write_json(output / "configuration.json", config)  # persisted before any model/timing
    verify_upstream()
    results = {}
    with query_free_guard():
        for subject in SUBJECTS:
            if subject == "levenshtein" and not (source / subject / "baseline/evidence.jsonl").exists():
                diagnostic = read_json(source / subject / "diagnostic.json")
                assert diagnostic["run"]["outcome"] == "timeout"
                results[subject] = dict(status="BLOCKED_EXISTING_BASELINE_TIMEOUT", diagnostic=diagnostic)
                continue
            results[subject] = evaluate_subject(source, subject, output / subject, config)
    usable = [r for r in results.values() if "variants" in r]
    summary = dict(NGRAM_LINEAR_SVM_IMPLEMENTATION_COMPLETE=True, NGRAM_LINEAR_SVM_EVALUATION_COMPLETE=True,
                   NGRAM_LINEAR_SVM_CLASSIFICATION="REQUIRES_METHODOLOGY_DECISION", CANDIDATE_QUERY_FREE=True,
                   FINAL_NGRAM_RANGE_NOT_FROZEN=True, FEATURE_CONFIGURATION_SELECTION_REQUIRED=True,
                   classification_reasons=["No source-frozen range or predeclared selection rule",
                                           "One-class filtered Tx requires a methodology policy"],
                   LEVENSHTEIN_NGRAM_LINEAR_SVM_STATUS=results.get("levenshtein", {}).get("status", "EVALUATED"),
                   subjects=results,
                   known_false_pass={name: dict(fixed_count=sum(r["variants"][name]["known_false_pass_fixed"] for r in usable),
                                                total=sum(r["variants"][name]["known_false_pass_total"] for r in usable))
                                     for name in DEVELOPMENT_RANGES})
    write_json(output / "summary.json", summary)
    for filename in ("per_case_predictions.jsonl", "known_false_pass_results.jsonl"):
        write_jsonl(output / filename, [row for subject in results if "variants" in results[subject]
                                        for row in read_jsonl(output / subject / filename)])
    for filename in ("arbitrary_tx_results.json", "reproducibility.json", "timing.json"):
        write_json(output / filename, {subject: read_json(output / subject / filename)
                                       for subject in results if "variants" in results[subject]})
    write_json(output / "artifact_index.json", {
        "configuration_file": "configuration.json", "configuration_sha256": sha(output / "configuration.json"),
        "provenance": "Per-subject data_identity.json binds every subject artifact to frozen data hashes",
        "files": {str(p.relative_to(output)): sha(p) for p in output.rglob('*') if p.is_file()},
    })
    return summary
