"""Development diagnostics: actual pinned BG, transparent observation and fixed data."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from string_isonoise import GRAMMAR2FIX_COMMIT
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.evaluation.pta_rpni_candidate import build_pta_rpni_candidate
from string_isonoise.evaluation import bg_candidate as bg
from string_isonoise.grammar2fix.complete_oracle import load_parser
from string_isonoise.grammar2fix.dfa_adapter import load_dfa
from string_isonoise.io import evidence_digest, json_value, read_json, read_jsonl, write_json, write_jsonl
from string_isonoise.models import Label

P, F = Label.PASS, Label.FAIL


@pytest.fixture
def fixed():
    context = Grammar2FixContext.from_input(("a",), "a")
    T = {("a",): F, ("ab",): F, ("ac",): F, ("b",): P, ("c",): P}
    return T, context


def test_uses_actual_bg_constructor_and_preserves_training(fixed):
    T, ctx = fixed
    before = deepcopy(T)
    current = build_pta_rpni_candidate(T, ctx)
    candidate, audit = bg.audited_build(bg.build_bg_candidate, T, ctx)
    assert type(candidate.parser) is load_parser()
    assert candidate.parser.getfmin_assignment() == [["a"]]
    assert candidate.parser.get_neg_fmin_assignment() == []
    assert any(name == "__generalize_dfa" and path.endswith("DFAparser.py") for path, name in audit["calls"])
    assert any(name == "conv_rpni_merge" for _, name in audit["calls"])
    assert any(name == "gen_dfa" for _, name in audit["calls"])
    assert audit["query_free"] and audit["subject_executions"] == 0 and T == before
    assert bg.graph_state(current) == bg.graph_state(build_pta_rpni_candidate(T, ctx))
    assert candidate.dfa is not current.dfa
    assert candidate.parser.getfmin() == ctx.fmin


def test_multiple_input_assignment_excludes_separator():
    ctx = Grammar2FixContext.from_input(("ab", "a"), "ab_a")
    candidate = bg.build_bg_candidate({ctx.f: F, ("b", "b"): P}, ctx)
    assert candidate.parser.getfmin_assignment() == [["a", "b"]]
    assert candidate(ctx.f) is F


def test_audit_blocks_label_calls_and_execution(fixed):
    T, ctx = fixed

    from string_isonoise.oracle.trusted_oracle import QuixBugsOracle

    def unsafe(*args):
        QuixBugsOracle.run(None, "buggy", ("test",))

    with pytest.raises(AssertionError, match="must not query"):
        bg.audited_build(unsafe, T, ctx)
    with bg.fixed_data_only(), pytest.raises(AssertionError, match="must not query"):
        bg.subprocess.Popen(["false"])


def random_parser():
    # Explicit synthetic graph reaches the original parser's random fallback:
    # unknown 'z' can go through literal b (final) or c (non-final).
    DFA = load_dfa()
    dfa = DFA()
    state_type = type(dfa.get_start_state())
    start = dfa.get_start_state()
    final = state_type("final", isFinal=True)
    nonfinal = state_type("nonfinal")
    start.setTransitions({"b": final, "c": nonfinal})
    dfa.set_state_list({"S": start, "final": final, "nonfinal": nonfinal})
    ctx = Grammar2FixContext.from_input(("a",), "a")
    return bg.BGCandidate(ctx, load_parser()([["a"]], dfa, "a", False))


def test_repeated_prediction_observer_preserves_rng_semantics():
    candidate = random_parser()
    with bg.seeded_prediction(17):
        expected = [candidate(("z",)) for _ in range(50)]
    with bg.seeded_prediction(17), bg.observe_choices() as events:
        observed = [candidate(("z",)) for _ in range(50)]
    assert observed == expected and set(observed) == {P, F}
    assert len(events) == 50 and all(e["line"] == 214 for e in events)
    original = np.random.get_state()
    report = bg.prediction_stability(candidate, [("z",)], seeds=(0, 17), repeats=50)
    after = np.random.get_state()
    assert original[0] == after[0] and np.array_equal(original[1], after[1])
    assert original[2:] == after[2:]
    assert report["classification"] == "SEEDED_REPRODUCIBLE"
    assert report["same_seed_reproduced"] and report["unstable_cases"] == 1
    assert report["graph_unchanged"]


def test_trace_delegates_to_original_symbolic_parser(fixed):
    T, ctx = fixed
    candidate = bg.build_bg_candidate(T, ctx)
    with bg.seeded_prediction(17):
        expected = candidate(("az",))
    with bg.seeded_prediction(17):
        trace = bg.trace_candidate(candidate, ("az",))
    assert trace["prediction"] is expected
    assert trace["path"][0]["transition_symbol"] == "all_fmin1"
    with bg.seeded_prediction(17):
        random_trace = bg.trace_candidate(random_parser(), ("z",))
    assert len(random_trace["random_choices"]) == 1
    assert random_trace["path"][0]["transition_symbol"] in {"b", "c"}


def test_arbitrary_and_pseudolabel_variants(fixed):
    T, ctx = fixed
    old = dict(T)
    current = build_pta_rpni_candidate(T, ctx)
    variants = bg.tx_variants(T, ctx, current)
    temporary = variants[-1]
    assert temporary[0] == "D_temporary"
    assert temporary[2]["pseudo_label"] is current(temporary[2]["neighbour"])
    assert temporary[2]["target"] not in temporary[1]
    assert all(ctx.f in Tx for _, Tx, _ in variants)
    assert variants == bg.tx_variants(T, ctx, current)
    report = bg.check_variants(T, ctx, current, [])
    assert len(report) == 4 and all(r["construction_success"] for r in report)
    assert all(r["graph_rebuild_identical"] and r["audit"]["query_free"] for r in report)
    assert report[-1]["output_can_predict"] and T == old


def test_temporary_overlap_is_reported_not_resampled(fixed):
    T, ctx = fixed
    od = build_pta_rpni_candidate(T, ctx)
    neighbour = bg.tx_variants(T, ctx, od)[-1][2]["neighbour"]
    variant = bg.tx_variants(T, ctx, od, {neighbour})[-1]
    assert variant[1] is None and "overlaps" in variant[2]["not_tested"]


def test_metrics_and_comparison_use_truth_not_og(fixed):
    _, ctx = fixed
    suite = {("x",): P, ("y",): F}
    old_metrics, old = bg.prediction_statistics(lambda x: P, suite)
    new_metrics, new = bg.prediction_statistics(lambda x: F, suite)
    delta = bg.metric_delta(old_metrics, new_metrics)
    assert new_metrics["accuracy"] == 0.5
    assert new_metrics["fail_metrics"]["precision"] == 0.5
    assert new_metrics["fail_metrics"]["recall"] == 1
    assert new_metrics["fail_metrics"]["f1"] == 2 / 3
    assert delta["pass_metrics"]["recall"] == -1
    rows = [dict(input=x, true_label=y.value, od_prediction="Pass", og_prediction="Fail")
            for x, y in suite.items()]
    cases = bg.compare_cases(ctx, rows, old, new)
    assert cases[0]["candidate_correct"] is False and cases[0]["og_correct"] is False
    assert cases[1]["candidate_correct"] is True and cases[1]["change"] == "Pass -> Fail"


@pytest.fixture
def frozen_fixture(tmp_path, monkeypatch, fixed):
    T, ctx = fixed
    subject = "lcs_length"
    folder = tmp_path / "source" / subject
    e = SimpleNamespace(T=T, context=ctx, metadata={"subject": subject})
    monkeypatch.setattr(bg, "load_evidence", lambda path: e)
    suite = {("aaz",): F, ("zz",): P}
    current = build_pta_rpni_candidate(T, ctx)
    training, _ = bg.prediction_statistics(current, T)
    held, predictions = bg.prediction_statistics(current, suite)
    rows = [dict(input=x, serialized=ctx.serialize(x), true_label=y,
                 od_prediction=predictions[x], og_prediction=y,
                 od_correct=predictions[x] is y, og_correct=True) for x, y in suite.items()]
    write_jsonl(folder / "cases.jsonl", rows)
    write_json(folder / "diagnostic.json", dict(
        subject=subject, grammar2fix_commit=GRAMMAR2FIX_COMMIT,
        run={"outcome": "completed"}, context={"f": ctx.f, "fmin": ctx.fmin},
        provenance={"evidence_sha256": evidence_digest(T)}, training=training, od_held_out=held,
        validation={"held_out_size": 2, "true_pass": 1, "true_fail": 1},
    ))
    return tmp_path / "source", e, suite


def test_frozen_loading_deterministic_and_rejects_overlap(frozen_fixture):
    source, _, _ = frozen_fixture
    first = bg.load_frozen(source, "lcs_length")
    second = bg.load_frozen(source, "lcs_length")
    assert first == second
    rows = read_jsonl(source / "lcs_length/cases.jsonl")
    rows[0]["input"] = ["a"]
    write_jsonl(source / "lcs_length/cases.jsonl", rows)
    with pytest.raises(AssertionError, match="overlap"):
        bg.load_frozen(source, "lcs_length")


def test_evaluation_has_no_validation_leak_and_does_not_modify_T(
    tmp_path, monkeypatch, frozen_fixture
):
    source, e, suite = frozen_fixture
    before = deepcopy(e.T)
    original = bg.build_bg_candidate
    calls = []

    def candidate(T, context):
        assert not set(T) & set(suite)
        calls.append(dict(T))
        return original(T, context)

    monkeypatch.setattr(bg, "build_bg_candidate", candidate)
    original_stability = bg.prediction_stability
    monkeypatch.setattr(bg, "prediction_stability", lambda oracle, inputs: original_stability(
        oracle, inputs, seeds=(0, 17), repeats=5
    ))
    original_timings = bg.build_timings
    monkeypatch.setattr(bg, "build_timings", lambda T, ctx: original_timings(T, ctx, repetitions=2))
    out = tmp_path / "out"
    result = bg.evaluate_subject(source, "lcs_length", out)
    assert result["query_free"] and result["arbitrary_tx_success"] and calls
    assert e.T == before
    cases = read_jsonl(out / "cases.jsonl")
    assert {tuple(r["input"]) for r in cases} == set(suite)
    assert all(r["candidate_correct"] == (r["bg_prediction"] == r["true_label"]) for r in cases)
    assert read_json(out / "data_identity.json")["Tclean_sha256"] == evidence_digest(before)
    assert all(r["bg_prediction"] != r["true_label"] for r in read_jsonl(out / "training_misclassified.jsonl"))
    assert json_value(result["training"]) == read_json(out / "training_metrics.json")


def test_no_fail_retains_current_boundary(fixed):
    _, ctx = fixed
    candidate = bg.build_bg_candidate({("b",): P}, ctx)
    assert candidate.parser is None and candidate(("a",)) is P


def test_production_entry_point_not_rebound():
    from string_isonoise.core import detection_oracle
    assert detection_oracle.BuildDetectionOracle is detection_oracle.build_detection_oracle
    assert detection_oracle.BuildDetectionOracle is not bg.build_bg_candidate
    assert "bg_candidate" not in Path(detection_oracle.__file__).read_text()


def test_finalization_handles_isolated_upstream_module_without_rerunning():
    result = bg.completed_summary([{"query_free": True}])
    assert result["completed"]
    assert result["candidate_source"].endswith("DFA_Grammar/DFAparser.py")
    assert result["CANDIDATE_QUERY_FREE"] and not result["production_learner_replaced"]
