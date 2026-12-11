"""Step 7.6 development-only BG evaluation. Never wired into the production learner.

Construction uses only Tx/context. Saved validation/OG records enter evaluation only.
Observers delegate to the original pinned methods and never select transitions.
"""

from collections import Counter
from contextlib import contextmanager, ExitStack
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import os
from random import Random
import statistics
import subprocess
import sys
import time
from unittest.mock import patch

import numpy as np

from .. import GRAMMAR2FIX_COMMIT
from .pta_rpni_candidate import build_pta_rpni_candidate
from ..core.mutation import mutate_string
from ..core.trusted_set import general_inputs
from ..grammar2fix.complete_oracle import load_parser
from ..grammar2fix.dfa_adapter import load_dfa, upstream_root, verify_upstream
from ..grammar2fix.evidence_loader import load_evidence
from ..io import evidence_digest, json_value, read_json, read_jsonl, write_json, write_jsonl
from ..models import Label, LabelledTest, training_set
from .clean_diagnostics import dfa_rejection, dfa_structure, prediction_statistics

SUBJECTS = ("lcs_length", "longest_common_subsequence", "is_valid_parenthesization")
PRIMARY_SEED = 17
STABILITY_SEEDS = (0, 17, 42)
REPETITIONS = 50
BUILD_REPETITIONS = 5
MUTATION_SEED = 7601


@dataclass(frozen=True)
class BGCandidate:
    """An isolated wrapper around the actual pinned BG parser, never complete OG."""

    context: object
    parser: object | None

    @property
    def dfa(self):
        return None if self.parser is None else self.parser.getDFA()

    def __call__(self, x):
        serialized = self.context.serialize(x)
        accepts = self.parser is not None and self.parser.isAccepting(serialized)
        return Label.FAIL if accepts else Label.PASS


def build_bg_candidate(T, context):
    """Same basic learner, followed by exactly the upstream BG constructor.

    No-Fail evidence retains the existing all-Pass convention (no BG graph).
    No CCF assignment expansion, HSC probes, GE state, or RNG rule is introduced.
    """
    basic = build_pta_rpni_candidate(T, context)
    if basic.dfa is None:
        return BGCandidate(context, None)
    characters = Counter(context.fmin)
    if context.multiple_inputs:
        del characters["_"]
    parser = load_parser()(
        [list(characters)], deepcopy(basic.dfa), context.fmin, context.multiple_inputs
    )
    return BGCandidate(context, parser)


def graph_state(oracle):
    if oracle.dfa is None:
        return {"states": {}, "start": None}
    result = {
        "start": oracle.dfa.get_start_state().name,
        "states": {
            name: {
                "final": state.isFinal(),
                "transitions": None if state.getTransitions() is None else {
                    c: target if target == "self" else target.name
                    for c, target in state.getTransitions().items()
                },
            }
            for name, state in oracle.dfa.get_state_list().items()
        },
    }
    if isinstance(oracle, BGCandidate):
        result.update(
            fmin=oracle.parser.getfmin(),
            assignment=oracle.parser.getfmin_assignment(),
            negative_assignment=oracle.parser.get_neg_fmin_assignment(),
        )
    return result


def fingerprint(value):
    return hashlib.sha256(json.dumps(json_value(value), sort_keys=True).encode()).hexdigest()


@contextmanager
def seeded_prediction(seed):
    """Seed the upstream NumPy global RNG for diagnostics, restoring caller state."""
    state = np.random.get_state()
    np.random.seed(seed)
    try:
        yield
    finally:
        np.random.set_state(state)


@contextmanager
def fixed_data_only():
    """Fail closed if the diagnostic attempts the known execution/label paths."""
    from ..grammar2fix import baseline
    from ..oracle.trusted_oracle import QuixBugsOracle

    def forbidden(*args, **kwargs):
        raise AssertionError("Step 7.6 must not query, execute subjects, or rerun a baseline")

    with (
        patch.object(QuixBugsOracle, "run", forbidden),
        patch.object(QuixBugsOracle, "__call__", forbidden),
        patch.object(baseline, "export_evidence", forbidden),
        patch.object(subprocess, "Popen", forbidden),
        patch.object(os, "system", forbidden),
    ):
        yield


def audited_build(builder, T, context):
    """Targeted, transparent method hooks plus execution guards and static closure.

    Avoid profiling every deepcopy call: the pinned PTA/RPNI/BG closure has been
    inspected and contains no trusted calls. Hooks establish which actual stages
    execute without instrumenting their inner algorithm or changing return values.
    """
    calls = []
    DFA, Parser = load_dfa(), load_parser()
    before = evidence_digest(T)

    def wrap(original):
        def observed(*args, **kwargs):
            calls.append((original.__code__.co_filename, original.__name__))
            return original(*args, **kwargs)
        return observed

    with fixed_data_only(), ExitStack() as stack:
        stack.enter_context(patch.object(DFA, "gen_dfa", wrap(DFA.gen_dfa)))
        stack.enter_context(patch.object(
            DFA, "conv_rpni_merge", classmethod(wrap(DFA.conv_rpni_merge.__func__))
        ))
        stack.enter_context(patch.object(Parser, "__init__", wrap(Parser.__init__)))
        stack.enter_context(patch.object(
            Parser, "_DFAparser__generalize_dfa", wrap(Parser._DFAparser__generalize_dfa)
        ))
        oracle = builder(T, context)
    assert evidence_digest(T) == before
    return oracle, {
        "query_free": True, "trusted_queries": 0, "subject_executions": 0,
        "evidence_unchanged": True, "calls": calls,
        "verification": "targeted original-method hooks + execution guards + pinned-source closure inspection",
    }


@contextmanager
def observe_choices():
    """Transparent observation of actual np.random.choice calls from DFAparser."""
    original = np.random.choice
    events = []

    def choose(*args, **kwargs):
        frame = sys._getframe(1)
        value = original(*args, **kwargs)
        if frame.f_code.co_name == "isAccepting" and frame.f_code.co_filename.endswith("DFAparser.py"):
            events.append({
                "line": frame.f_lineno, "state": frame.f_locals["state"].name,
                "character": frame.f_locals["chr"], "choices": list(args[0]), "selected": str(value),
            })
        return value

    with patch.object(np.random, "choice", choose):
        yield events


def trace_candidate(oracle, x):
    """Observe the actual parser's State.move calls; do not emulate its acceptance.

    The existing plain-DFA rejection helper is used separately for the old learner;
    literal State.move(input_char) would be incorrect for BG's symbolic grammar.
    """
    if oracle.dfa is None:
        return {"prediction": oracle(x), "reason": "all_pass_oracle", "path": [], "random_choices": []}
    state_type = type(oracle.dfa.get_start_state())
    original = state_type.move
    path = []

    def move(state, symbol):
        frame = sys._getframe(1)
        target = original(state, symbol)
        if frame.f_code.co_name == "isAccepting":
            path.append({
                "index": len(path), "character": frame.f_locals["chr"],
                "state_before": state.name, "transition_symbol": str(symbol),
                "next_state": None if target is None else target.name,
                "outgoing_symbols": sorted((state.getTransitions() or {}).keys()),
                "parser_line": frame.f_lineno,
            })
        return target

    with observe_choices() as choices, patch.object(state_type, "move", move):
        prediction = oracle(x)
    serialized = oracle.context.serialize(x)
    if prediction is Label.FAIL:
        reason = "accepted"
    elif path and path[-1]["next_state"] is None:
        reason = "missing_transition"
    elif len(path) < len(serialized):
        reason = "no_outgoing_transitions_before_input_end"
    else:
        reason = "non_accepting_final_state"
    return dict(prediction=prediction, reason=reason, path=path, random_choices=choices)


def load_frozen(source, subject):
    """Use saved labels, never regenerate validation or reevaluate full OG."""
    folder = source / subject
    evidence = load_evidence(folder / "baseline")
    saved = read_json(folder / "diagnostic.json")
    rows = read_jsonl(folder / "cases.jsonl")
    suite = training_set(LabelledTest(tuple(r["input"]), Label(r["true_label"])) for r in rows)
    assert saved["subject"] == evidence.metadata["subject"] == subject
    assert saved["grammar2fix_commit"] == GRAMMAR2FIX_COMMIT
    assert saved["run"]["outcome"] == "completed"
    assert saved["context"] == json_value(dict(f=evidence.context.f, fmin=evidence.context.fmin))
    assert evidence_digest(evidence.T) == saved["provenance"]["evidence_sha256"]
    assert len(rows) == len(suite) == saved["validation"]["held_out_size"]
    assert not (set(suite) & set(evidence.T)), "Validation/training overlap"
    for row in rows:
        assert evidence.context.serialize(tuple(row["input"])) == row["serialized"]
        assert row["od_correct"] == (row["od_prediction"] == row["true_label"])
        assert row["og_correct"] == (row["og_prediction"] == row["true_label"])
    assert sum(y is Label.PASS for y in suite.values()) == saved["validation"]["true_pass"]
    assert sum(y is Label.FAIL for y in suite.values()) == saved["validation"]["true_fail"]
    return evidence, saved, rows, suite


def metric_delta(current, candidate):
    return {
        "accuracy": candidate["accuracy"] - current["accuracy"],
        **{
            label: {m: candidate[label][m] - current[label][m] for m in ("precision", "recall", "f1")}
            for label in ("pass_metrics", "fail_metrics")
        },
    }


def compare_cases(context, rows, current, candidate):
    result = []
    for row in sorted(rows, key=lambda r: r["input"]):
        x = tuple(row["input"])
        truth = Label(row["true_label"])
        old, new, og = current[x], candidate[x], Label(row["og_prediction"])
        assert old.value == row["od_prediction"], "Current learner differs from saved predictions"
        result.append(dict(
            input=x, serialized=context.serialize(x), true_label=truth,
            current_od_prediction=old, bg_prediction=new, og_prediction=og,
            current_correct=old is truth, candidate_correct=new is truth, og_correct=og is truth,
            change="unchanged" if old is new else f"{old.value} -> {new.value}",
        ))
    return result


def prediction_stability(oracle, inputs, *, seeds=STABILITY_SEEDS, repeats=REPETITIONS):
    """Two identical-seed replays, no retraining or per-prediction seed reset."""
    before = fingerprint(graph_state(oracle))
    results = []
    for x in sorted(inputs):
        per_seed = []
        all_predictions = []
        total_calls = 0
        for seed in seeds:
            replays = []
            choice_replays = []
            for _ in range(2):
                with seeded_prediction(seed), observe_choices() as events:
                    predictions = [oracle(x).value for _ in range(repeats)]
                replays.append(predictions)
                choice_replays.append(events)
            replay_ok = replays[0] == replays[1] and choice_replays[0] == choice_replays[1]
            all_predictions.extend(replays[0])
            total_calls += len(choice_replays[0])
            per_seed.append(dict(
                seed=seed, predictions=replays[0], replay_predictions=replays[1],
                same_seed_reproduced=replay_ok, pass_count=replays[0].count("Pass"),
                fail_count=replays[0].count("Fail"), random_choice_calls=len(choice_replays[0]),
                choice_trace_sha256=fingerprint(choice_replays[0]),
                replay_choice_trace_sha256=fingerprint(choice_replays[1]),
                reached_lines=sorted({e["line"] for e in choice_replays[0]}),
                max_choice_count=max((len(e["choices"]) for e in choice_replays[0]), default=0),
            ))
        results.append(dict(
            input=x, repetitions_per_seed=repeats, seeds=list(seeds), replay_count=2,
            primary_repetition_count=len(all_predictions),
            total_prediction_calls_including_replay=2 * len(all_predictions),
            predicted_pass=all_predictions.count("Pass"), predicted_fail=all_predictions.count("Fail"),
            stable=len(set(all_predictions)) == 1,
            random_branch_reached=total_calls > 0, random_choice_calls=total_calls, per_seed=per_seed,
        ))
    assert fingerprint(graph_state(oracle)) == before
    triggered = any(r["random_branch_reached"] for r in results)
    replayed = all(s["same_seed_reproduced"] for r in results for s in r["per_seed"])
    classification = (
        "RANDOM_BRANCH_NOT_TRIGGERED_ON_TESTED_DATA" if not triggered else
        "SEEDED_REPRODUCIBLE" if replayed else "NONDETERMINISTIC"
    )
    return dict(
        classification=classification, graph_unchanged=True, same_seed_reproduced=replayed,
        random_branch_cases=sum(r["random_branch_reached"] for r in results),
        unstable_cases=sum(not r["stable"] for r in results), cases=results,
    )


def tx_variants(T, context, current, validation_inputs=()):
    eligible = general_inputs(T, context)
    if not eligible:
        raise ValueError("No non-trusted targets available")
    target = eligible[0]
    reduced = {x: y for x, y in T.items() if x != target}
    small = eligible[:3]
    variants = [
        ("A_full", dict(T), {}),
        ("B_remove_one", reduced, {"removed": [target]}),
        ("C_remove_three", {x: y for x, y in T.items() if x not in small}, {"removed": small}),
    ]
    # Use the existing Algorithm-2 mutator and unchanged OD pseudo-label operation,
    # without invoking Algorithm 1/2. Generate from T only; check overlap afterwards.
    neighbour = mutate_string(target, reduced, context, Random(MUTATION_SEED))
    if neighbour in validation_inputs:
        variants.append(("D_temporary", None, {"not_tested": "Neighbour overlaps frozen validation"}))
    else:
        label = current(neighbour)
        temporary = dict(reduced)
        temporary[neighbour] = label
        variants.append(("D_temporary", temporary, {
            "target": target, "neighbour": neighbour, "pseudo_label": label,
            "label_source": "unchanged current OD built from full Tclean", "mutation_seed": MUTATION_SEED,
        }))
    return variants


def check_variants(T, context, current, validation_inputs):
    before = evidence_digest(T)
    results = []
    for name, Tx, details in tx_variants(T, context, current, validation_inputs):
        row = dict(variant=name, **details)
        if Tx is None:
            results.append(dict(row, construction_success=False))
            continue
        assert not (set(Tx) & set(validation_inputs))
        row.update(size=len(Tx), evidence_sha256=evidence_digest(Tx))
        try:
            one, audit = audited_build(build_bg_candidate, Tx, context)
            two, _ = audited_build(build_bg_candidate, Tx, context)
            probe = details.get("target", context.f)
            with seeded_prediction(PRIMARY_SEED):
                prediction = one(probe)
            row.update(
                construction_success=True, required_state_available=True, audit=audit,
                graph_rebuild_identical=graph_state(one) == graph_state(two),
                output_can_predict=True, probe=probe, prediction=prediction,
                graph_sha256=fingerprint(graph_state(one)),
            )
        except Exception as exc:
            row.update(construction_success=False, exception_type=type(exc).__name__, exception=str(exc))
        results.append(row)
    assert evidence_digest(T) == before
    return results


def build_timings(T, context, repetitions=BUILD_REPETITIONS):
    """Same process, warm caches, alternating order; no prediction or tracing timed."""
    builders = {"current": build_pta_rpni_candidate, "bg": build_bg_candidate}
    durations = {name: [] for name in builders}
    for builder in builders.values():
        builder(T, context)
    for iteration in range(repetitions):
        for name in (("current", "bg") if iteration % 2 == 0 else ("bg", "current")):
            started = time.perf_counter()
            builders[name](T, context)
            durations[name].append(time.perf_counter() - started)
    return {
        "repetitions": repetitions, "warmup_per_learner": 1,
        "scope": "construction only; excludes prediction, profiling, loading saved data",
        **{name: {"seconds": values, "median_seconds": statistics.median(values),
                  "minimum_seconds": min(values), "maximum_seconds": max(values)}
           for name, values in durations.items()},
    }


def evaluate_subject(source, subject, output):
    evidence, saved, rows, suite = load_frozen(source, subject)
    T, context = evidence.T, evidence.context
    before = evidence_digest(T)
    with fixed_data_only():
        print("  frozen data loaded; building primary models", flush=True)
        current, current_audit = audited_build(build_pta_rpni_candidate, T, context)
        candidate, candidate_audit = audited_build(build_bg_candidate, T, context)
        old_train, old_train_preds = prediction_statistics(current, T)
        assert old_train == saved["training"]
        with seeded_prediction(PRIMARY_SEED):
            new_train, new_train_preds = prediction_statistics(candidate, T)
        old_held, old_preds = prediction_statistics(current, suite)
        assert old_held == saved["od_held_out"]
        with seeded_prediction(PRIMARY_SEED):
            new_held, new_preds = prediction_statistics(candidate, suite)
        cases = compare_cases(context, rows, old_preds, new_preds)
        train_metrics = dict(current=old_train, bg=new_train, delta=metric_delta(old_train, new_train),
                             training_label_violations=sum(new_train_preds[x] != y for x, y in T.items()))
        held_metrics = dict(current=old_held, bg=new_held, delta=metric_delta(old_held, new_held),
                            auxiliary_pass_only=subject == "is_valid_parenthesization",
                            fail_metrics_interpretable=any(y is Label.FAIL for y in suite.values()))
        traces = []
        # Same seed and sorted whole-suite call order as the primary metrics.
        with seeded_prediction(PRIMARY_SEED):
            for x in sorted(suite):
                trace = trace_candidate(candidate, x)
                assert trace["prediction"] is new_preds[x]
                if suite[x] is Label.FAIL and old_preds[x] is Label.PASS:
                    row = next(r for r in rows if tuple(r["input"]) == x)
                    traces.append(dict(
                        input=x, serialized=context.serialize(x), true_label=suite[x],
                        current_od_prediction=old_preds[x], bg_prediction=new_preds[x],
                        og_prediction=row["og_prediction"],
                        classification="fixed_by_BG" if new_preds[x] is Label.FAIL else "still_false_pass",
                        current_trace=dfa_rejection(current, x, full_path=True), bg_trace=trace,
                    ))
        print("  primary predictions complete; checking stability", flush=True)
        stability = {
            "protocol": dict(seeds=STABILITY_SEEDS, repetitions_per_input_per_seed=REPETITIONS,
                             identical_seed_replays=2, oracle_retrained=False),
            "training": prediction_stability(candidate, T),
            "held_out": prediction_stability(candidate, suite),
        }
        print("  stability complete; rebuilding Tx variants", flush=True)
        variants = check_variants(T, context, current, suite)
        print("  Tx variants complete; timing uninstrumented builds", flush=True)
        timings = build_timings(T, context)
        assert evidence_digest(T) == before
    for name, data in (
        ("training_metrics", train_metrics), ("held_out_metrics", held_metrics),
        ("prediction_stability", stability), ("arbitrary_tx", variants), ("construction_cost", timings),
        ("construction_audit", {"current": current_audit, "bg": candidate_audit}),
        ("dfa_structure", {"current": dfa_structure(current), "bg": dfa_structure(candidate)}),
        ("graphs", {"current": graph_state(current), "bg": graph_state(candidate)}),
        ("data_identity", {"Tclean_sha256": before, "held_out_sha256": evidence_digest(suite),
                           "context": saved["context"], "multiple_inputs": context.multiple_inputs,
                           "source": str(source / subject), "development_pilot": True}),
    ):
        write_json(output / f"{name}.json", data)
    write_jsonl(output / "cases.jsonl", cases)
    write_jsonl(output / "prior_false_pass.jsonl", traces)
    write_jsonl(output / "training_cases.jsonl", [dict(
        input=x, serialized=context.serialize(x), true_label=y,
        current_od_prediction=old_train_preds[x], bg_prediction=new_train_preds[x],
        current_correct=old_train_preds[x] is y, candidate_correct=new_train_preds[x] is y,
    ) for x, y in sorted(T.items())])
    write_jsonl(output / "training_misclassified.jsonl", [dict(
        input=x, serialized=context.serialize(x), true_label=y, bg_prediction=new_train_preds[x],
    ) for x, y in sorted(T.items()) if new_train_preds[x] is not y])
    return dict(
        subject=subject, training=train_metrics, held_out=held_metrics,
        prior_false_pass=len(traces), fixed_by_BG=sum(r["classification"] == "fixed_by_BG" for r in traces),
        query_free=candidate_audit["query_free"],
        arbitrary_tx_success=all(v["construction_success"] for v in variants),
        training_stability={k: v for k, v in stability["training"].items() if k != "cases"},
        held_out_stability={k: v for k, v in stability["held_out"].items() if k != "cases"},
        construction_cost=timings, evidence_unchanged=evidence_digest(T) == before,
    )


def run_development(source, output):
    verify_upstream()
    load_parser()  # Load unchanged code before timed/guarded work.
    results = []
    for subject in SUBJECTS:
        print(f"Evaluating development subject {subject}", flush=True)
        results.append(evaluate_subject(source, subject, output / subject))
        write_json(output / "summary.json", dict(development_only=True, subjects=results, completed=False))
    summary = completed_summary(results)
    write_json(output / "summary.json", summary)
    return summary


def completed_summary(results):
    """Finalize already computed subject records without rerunning models."""
    return dict(
        step="7.6", development_only=True, completed=True, grammar2fix_commit=GRAMMAR2FIX_COMMIT,
        upstream_path=str(upstream_root()), candidate_source=load_parser().__init__.__code__.co_filename,
        candidate_definition="PTA + modified-RPNI + original DFAparser constructor with fixed F_A",
        primary_prediction_seed=PRIMARY_SEED, subjects=results,
        CANDIDATE_QUERY_FREE=all(r["query_free"] for r in results),
        production_learner_replaced=False, full_grammar2fix_rerun=False,
        trusted_program_execution=False, og_reference="saved held-out comparison rows only",
    )
