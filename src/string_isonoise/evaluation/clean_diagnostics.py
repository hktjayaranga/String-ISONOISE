"""Historical PTA/RPNI DFA diagnostics only; never approves a learner or starts noisy runs."""

from collections import Counter
import hashlib
from pathlib import Path
import subprocess
import time

from .. import GRAMMAR2FIX_COMMIT
from ..configuration import validate_subjects
from .pta_rpni_candidate import build_pta_rpni_candidate
from ..exceptions import ConfigurationError, OracleExecutionTimeout, UnsuitableValidation
from ..experiment.runner import validation_suite
from ..grammar2fix.baseline import export_evidence
from ..grammar2fix.complete_oracle import CompleteOracle
from ..grammar2fix.evidence_loader import load_evidence
from ..io import read_json, read_labels, write_json, write_jsonl
from ..models import Label
from ..oracle.trusted_oracle import validate_execution_timeout
from .clean_validation import held_out
from .recovery_metrics import evaluate_oracle

KIND = "clean_detection_diagnostic_smoke_not_research_result"


def label_counts(evidence):
    return dict(
        size=len(evidence),
        true_pass=sum(y is Label.PASS for y in evidence.values()),
        true_fail=sum(y is Label.FAIL for y in evidence.values()),
    )


def prediction_statistics(oracle, evidence):
    """Cache predictions once; reuse the research metric implementation unchanged."""
    predictions = {x: oracle(x) for x in sorted(evidence)}
    metrics = evaluate_oracle(predictions.__getitem__, evidence)
    return dict(
        **label_counts(evidence),
        predicted_pass=sum(y is Label.PASS for y in predictions.values()),
        predicted_fail=sum(y is Label.FAIL for y in predictions.values()),
        accuracy=metrics["accuracy"],
        pass_metrics=metrics["Pass"],
        fail_metrics=metrics["Fail"],
        one_class_collapse=metrics["one_class_collapse"],
    ), predictions


def validation_population(validation, training):
    original = label_counts(validation)
    try:
        suite = held_out(validation, training)
    except UnsuitableValidation:
        suite = {}
    counts = label_counts(suite)
    two_class = counts["true_pass"] > 0 and counts["true_fail"] > 0
    return dict(
        original_size=original["size"],
        original_true_pass=original["true_pass"],
        original_true_fail=original["true_fail"],
        overlap_removed=len(validation) - len(suite),
        held_out_size=len(suite),
        true_pass=counts["true_pass"],
        true_fail=counts["true_fail"],
        validation_two_class=two_class,
        reasons=[] if two_class else ["insufficient_two_class_validation"],
    ), suite


def dfa_rejection(oracle, x, *, full_path=False):
    """Read the pinned DFA's State.move/isFinal API; accepted strings mean Fail."""
    serialized = oracle.context.serialize(x)
    result = dict(serialized=serialized)
    if full_path:
        result.update(start_state=None, path=[], consumed_prefix="")
    if oracle.dfa is None:
        return dict(result, reason="all_pass_oracle")
    try:
        state = oracle.dfa.get_start_state()
        if full_path:
            result["start_state"] = state.name
        for index, character in enumerate(serialized):
            target = state.move(character)
            if full_path:
                result["path"].append(
                    dict(
                        index=index,
                        character=character,
                        state_before=state.name,
                        next_state=None if target is None else target.name,
                    )
                )
                result["consumed_prefix"] = serialized[: index if target is None else index + 1]
            if target is None:
                if full_path:
                    symbols = sorted((state.getTransitions() or {}).keys())
                    result.update(
                        outgoing_symbols=symbols,
                        outgoing_count=len(symbols),
                        rejected_character_absent=character not in symbols,
                    )
                return dict(
                    result,
                    reason="missing_transition",
                    character_index=index,
                    character=character,
                    current_state=state.name,
                )
            state = target
        return dict(
            result,
            reason="accepted" if state.isFinal() else "non_accepting_final_state",
            final_state=state.name,
        )
    except (AttributeError, TypeError) as exc:
        return dict(result, reason="unavailable", unavailable_reason=str(exc))


def dfa_structure(oracle):
    if oracle.dfa is None:
        return dict(states=0, accepting_states=0, transitions=0, representation="all_pass_oracle")
    try:
        states = oracle.dfa.get_state_list().values()
        return dict(
            states=len(oracle.dfa.get_state_list()),
            accepting_states=sum(s.isFinal() for s in states),
            transitions=sum(len(s.getTransitions() or {}) for s in states),
            representation="upstream_get_state_list",
        )
    except (AttributeError, TypeError) as exc:
        return dict(states=None, accepting_states=None, transitions=None, unavailable_reason=str(exc))


def compare_held_out(od, og, suite):
    if not suite:
        return None, None, []
    od_metrics, od_predictions = prediction_statistics(od, suite)
    og_metrics, og_predictions = prediction_statistics(og, suite)
    cases = []
    for x, truth in sorted(suite.items()):
        row = dict(
            input=x,
            serialized=od.context.serialize(x),
            true_label=truth,
            od_prediction=od_predictions[x],
            og_prediction=og_predictions[x],
            od_correct=od_predictions[x] == truth,
            og_correct=og_predictions[x] == truth,
        )
        if truth is Label.FAIL and od_predictions[x] is Label.PASS:
            row["dfa_rejection"] = dfa_rejection(od, x)
        cases.append(row)
    return od_metrics, og_metrics, cases


def benchmark_identity(benchmark, subject):
    paths = [
        Path(folder) / (subject + suffix)
        for folder, suffix in [
            ("python_programs", ".py"),
            ("correct_python_programs", ".py"),
            ("json_testcases", ".json"),
        ]
    ]
    rev = subprocess.run(["git", "-C", str(benchmark), "rev-parse", "HEAD"], capture_output=True, text=True)
    return dict(
        path=str(benchmark.resolve()),
        commit=rev.stdout.strip() if rev.returncode == 0 else None,
        sha256={str(p): hashlib.sha256((benchmark / p).read_bytes()).hexdigest() for p in paths},
    )


def diagnose_subject(subject, entry, benchmark, output, seed, grammar2fix_timeout, oracle_timeout):
    output.mkdir(parents=True, exist_ok=True)
    baseline = output / "baseline"
    result = dict(
        kind=KIND,
        subject=subject,
        grammar2fix_commit=GRAMMAR2FIX_COMMIT,
        run=dict(
            seed=seed,
            grammar2fix_timeout=grammar2fix_timeout,
            oracle_timeout=oracle_timeout,
            outcome="running",
            baseline_completed=False,
        ),
        formal_gate="not_invoked_diagnostic_only",
    )
    stage = "benchmark_identity"
    started = time.monotonic()
    write_jsonl(output / "cases.jsonl", [])
    try:
        result["benchmark_identity"] = benchmark_identity(benchmark, subject)
        stage = "grammar2fix_baseline"
        export_evidence(
            subject=subject,
            benchmark=benchmark,
            output=baseline,
            seed=seed,
            run_id=f"clean-diagnostic-{seed}",
            timeout=grammar2fix_timeout,
            oracle_timeout=oracle_timeout,
            f=tuple(entry["fixed_f"]) if entry.get("fixed_f") is not None else None,
            allowed_characters=entry.get("allowed_characters"),
        )
        result["run"]["baseline_completed"] = True
        stage = "load_evidence"
        evidence = load_evidence(baseline)
        result["context"] = dict(f=evidence.context.f, fmin=evidence.context.fmin)
        result["training"] = label_counts(evidence.T)
        result["provenance"] = dict(
            recorded_queries=len(evidence.provenance),
            stages=dict(Counter(p.stage for p in evidence.provenance)),
            evidence_sha256=evidence.manifest["evidence_sha256"],
        )
        stage = "build_pta_rpni_candidate"
        od = build_pta_rpni_candidate(evidence.T, evidence.context)
        result["dfa"] = dfa_structure(od)
        stage = "training_fit"
        result["training"], predictions = prediction_statistics(od, evidence.T)
        write_jsonl(
            output / "training_misclassified.jsonl",
            [
                dict(
                    input=x,
                    serialized=evidence.context.serialize(x),
                    true_label=y,
                    od_prediction=predictions[x],
                    dfa_rejection=dfa_rejection(od, x),
                )
                for x, y in sorted(evidence.T.items())
                if predictions[x] != y
            ],
        )
        # Persist fit evidence even if trusted validation generation subsequently times out.
        write_json(output / "diagnostic.json", result)
        stage = "trusted_validation"
        validation = validation_suite(benchmark, subject, execution_timeout=oracle_timeout)
        result["validation"], suite = validation_population(validation, evidence.T)
        stage = "load_complete_oracle"
        og = CompleteOracle(read_json(baseline / "complete_oracle.json"), evidence.context)
        stage = "complete_oracle_export_check"
        live_predictions = read_labels(baseline / "upstream_predictions.jsonl")
        result["og_export_agreement"] = evaluate_oracle(og, live_predictions)
        stage = "held_out_evaluation"
        result["od_held_out"], result["og_held_out"], cases = compare_held_out(od, og, suite)
        write_jsonl(output / "cases.jsonl", cases)
        result["dfa_rejection_counts"] = dict(
            Counter(row["dfa_rejection"]["reason"] for row in cases if "dfa_rejection" in row)
        )
        result["run"]["outcome"] = "completed"
    except Exception as exc:
        failure = dict(
            subject=subject,
            stage=stage,
            failure_type=type(exc).__name__,
            message=str(exc),
            configured_timeout=grammar2fix_timeout if stage == "grammar2fix_baseline" else None,
        )
        outcome = "error"
        if isinstance(exc, OracleExecutionTimeout):
            failure.update(exc.as_record(), configured_timeout=exc.timeout_seconds)
            outcome = "timeout"
        elif stage == "grammar2fix_baseline":
            if (baseline / "execution_failure.json").exists():
                details = read_json(baseline / "execution_failure.json")
                failure.update(
                    details,
                    configured_timeout=details["timeout_seconds"],
                    wrapper_failure_type=type(exc).__name__,
                    failure_type="OracleExecutionTimeout",
                )
                outcome = "timeout"
            elif (baseline / "failure.json").exists():
                details = read_json(baseline / "failure.json")
                failure["baseline_failure"] = details
                outcome = details["outcome"]
        result["failure"] = failure
        result["run"]["outcome"] = outcome
        write_json(output / "failure.json", failure)
    result["run"]["elapsed_seconds"] = time.monotonic() - started
    write_json(output / "diagnostic.json", result)
    return result


def summary_entry(result):
    training = result.get("training", {})
    validation = result.get("validation", {})
    return dict(
        subject=result["subject"],
        outcome=result["run"]["outcome"],
        baseline_completed=result["run"]["baseline_completed"],
        training=training,
        validation=validation,
        od_held_out=result.get("od_held_out"),
        og_held_out=result.get("og_held_out"),
        failure=result.get("failure"),
    )


def summary_table(summary):
    columns = [
        "Subject",
        "Tclean P/F",
        "Train Acc",
        "Held-out P/F",
        "Two classes",
        "OD Pred P/F",
        "OD Fail R",
        "OD Collapse",
        "OG Pred P/F",
        "OG Fail R",
        "OG Collapse",
        "Outcome",
    ]
    rows = [columns]

    def pair(data, prefix):
        return f"{data.get(prefix + '_pass', '-')}/{data.get(prefix + '_fail', '-')}"

    def number(value):
        return "-" if value is None else f"{value:.3f}"

    for row in summary["subjects"]:
        training, validation = row["training"], row["validation"]
        values = [
            row["subject"],
            pair(training, "true"),
            number(training.get("accuracy")),
            pair(validation, "true"),
            str(validation.get("validation_two_class", "-")),
        ]
        for key in ("od_held_out", "og_held_out"):
            metrics = row.get(key) or {}
            fail_metrics = metrics.get("fail_metrics", {})
            recall = "n/a" if fail_metrics.get("support") == 0 else number(fail_metrics.get("recall"))
            values.extend([pair(metrics, "predicted"), recall, str(metrics.get("one_class_collapse", "-"))])
        values.append(row["outcome"])
        rows.append(values)
    widths = [max(len(row[i]) for row in rows) for i in range(len(columns))]
    return "\n".join(" | ".join(v.ljust(w) for v, w in zip(row, widths)) for row in rows)


def run_campaign(subjects, benchmark, output, seed, grammar2fix_timeout, oracle_timeout):
    validate_subjects(subjects)
    validate_execution_timeout(grammar2fix_timeout)
    validate_execution_timeout(oracle_timeout)
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ConfigurationError("Diagnostic seed must be uint32")
    if output.exists() and any(output.iterdir()):
        raise ConfigurationError("Diagnostic output must be a fresh directory")
    summary = dict(
        kind=KIND,
        seed=seed,
        grammar2fix_timeout=grammar2fix_timeout,
        oracle_timeout=oracle_timeout,
        subjects=[],
    )
    for subject, entry in subjects["candidate_subjects"].items():
        result = diagnose_subject(
            subject, entry, benchmark, output / subject, seed, grammar2fix_timeout, oracle_timeout
        )
        summary["subjects"].append(summary_entry(result))
        write_json(output / "summary.json", summary)
    return summary


# Steps 5/6 operate solely on saved LCS artifacts, never on a fresh baseline.
LCS_FALSE_PASS_COUNTS = {"lcs_length": 7, "longest_common_subsequence": 3}


def observed_build(T, context):
    """Observe actual upstream call arguments without replacing learner operations."""
    import sys
    from ..grammar2fix.dfa_adapter import load_dfa

    if sys.getprofile() is not None:
        raise ConfigurationError("Diagnostic call observation requires an unused Python profile hook")
    DFA = load_dfa()
    observations = dict(pta_calls=[], merge_calls=[])

    def observe(frame, event, arg):
        if event == "call" and frame.f_code is DFA.gen_dfa.__code__:
            observations["pta_calls"].append(list(frame.f_locals["input_str_list"]))
        elif event == "call" and frame.f_code is DFA.conv_rpni_merge.__func__.__code__:
            observations["merge_calls"].append(
                dict(negative_samples=list(frame.f_locals["neg_samples"]), fmin=frame.f_locals["f_min"])
            )

    sys.setprofile(observe)
    try:
        od = build_pta_rpni_candidate(T, context)
    finally:
        sys.setprofile(None)
    fail_strings = sorted({context.serialize(x) for x, y in T.items() if y is Label.FAIL})
    pass_strings = sorted({context.serialize(x) for x, y in T.items() if y is Label.PASS})
    observations["orientation_verified"] = (
        observations["pta_calls"] == [fail_strings]
        and len(observations["merge_calls"]) == 1
        and observations["merge_calls"][0]["negative_samples"] == pass_strings
    )
    observations["mapping"] = {"Fail": "PTA positive examples", "Pass": "modified-RPNI negative examples"}
    return od, observations


def context_consistency(evidence, od, observed):
    context = evidence.context
    checks = dict(
        f_exists=context.f in evidence.T,
        f_is_fail=evidence.T.get(context.f) is Label.FAIL,
        f_matches_metadata=tuple(evidence.metadata["f"]) == context.f,
        fmin_nonempty=bool(context.fmin),
        fmin_matches_metadata=evidence.metadata["fmin"] == context.fmin,
        od_uses_same_context=od.context is context,
        frozen_fmin_passed_to_merge=(
            len(observed["merge_calls"]) == 1 and observed["merge_calls"][0]["fmin"] == context.fmin
        ),
    )
    return dict(
        f=context.f,
        fmin=context.fmin,
        checks=checks,
        passed=all(checks.values()),
        fmin_evidence=[
            dict(input=x, label=y)
            for x, y in sorted(evidence.T.items())
            if context.serialize(x) == context.fmin
        ],
    )


def serialization_checks(context, training, validation, false_pass):
    """Use supplied real codec methods; collision detection is observation-only."""
    groups = {}
    for name, inputs in [("training", training), ("held_out", validation), ("false_pass", false_pass)]:
        failures = []
        for x in sorted(inputs):
            serialized = restored = None
            try:
                serialized = context.serialize(x)
                restored = context.deserialize(serialized)
                if restored == x:
                    continue
                message = "round-trip mismatch"
            except Exception as exc:
                message = str(exc)
            failures.append(dict(input=x, serialized=serialized, deserialized=restored, reason=message))
        groups[name] = dict(
            total=len(inputs), passed=len(inputs) - len(failures), failed=len(failures), failures=failures
        )
    actual = sorted(set(training) | set(validation))
    encoded, collisions, invalid = {}, [], []
    for x in actual:
        try:
            s = context.serialize(x)  # Also enforces actual arity/ambiguity/character restrictions.
        except Exception as exc:
            invalid.append(dict(input=x, reason=str(exc)))
            continue
        if s in encoded and encoded[s] != x:
            collisions.append(dict(x1=encoded[s], x2=x, serialized=s))
        else:
            encoded[s] = x
    return dict(
        round_trip=groups,
        injectivity=dict(
            actual_inputs=len(actual),
            unique_serialized=len(encoded),
            collision_count=len(collisions),
            collisions=collisions,
        ),
        restrictions=dict(
            checked=len(actual), valid=len(actual) - len(invalid), invalid=len(invalid), violations=invalid
        ),
    )


def serialization_region(context, x, index):
    from ..grammar2fix.serialization import Serialization

    # Only interpret boundaries for the actual inspected codec, not arbitrary encodings.
    if getattr(context.serialize, "__func__", None) is not Serialization.serialize:
        return dict(region="unknown", separator_positions=[])
    s = context.serialize(x)
    positions = [i for i, char in enumerate(s) if char == "_"] if len(x) > 1 else []
    if index is None or not 0 <= index < len(s):
        return dict(region="unknown", separator_positions=positions)
    region = "separator" if index in positions else f"component_{1 + sum(p < index for p in positions)}"
    return dict(region=region, separator_positions=positions)


def prefix_coverage(strings, prefix, character):
    return dict(
        prefix_count=sum(s.startswith(prefix) for s in strings),
        extended_prefix_count=sum(s.startswith(prefix + character) for s in strings),
        prefix_substring_count=sum(prefix in s for s in strings),
        extended_substring_count=sum(prefix + character in s for s in strings),
    )


def analyse_false_pass(od, T, x, og_prediction):
    trace = dfa_rejection(od, x, full_path=True)
    row = dict(
        input=x,
        serialized=od.context.serialize(x),
        true_label=Label.FAIL,
        od_prediction=od(x),
        og_prediction=og_prediction,
        trace=trace,
    )
    if trace["reason"] != "missing_transition":
        return row
    prefix, char, index = trace["consumed_prefix"], trace["character"], trace["character_index"]
    fail = [od.context.serialize(t) for t, y in T.items() if y is Label.FAIL]
    passing = [od.context.serialize(t) for t, y in T.items() if y is Label.PASS]
    region = serialization_region(od.context, x, index)
    fmin = od.context.fmin  # Already a serialized upstream string; do not serialize it again.
    common = 0
    for a, b in zip(row["serialized"], fmin):
        if a != b:
            break
        common += 1
    row.update(
        rejected_char_seen_in_fail_training=any(char in s for s in fail),
        rejected_char_seen_in_pass_training=any(char in s for s in passing),
        rejected_char_seen_anywhere_training=any(char in s for s in fail + passing),
        prefix_coverage=dict(
            fail=prefix_coverage(fail, prefix, char),
            passing=prefix_coverage(passing, prefix, char),
            all=prefix_coverage(fail + passing, prefix, char),
        ),
        identical_fail_string=row["serialized"] in fail,
        rejection_region=region,
        fail_training_same_region_at_serialized_index=sum(
            serialization_region(od.context, t, index)["region"] == region["region"]
            for t, y in T.items()
            if y is Label.FAIL
        ),
        fail_training_same_separator_positions=sum(
            serialization_region(od.context, t, index)["separator_positions"] == region["separator_positions"]
            for t, y in T.items()
            if y is Label.FAIL
        ),
        fmin_relationship=dict(
            frozen_serialized_fmin=fmin,
            fmin_is_prefix=row["serialized"].startswith(fmin),
            input_is_prefix=fmin.startswith(row["serialized"]),
            common_prefix_length=common,
            missing_position_vs_common_prefix="inside"
            if index < common
            else "at_end"
            if index == common
            else "beyond",
        ),
    )
    return row


def rejection_summary(rows):
    missing = [r for r in rows if r["trace"]["reason"] == "missing_transition"]
    reasons = Counter(r["trace"]["reason"] for r in rows)
    for reason in ("missing_transition", "non_accepting_final_state", "all_pass_oracle"):
        reasons.setdefault(reason, 0)
    return dict(
        total_false_pass=len(rows),
        reasons=dict(reasons),
        completely_unseen_character=sum(not r["rejected_char_seen_anywhere_training"] for r in missing),
        known_character_missing_from_state=sum(r["rejected_char_seen_anywhere_training"] for r in missing),
        regions=dict(Counter(r["rejection_region"]["region"] for r in missing)),
        extended_prefix_absent_from_all_training=sum(
            r["prefix_coverage"]["all"]["extended_prefix_count"] == 0 for r in missing
        ),
        extended_prefix_absent_from_fail_training=sum(
            r["prefix_coverage"]["fail"]["extended_prefix_count"] == 0 for r in missing
        ),
        before_separator=sum(r["rejection_region"]["region"] == "component_1" for r in missing),
        at_separator=sum(r["rejection_region"]["region"] == "separator" for r in missing),
        after_separator=sum(
            r["rejection_region"]["region"].startswith("component_")
            and r["rejection_region"]["region"] != "component_1"
            for r in missing
        ),
    )


def _dfa_snapshot(od):
    if od.dfa is None:
        return None
    return {
        name: dict(
            final=s.isFinal(),
            transitions={c: t if t == "self" else t.name for c, t in (s.getTransitions() or {}).items()},
        )
        for name, s in od.dfa.get_state_list().items()
    }


def diagnose_saved_lcs(source, subject):
    """Fail closed on artifact, reconstruction, or representation discrepancies."""
    import inspect
    from ..io import read_jsonl, evidence_digest, json_value
    from ..models import LabelledTest, training_set
    from ..grammar2fix.serialization import Serialization

    def require(value, message):
        if not value:
            raise ConfigurationError(message)

    expected = LCS_FALSE_PASS_COUNTS[subject]
    folder = source / subject
    saved = read_json(folder / "diagnostic.json")
    e = load_evidence(folder / "baseline")
    require(saved["subject"] == e.metadata["subject"] == subject, "Evidence subject mismatch")
    require(saved["run"]["outcome"] == "completed", "Source diagnostic did not complete")
    require(
        saved["context"] == json_value(dict(f=e.context.f, fmin=e.context.fmin)), "Saved context mismatch"
    )
    require(saved["provenance"]["evidence_sha256"] == evidence_digest(e.T), "Evidence fingerprint mismatch")
    original_T = evidence_digest(e.T)
    cases = read_jsonl(folder / "cases.jsonl")
    suite = training_set(LabelledTest(tuple(r["input"]), Label(r["true_label"])) for r in cases)
    require(
        len(cases) == len(suite) == saved["validation"]["held_out_size"], "Held-out artifact size mismatch"
    )
    require(not (set(suite) & set(e.T)), "Held-out/Tclean overlap")
    require(set(suite.values()) == {Label.PASS, Label.FAIL}, "Held-out suite is not two-class")
    require(
        label_counts(suite)["true_pass"] == saved["validation"]["true_pass"]
        and label_counts(suite)["true_fail"] == saved["validation"]["true_fail"],
        "Held-out labels mismatch",
    )
    od, observed = observed_build(e.T, e.context)
    require(observed["orientation_verified"], "Wrong learner label orientation")
    consistency = context_consistency(e, od, observed)
    require(consistency["passed"], "f/fmin context inconsistency")
    training, _ = prediction_statistics(od, e.T)
    require(training["accuracy"] == 1 and training == saved["training"], "OD reconstruction mismatch")
    require(dfa_structure(od) == saved["dfa"], "DFA structure mismatch")
    og = CompleteOracle(read_json(folder / "baseline/complete_oracle.json"), e.context)
    od_metrics, og_metrics, current = compare_held_out(od, og, suite)
    require(
        od_metrics == saved["od_held_out"] and og_metrics == saved["og_held_out"], "Stored metric mismatch"
    )
    require(
        json_value(sorted(current, key=lambda r: r["input"])) == sorted(cases, key=lambda r: r["input"]),
        "Per-case prediction/serialization/rejection artifact inconsistency",
    )
    live = read_labels(folder / "baseline/upstream_predictions.jsonl")
    require(all(og(x) == y for x, y in live.items()), "Complete oracle export mismatch")
    false_pass = [
        tuple(r["input"])
        for r in current
        if r["true_label"] is Label.FAIL and r["od_prediction"] is Label.PASS
    ]
    require(len(false_pass) == expected, "False-Pass count differs from verified diagnostic")
    representation = serialization_checks(e.context, e.T, suite, false_pass)
    require(
        getattr(e.context.serialize, "__func__", None) is Serialization.serialize
        and getattr(e.context.deserialize, "__func__", None) is Serialization.deserialize,
        "Unexpected codec",
    )
    codec = e.context.serialize.__self__
    require(codec.arity == 2 and e.context.multiple_inputs, "Unexpected LCS arity")
    before = _dfa_snapshot(od)
    rows = [dict(subject=subject, **analyse_false_pass(od, e.T, x, og(x))) for x in sorted(false_pass)]
    require(
        before == _dfa_snapshot(od) and original_T == evidence_digest(e.T), "Diagnostic modified OD or Tclean"
    )
    reproducible = all(
        r["trace"] == dfa_rejection(od, tuple(r["input"]), full_path=True)
        and r["trace"]["reason"] in {"missing_transition", "non_accepting_final_state", "all_pass_oracle"}
        for r in rows
    )
    conditions = dict(
        A=training["accuracy"] == 1,
        B=not set(suite) & set(e.T) and len(set(suite.values())) == 2,
        C=og_metrics["fail_metrics"]["recall"] == 1 and od_metrics["fail_metrics"]["recall"] == 0,
        D=reproducible,
        E=all(g["failed"] == 0 for g in representation["round_trip"].values()),
        F=representation["injectivity"]["collision_count"] == 0,
        G=representation["restrictions"]["invalid"] == 0,
        H=observed["orientation_verified"],
        I=consistency["passed"],
    )
    paths = [
        folder / name
        for name in [
            "diagnostic.json",
            "cases.jsonl",
            "baseline/context.json",
            "baseline/evidence.jsonl",
            "baseline/manifest.json",
            "baseline/complete_oracle.json",
            "baseline/provenance.jsonl",
            "baseline/upstream_predictions.jsonl",
        ]
    ]
    identity = {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    step5 = dict(
        kind=KIND,
        subject=subject,
        training=training,
        context=consistency,
        od_held_out=od_metrics,
        og_held_out=og_metrics,
        false_pass_count=len(rows),
        rejection_summary=rejection_summary(rows),
        source_artifacts_sha256=identity,
        evidence_unchanged=True,
        dfa_unchanged=True,
        baseline_rerun=False,
        observations="Read-only path and training coverage observations; no causal attribution to RPNI or fmin.",
    )
    step6 = dict(
        kind=KIND,
        subject=subject,
        **representation,
        serializer="string_isonoise.grammar2fix.serialization.Serialization.serialize",
        deserializer="string_isonoise.grammar2fix.serialization.Serialization.deserialize",
        arity=codec.arity,
        encoding="Components joined by literal underscore; split on underscore",
        ambiguity_restriction="Underscore forbidden inside each multi-input component",
        allowed_characters=codec.allowed_characters,
        codec_source_sha256=hashlib.sha256(inspect.getsource(Serialization).encode()).hexdigest(),
        learner_source_sha256=hashlib.sha256(inspect.getsource(build_pta_rpni_candidate).encode()).hexdigest(),
        label_orientation=observed,
        context=consistency,
        status="PASS" if all(conditions[k] for k in "EFGHI") else "FAIL",
    )
    return step5, step6, rows, conditions


def run_lcs_path_diagnosis(source, output):
    if output.exists() and any(output.iterdir()):
        raise ConfigurationError("Choose a fresh Step 5/6 output directory")
    summary = dict(kind=KIND, source=str(source.resolve()), subjects={}, READY_FOR_STEP_7=False)
    all_rows = []
    for subject in LCS_FALSE_PASS_COUNTS:
        try:
            step5, step6, rows, conditions = diagnose_saved_lcs(source, subject)
        except Exception as exc:
            failure = dict(
                kind=KIND,
                subject=subject,
                status="FAIL",
                failure_type=type(exc).__name__,
                reason=str(exc),
                READY_FOR_STEP_7=False,
            )
            write_json(output / subject / "failure.json", failure)
            summary["subjects"][subject] = failure
            break  # No design conclusion from discrepant artifacts.
        write_json(output / subject / "step5.json", step5)
        write_json(output / subject / "step6.json", step6)
        write_jsonl(output / subject / "false_pass_traces.jsonl", rows)
        summary["subjects"][subject] = dict(
            conditions=conditions, step6=step6["status"], READY_FOR_STEP_7=all(conditions.values())
        )
        all_rows.extend(rows)
    summary["rejection_summary"] = rejection_summary(all_rows)
    summary["READY_FOR_STEP_7"] = len(summary["subjects"]) == 2 and all(
        r["READY_FOR_STEP_7"] for r in summary["subjects"].values()
    )
    write_json(output / "summary.json", summary)
    return summary
