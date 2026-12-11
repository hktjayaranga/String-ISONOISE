"""Decision Tree pilot with frozen SVM/LR references and unchanged feature helpers."""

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
from .ngram_logistic_regression import NgramLogisticRegressionConfig, build_ngram_logistic_regression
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
from .ngram_logistic_regression_development import SIZE_KEYS, TIMING_KEYS, compare_features
from .ngram_decision_tree import (
    NgramDecisionTreeConfig,
    UnsupportedNgramDecisionTreeTraining,
    build_ngram_decision_tree,
    tree_complexity,
    tree_fingerprint,
    feature_importance,
)


def replay_reference(root, subject, name, T, suite, ctx, builder, config, prediction_key):
    """Fail closed on a frozen reference regression before comparing a new tree."""
    saved = read_json(root / subject / "metrics.json")["variants"][name]
    model = builder(T, ctx, config=config)
    predictions = {}
    for split, data, path in [
        ("training", T, root / subject / name / "training_cases.jsonl"),
        ("held_out", suite, root / subject / "per_case_predictions.jsonl"),
    ]:
        predictions[split] = dict(zip(sorted(data), model.predict_many(sorted(data))))
        assert metrics(predictions[split], data) == saved[split], "Reference metrics changed; stop"
        rows = [r for r in read_jsonl(path) if r["configuration"] == name]
        assert len(rows) == len(data)
        assert {tuple(r["input"]) for r in rows} == set(data)
        assert all(predictions[split][tuple(r["input"])].value == r[prediction_key] for r in rows)
    for key in SIZE_KEYS:
        assert json_value(model.fit_record[key]) == saved["fit_record"][key]
    return model, saved, predictions


def evaluate_subject(source, svm_root, logistic_root, subject, output):
    evidence, diagnostic, rows, suite = load_frozen(source, subject)
    T, ctx = evidence.T, evidence.context
    before = evidence_digest(T)
    references = [read_json(p / subject / "metrics.json") for p in (svm_root, logistic_root)]
    for ref in references:
        assert ref["provenance"]["Tclean_sha256"] == before
        assert ref["provenance"]["validation_sha256"] == evidence_digest(suite)
        assert ref["provenance"]["source_files"] == {
            str(p): sha(p) for p in (source / subject).rglob("*") if p.is_file()
        }
    provenance = dict(
        subject=subject,
        Tclean_sha256=before,
        validation_sha256=evidence_digest(suite),
        source_files=references[0]["provenance"]["source_files"],
        context=dict(f=ctx.f, fmin=ctx.fmin),
        reference_files={
            str(p / subject / "metrics.json"): sha(p / subject / "metrics.json")
            for p in (svm_root, logistic_root)
        },
        configuration_file=str(output.parent / "configuration.json"),
    )
    write_json(output / "data_identity.json", provenance)
    baseline = build_pta_rpni_candidate(T, ctx)
    old = {x: baseline(x) for x in suite}
    og = {tuple(r["input"]): Label(r["og_prediction"]) for r in rows}
    assert metrics(old, suite) == references[0]["baseline"] == references[1]["baseline"]
    assert metrics(og, suite) == references[0]["og"] == references[1]["og"]
    known_path = source.parent / "step5-step6-lcs-diagnosis-verified" / subject / "false_pass_traces.jsonl"
    known = read_jsonl(known_path) if subject in SUBJECTS[:2] else []
    if subject in SUBJECTS[:2]:
        assert {tuple(r["input"]) for r in known} == {
            x for x, y in suite.items() if y is Label.FAIL and old[x] is Label.PASS
        }
    result = dict(
        subject=subject,
        provenance=provenance,
        baseline=metrics(old, suite),
        og=metrics(og, suite),
        historical_baseline_timing=references[0]["baseline_timing"],
        variants={},
    )
    all_cases, all_known, all_fits, all_tx, replays, comparisons = [], [], [], [], [], []
    inputs = sorted(T) + sorted(suite)
    for name, pair in DEVELOPMENT_RANGES.items():
        print(f"{subject}: {name}", flush=True)
        svm, svm_saved, sp = replay_reference(
            svm_root,
            subject,
            name,
            T,
            suite,
            ctx,
            build_ngram_linear_svm,
            NgramLinearSVMConfig(pair),
            "ngram_linear_svm_prediction",
        )
        logistic, logistic_saved, lp = replay_reference(
            logistic_root,
            subject,
            name,
            T,
            suite,
            ctx,
            build_ngram_logistic_regression,
            NgramLogisticRegressionConfig(pair),
            "ngram_logistic_regression_prediction",
        )
        config = NgramDecisionTreeConfig(pair)
        identity = dict(
            subject=subject,
            configuration=name,
            ngram_range=pair,
            configuration_file=str(output.parent / "configuration.json"),
            provenance_file=str(output / "data_identity.json"),
        )

        def fit(Tx, context, state):
            assert not set(Tx) & set(suite), "Validation data entered tree training"
            fingerprint = evidence_digest(Tx)
            try:
                model = build_ngram_decision_tree(Tx, context, config=config)
            except Exception as exc:
                all_fits.append(
                    dict(
                        identity,
                        state=state,
                        success=False,
                        error=str(exc),
                        exception_type=type(exc).__name__,
                    )
                )
                write_json(output / "fitting_failures.json", all_fits)
                raise
            assert evidence_digest(Tx) == fingerprint
            all_fits.append(
                dict(
                    identity,
                    state=state,
                    success=True,
                    **model.fit_record,
                    feature_importance=feature_importance(model),
                    tree_fingerprint=tree_fingerprint(model.classifier),
                )
            )
            return model

        tree = fit(T, ctx, "primary-warmup")
        equality = dict(
            svm=compare_features(tree, svm, sorted(T)), logistic=compare_features(tree, logistic, sorted(T))
        )
        assert all(all(v.values()) for v in equality.values())
        train = dict(zip(sorted(T), tree.predict_many(sorted(T))))
        held = dict(zip(sorted(suite), tree.predict_many(sorted(suite))))
        cases = []
        for x, y in sorted(suite.items()):
            preds = dict(
                baseline=old[x],
                ngram_linear_svm=sp["held_out"][x],
                ngram_logistic_regression=lp["held_out"][x],
                ngram_decision_tree=held[x],
                OG=og[x],
            )
            cases.append(
                dict(
                    identity,
                    input=x,
                    serialized=ctx.serialize(x),
                    true_label=y,
                    **{key + "_prediction": v for key, v in preds.items()},
                    **{key + "_correctness": v is y for key, v in preds.items()},
                    changes_to_tree={
                        key: "unchanged" if v is held[x] else f"{v.value} -> {held[x].value}"
                        for key, v in preds.items()
                        if key != "ngram_decision_tree"
                    },
                )
            )
        all_cases.extend(cases)
        fixes = []
        for row in known:
            x = tuple(row["input"])
            assert row["true_label"] == suite[x].value == "Fail"
            fixes.append(
                dict(
                    next(c for c in cases if c["input"] == x),
                    outcome="fixed_by_ngram_decision_tree" if held[x] is Label.FAIL else "still_false_pass",
                    saved_trace_file=str(known_path),
                    saved_trace_sha256=sha(known_path),
                )
            )
        all_known.extend(fixes)
        tc = [
            dict(
                identity,
                input=x,
                serialized=ctx.serialize(x),
                true_label=y,
                ngram_decision_tree_prediction=train[x],
                correct=train[x] is y,
            )
            for x, y in sorted(T.items())
        ]
        write_jsonl(output / name / "training_cases.jsonl", tc)
        write_jsonl(output / name / "training_misclassified.jsonl", [r for r in tc if not r["correct"]])
        clocks, repeated = [], []
        expected = tree.predict_many(inputs)
        for i in range(REPETITIONS):
            again = fit(T, ctx, f"measured-rebuild-{i + 1}")
            start = time.perf_counter()
            predictions = again.predict_many(inputs)
            elapsed = time.perf_counter() - start
            repeated.append(
                dict(
                    **compare_features(again, tree, sorted(T)),
                    predictions_equal=predictions == expected,
                    tree_complexity_equal=tree_complexity(again.classifier)
                    == tree_complexity(tree.classifier),
                    tree_fingerprint_equal=tree_fingerprint(again.classifier)
                    == tree_fingerprint(tree.classifier),
                    classes_equal=again.classifier.classes_.tolist() == tree.classifier.classes_.tolist(),
                    parameters_equal=again.classifier.get_params() == tree.classifier.get_params(),
                    predictions=predictions,
                )
            )
            clocks.append(dict(again.fit_record, prediction_seconds=elapsed))
        reproducibility = (
            "SEEDED_REPRODUCIBLE"
            if all(all(v for k, v in r.items() if k != "predictions") for r in repeated)
            else "NONDETERMINISTIC"
        )
        replays.append(
            dict(
                identity,
                classification=reproducibility,
                repetitions=repeated,
                vocabulary=tree.vectorizer.vocabulary_,
                tree_fingerprint=tree_fingerprint(tree.classifier),
            )
        )
        timing = dict(
            warmup=1,
            repetitions=REPETITIONS,
            prediction_examples=len(inputs),
            **{k: duration_summary([r[k] for r in clocks]) for k in TIMING_KEYS},
        )
        variants = tx_variants(T, ctx, tree, set(suite))
        # Additional classifier-domain probe: original Pass labels only; not an ON state retaining f.
        variants.append(
            (
                "Pass-only-classifier-probe",
                {x: y for x, y in T.items() if y is Label.PASS},
                dict(role="classifier-domain probe; does not retain trusted Fail seed"),
            )
        )
        tx_records = []
        neighbour = variants[3][2].get("neighbour")
        for index, (variant, Tx, details) in enumerate(variants):
            if "label_source" in details:
                details = dict(details, label_source="ngram_decision_tree OD built only from full Tclean")
            if index < 5:
                for previous in (svm_saved["arbitrary_tx"][index], logistic_saved["arbitrary_tx"][index]):
                    for field in ("removed", "target", "neighbour", "mutation_seed"):
                        if field in details:
                            assert json_value(details[field]) == previous[field]
            row = dict(identity, variant=variant, **details, query_free=True)
            if Tx is None:
                row.update(construction_success=False, prediction_callable=False)
            else:
                row.update(
                    training_examples=len(Tx),
                    true_pass=sum(y is Label.PASS for y in Tx.values()),
                    true_fail=sum(y is Label.FAIL for y in Tx.values()),
                    one_class=len(set(Tx.values())) == 1,
                    Tx_sha256=evidence_digest(Tx),
                )
                try:
                    model = fit(Tx, ctx, variant)
                    probe = details.get("target", ctx.f)
                    row.update(
                        construction_success=True,
                        prediction_callable=True,
                        probe=probe,
                        prediction=model(probe),
                        **model.fit_record,
                    )
                    if len(set(Tx.values())) == 1:
                        probes = sorted(T) + ([neighbour] if neighbour is not None else [])
                        preds = model.predict_many(probes)
                        row.update(
                            native_behavior="NATIVE_CLASSIFIER_BEHAVIOUR",
                            constant_on_probes=len(set(preds)) == 1,
                            probe_inputs=probes,
                            probe_predictions=preds,
                        )
                except UnsupportedNgramDecisionTreeTraining as exc:
                    row.update(construction_success=False, prediction_callable=False, error=str(exc))
            tx_records.append(row)
        all_tx.extend(tx_records)
        target = general_inputs(T, ctx)[0]
        calls = []

        def injected(Ti, context):
            assert target not in Ti
            model = fit(Ti, context, "algorithm2-temporary")
            calls.append(
                dict(
                    size=len(Ti), target_absent=True, Tx_sha256=evidence_digest(Ti), prediction=model(target)
                )
            )
            return model

        score = calculate_string_disagreement(
            LabelledTest(target, T[target]), tree, T, 1, ctx, Random(MUTATION_SEED), learner=injected
        )
        training_metrics, held_metrics = metrics(train, T), metrics(held, suite)
        record = dict(
            identity,
            training=training_metrics,
            held_out=held_metrics,
            fit_record=tree.fit_record,
            feature_identity=equality,
            svm_outputs_match_frozen=True,
            logistic_outputs_match_frozen=True,
            known_false_pass_fixed=sum(r["outcome"] == "fixed_by_ngram_decision_tree" for r in fixes),
            known_false_pass_total=len(fixes),
            reproducibility=reproducibility,
            timing=timing,
            arbitrary_tx=tx_records,
            integration=dict(success=True, N=1, calls=calls, structural_disagreement_count=score),
            train_held_out_accuracy_gap=training_metrics["accuracy"] - held_metrics["accuracy"],
            feature_importance=feature_importance(tree),
        )
        result["variants"][name] = record
        comparisons.append(
            dict(
                identity,
                ngram_linear_svm=svm_saved,
                ngram_logistic_regression=logistic_saved,
                ngram_decision_tree=record,
            )
        )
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
        one_class_results=[r for r in all_tx if r.get("one_class")],
        reproducibility=replays,
        all_fit_records=all_fits,
        warnings=[r for r in all_fits if not r["success"] or r.get("warnings")],
        feature_size=[
            {k: r[k] for k in ("subject", "configuration", "state", *SIZE_KEYS)}
            for r in all_fits
            if r["success"]
        ],
        tree_complexity=[
            {
                k: r[k]
                for k in (
                    "subject",
                    "configuration",
                    "state",
                    "training_examples",
                    "feature_dimension",
                    "tree_depth",
                    "node_count",
                    "leaf_count",
                    "split_feature_count",
                )
            }
            for r in all_fits
            if r["success"]
        ],
        feature_importance=[
            {k: r[k] for k in ("subject", "configuration", "state", "feature_importance")}
            for r in all_fits
            if r["success"]
        ],
        timing={
            n: dict(
                decision_tree=v["timing"],
                linear_svm=references[0]["variants"][n]["timing"],
                logistic_regression=references[1]["variants"][n]["timing"],
                pta_rpni=references[0]["baseline_timing"],
                historical_comparators=True,
            )
            for n, v in result["variants"].items()
        },
        direct_comparison=comparisons,
    )
    for name, value in artifacts.items():
        write_json(output / f"{name}.json", value)
    return result


def run_development(source, svm_root, logistic_root, output):
    source, svm_root, logistic_root, output = (p.resolve() for p in (source, svm_root, logistic_root, output))
    for frozen in (source, svm_root, logistic_root):
        if output == frozen or output in frozen.parents or frozen in output.parents:
            raise ValueError("Separate output required")
    if (output / "summary.json").exists():
        raise ValueError("Refusing to overwrite existing results")
    for root in (svm_root, logistic_root):
        for name, digest in read_json(root / "artifact_index.json")["files"].items():
            assert sha(root / name) == digest, f"Frozen reference changed: {root / name}"
        previous = read_json(root / "configuration.json")
        assert (
            previous["sklearn"] == sklearn.__version__
            and previous["repetitions"] == REPETITIONS
            and previous["warmup"] == 1
        )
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
        ngram_ranges=DEVELOPMENT_RANGES,
        classifier_class="sklearn.tree.DecisionTreeClassifier",
        classifier_parameters=NgramDecisionTreeConfig((1, 1)).classifier_parameters(),
        configuration_basis="Engineering configuration: installed defaults + seed 17; default constructor family verified in pinned ISONOISE; historical version unpinned",
        exact_historical_reproduction=False,
        one_class_policy="native classifier.fit; no custom fallback; methodology undecided",
        source=str(source),
        svm_source=str(svm_root),
        logistic_source=str(logistic_root),
        reference_configurations={
            str(r / "configuration.json"): sha(r / "configuration.json") for r in (svm_root, logistic_root)
        },
        feature_definition="Imported unchanged exact character counts plus original component/serialized lengths; float64 CSR; no scaling",
        native_tree_conversion="sklearn internally converts fit input to float32 CSC; no feature pipeline change",
        protocol_sha256=sha("docs/NGRAM_DECISION_TREE_DEVELOPMENT_PROTOCOL.md"),
        source_hashes={
            str(p): sha(p)
            for p in [
                Path(__file__),
                Path(__file__).with_name("ngram_decision_tree.py"),
                Path(__file__).with_name("ngram_linear_svm.py"),
                Path(__file__).with_name("ngram_logistic_regression.py"),
            ]
        },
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
                results[subject] = evaluate_subject(
                    source, svm_root, logistic_root, subject, output / subject
                )
    summary = dict(
        candidate="ngram_decision_tree",
        implementation_complete=True,
        evaluation_complete=True,
        query_free=True,
        final_ngram_range_not_frozen=True,
        subjects=results,
    )
    write_json(output / "summary.json", summary)
    usable = [s for s in results if "variants" in results[s]]
    for name in ("per_case_predictions.jsonl", "known_false_pass_results.jsonl"):
        write_jsonl(output / name, [r for s in usable for r in read_jsonl(output / s / name)])
    for name in (
        "training_metrics",
        "held_out_metrics",
        "arbitrary_tx_results",
        "temporary_ti_results",
        "one_class_results",
        "reproducibility",
        "all_fit_records",
        "warnings",
        "feature_size",
        "tree_complexity",
        "feature_importance",
        "timing",
        "direct_comparison",
    ):
        write_json(output / f"{name}.json", {s: read_json(output / s / f"{name}.json") for s in usable})
    return summary
