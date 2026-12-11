"""Synthetic diagnostics tests; real four-subject campaign is an experiment."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.evaluation.pta_rpni_candidate import PTARPNICandidate, build_pta_rpni_candidate
from string_isonoise.evaluation import clean_diagnostics as diagnostic
from string_isonoise.exceptions import OracleExecutionTimeout, UpstreamError
from string_isonoise.grammar2fix.baseline_worker import bounded_driver_test
from string_isonoise.grammar2fix.dfa_adapter import load_dfa
from string_isonoise.io import read_json, read_jsonl, write_json, write_jsonl, evidence_rows
from string_isonoise.models import Label
from pathlib import Path

P, F = Label.PASS, Label.FAIL


def test_counts_and_training_predictions():
    training = {("a",): F, ("b",): P, ("c",): P}
    metrics, predictions = diagnostic.prediction_statistics(lambda x: P, training)
    assert diagnostic.label_counts(training) == dict(size=3, true_pass=2, true_fail=1)
    assert metrics["predicted_pass"] == 3 and metrics["predicted_fail"] == 0
    assert metrics["accuracy"] == 2 / 3 and metrics["fail_metrics"]["recall"] == 0
    assert metrics["pass_metrics"]["recall"] == 1 and metrics["one_class_collapse"]
    assert predictions == {x: P for x in training}


@pytest.mark.parametrize(
    "validation", [{("a",): F}, {("a",): F, ("b",): P}, {("a",): F, ("b",): P, ("c",): F}]
)
def test_overlap_class_coverage_and_immutability(validation):
    training = {("a",): F}
    before = deepcopy((training, validation))
    report, held = diagnostic.validation_population(validation, training)
    assert report["original_size"] == len(validation)
    assert report["original_true_fail"] == sum(y is F for y in validation.values())
    assert report["overlap_removed"] == 1 and ("a",) not in held
    assert report["validation_two_class"] == (len(validation) == 3)
    assert report["reasons"] == ([] if len(validation) == 3 else ["insufficient_two_class_validation"])
    assert (training, validation) == before
    assert set(held).isdisjoint(training)


def test_independent_oracles_and_cases():
    context = Grammar2FixContext.from_input(("a",), "a")
    od = PTARPNICandidate(context)  # Predicts only Pass.
    suite = {("b",): P, ("c",): F}
    od_metrics, og_metrics, cases = diagnostic.compare_held_out(od, suite.__getitem__, suite)
    assert od_metrics["accuracy"] == 0.5 and od_metrics["one_class_collapse"]
    assert og_metrics["accuracy"] == 1 and not og_metrics["one_class_collapse"]
    assert cases == [
        dict(
            input=("b",),
            serialized="b",
            true_label=P,
            od_prediction=P,
            og_prediction=P,
            od_correct=True,
            og_correct=True,
        ),
        dict(
            input=("c",),
            serialized="c",
            true_label=F,
            od_prediction=P,
            og_prediction=F,
            od_correct=False,
            og_correct=True,
            dfa_rejection=dict(serialized="c", reason="all_pass_oracle"),
        ),
    ]
    assert diagnostic.compare_held_out(od, suite.__getitem__, {}) == (None, None, [])


def test_dfa_reasons_and_structure_are_read_only():
    context = Grammar2FixContext.from_input(("ab",), "ab")
    dfa = load_dfa()()
    dfa.gen_dfa(["ab"])
    od = PTARPNICandidate(context, dfa)
    inputs = [("ab",), ("ac",), ("a",)]
    before = [od(x) for x in inputs]
    states_before = [s.get_info() for s in dfa.get_state_list().values()]
    assert diagnostic.dfa_rejection(od, inputs[0])["reason"] == "accepted"
    missing = diagnostic.dfa_rejection(od, inputs[1])
    assert missing["reason"] == "missing_transition"
    assert missing["character_index"] == 1 and missing["character"] == "c"
    assert missing["current_state"] is not None
    assert diagnostic.dfa_rejection(od, inputs[2])["reason"] == "non_accepting_final_state"
    assert diagnostic.dfa_structure(od)["transitions"] == 2
    assert diagnostic.dfa_structure(od)["accepting_states"] == 1
    assert [od(x) for x in inputs] == before
    assert [s.get_info() for s in dfa.get_state_list().values()] == states_before
    assert diagnostic.dfa_structure(PTARPNICandidate(context))["states"] == 0
    assert diagnostic.dfa_structure(PTARPNICandidate(context, object()))["states"] is None


@pytest.fixture
def mocked_pipeline(monkeypatch):
    context = Grammar2FixContext.from_input(("a",), "a")
    training = {("a",): F, ("b",): P}
    validation = {("a",): F, ("bb",): P, ("cc",): F}
    evidence = SimpleNamespace(
        T=training, context=context, provenance=(), manifest={"evidence_sha256": "fixture"}
    )
    monkeypatch.setattr(diagnostic, "benchmark_identity", lambda *a: {"fixture": True})
    monkeypatch.setattr(diagnostic, "load_evidence", lambda *a: evidence)
    monkeypatch.setattr(diagnostic, "validation_suite", lambda *a, **k: validation)
    monkeypatch.setattr(diagnostic, "CompleteOracle", lambda *a: validation.__getitem__)

    def export(**kwargs):
        assert kwargs.get("online_rate", 0) == 0
        assert kwargs["oracle_timeout"] == 2 and kwargs["timeout"] == 10
        write_json(kwargs["output"] / "complete_oracle.json", {})
        write_jsonl(kwargs["output"] / "upstream_predictions.jsonl", evidence_rows(validation))

    monkeypatch.setattr(diagnostic, "export_evidence", export)
    return training, validation


def test_campaign_no_training_leak_no_algorithm_no_noise(tmp_path, monkeypatch, mocked_pipeline):
    from string_isonoise.core import algorithm
    from string_isonoise.experiment import runner, noise_injection

    def forbidden(*a, **k):
        pytest.fail("Diagnostic must never execute Algorithm 1 or inject noise")

    monkeypatch.setattr(algorithm, "string_isonoise", forbidden)
    monkeypatch.setattr(runner, "string_isonoise", forbidden)
    for name in ("inject_noise", "apply_manifest", "plan_noise"):
        monkeypatch.setattr(noise_injection, name, forbidden)
    for name in ("apply_manifest", "plan_noise"):
        monkeypatch.setattr(runner, name, forbidden)
    training, validation = mocked_pipeline
    before = deepcopy(mocked_pipeline)
    builds = []

    def build(T, context):
        builds.append(dict(T))
        assert T == before[0] and not ({("bb",), ("cc",)} & set(T))
        return build_pta_rpni_candidate(T, context)

    monkeypatch.setattr(diagnostic, "build_pta_rpni_candidate", build)
    config = load_config(Path("config/subjects.yaml"))
    summary = diagnostic.run_campaign(config, tmp_path, tmp_path / "output", 17, 10, 2)
    assert len(summary["subjects"]) == len(builds) == 4
    assert all(r["outcome"] == "completed" for r in summary["subjects"])
    assert mocked_pipeline == before
    assert all(name in diagnostic.summary_table(summary) for name in config["candidate_subjects"])
    for name in config["candidate_subjects"]:
        folder = tmp_path / "output" / name
        report = read_json(folder / "diagnostic.json")
        assert report["training"]["accuracy"] == 1
        assert report["validation"]["held_out_size"] == 2
        assert len(read_jsonl(folder / "cases.jsonl")) == 2
        assert read_jsonl(folder / "training_misclassified.jsonl") == []


@pytest.mark.parametrize("failure_stage", ["baseline", "validation"])
def test_timeout_one_subject_continues(tmp_path, monkeypatch, mocked_pipeline, failure_stage):
    original_export = diagnostic.export_evidence
    original_validation = diagnostic.validation_suite
    config = load_config(Path("config/subjects.yaml"))
    failed_subject = next(iter(config["candidate_subjects"]))

    def export(**kwargs):
        if kwargs["subject"] == failed_subject and failure_stage == "baseline":
            write_json(
                kwargs["output"] / "execution_failure.json",
                dict(
                    subject=failed_subject,
                    input=["slow"],
                    implementation_role="golden",
                    timeout_seconds=2,
                    outcome="OracleExecutionTimeout",
                ),
            )
            raise UpstreamError("baseline failed")
        return original_export(**kwargs)

    def validation(benchmark, subject, **kwargs):
        if subject == failed_subject and failure_stage == "validation":
            raise OracleExecutionTimeout(subject, "buggy", ("slow",), 2)
        return original_validation(benchmark, subject, **kwargs)

    monkeypatch.setattr(diagnostic, "export_evidence", export)
    monkeypatch.setattr(diagnostic, "validation_suite", validation)
    summary = diagnostic.run_campaign(config, tmp_path, tmp_path / "out", 17, 10, 2)
    assert [r["outcome"] for r in summary["subjects"]] == ["timeout", "completed", "completed", "completed"]
    failure = summary["subjects"][0]["failure"]
    assert failure["configured_timeout"] == 2 and failure["input"] in (["slow"], ("slow",))
    if failure_stage == "validation":
        assert summary["subjects"][0]["training"]["accuracy"] == 1
    assert len(read_json(tmp_path / "out" / "summary.json")["subjects"]) == 4


def test_bounded_baseline_adapter_preserves_outputs_exceptions_and_timeouts():
    calls = []

    def run(role, x):
        calls.append((role, x))
        return ("returned", 42) if x == ("ok",) else ("program_exception", None)

    oracle = SimpleNamespace(subject="test", run=run)
    assert bounded_driver_test(oracle, "test", "ok", correct=True) == 42
    assert calls == [("golden", ("ok",))]
    assert bounded_driver_test(oracle, "test", "error") != bounded_driver_test(oracle, "test", "error")

    def timeout(*a):
        raise OracleExecutionTimeout("test", "buggy", ("slow",), 2)

    oracle.run = timeout
    with pytest.raises(OracleExecutionTimeout):
        bounded_driver_test(oracle, "test", "slow")


def test_single_class_saves_measurements_and_training_errors(tmp_path, monkeypatch, mocked_pipeline):
    training, _ = mocked_pipeline
    validation = {("a",): F, ("bb",): P}
    monkeypatch.setattr(diagnostic, "validation_suite", lambda *a, **k: validation)
    monkeypatch.setattr(diagnostic, "build_pta_rpni_candidate", lambda T, ctx: PTARPNICandidate(ctx))
    report = diagnostic.diagnose_subject("lcs_length", {}, tmp_path, tmp_path / "out", 17, 10, 2)
    assert report["run"]["outcome"] == "completed"
    assert report["training"]["accuracy"] == 0.5
    assert report["validation"]["reasons"] == ["insufficient_two_class_validation"]
    assert report["od_held_out"]["one_class_collapse"]
    assert report["od_held_out"]["fail_metrics"]["support"] == 0
    assert read_jsonl(tmp_path / "out" / "training_misclassified.jsonl")[0]["input"] == ["a"]
    assert training == {("a",): F, ("b",): P}
    table = diagnostic.summary_table({"subjects": [diagnostic.summary_entry(report)]})
    assert "n/a" in table and "False" in table


@pytest.mark.parametrize("outcome", ["timeout", "upstream_error"])
def test_whole_baseline_failure_continues(tmp_path, monkeypatch, mocked_pipeline, outcome):
    config = load_config(Path("config/subjects.yaml"))
    failed = next(iter(config["candidate_subjects"]))
    original = diagnostic.export_evidence

    def export(**kwargs):
        if kwargs["subject"] == failed:
            write_json(kwargs["output"] / "failure.json", dict(outcome=outcome))
            raise UpstreamError("fixture full run failure")
        original(**kwargs)

    monkeypatch.setattr(diagnostic, "export_evidence", export)
    result = diagnostic.run_campaign(config, tmp_path, tmp_path / "out", 17, 10, 2)
    assert [r["outcome"] for r in result["subjects"]] == [outcome, "completed", "completed", "completed"]
    assert result["subjects"][0]["failure"]["stage"] == "grammar2fix_baseline"
    assert result["subjects"][0]["failure"]["configured_timeout"] == 10


def test_diagnostic_cli_uses_existing_subject_config(tmp_path, monkeypatch):
    from string_isonoise import cli

    calls = []

    def campaign(*args):
        calls.append(args)
        return dict(kind=diagnostic.KIND, subjects=[])

    monkeypatch.setattr(diagnostic, "run_campaign", campaign)
    cli.main(
        [
            "diagnose-clean-detection",
            "--benchmark",
            str(tmp_path),
            "--seed",
            "17",
            "--grammar2fix-timeout",
            "300",
            "--oracle-timeout",
            "5",
            "--output",
            str(tmp_path / "out"),
        ]
    )
    config, benchmark, output, seed, baseline_timeout, oracle_timeout = calls[0]
    assert len(config["candidate_subjects"]) == 4
    assert (benchmark, output, seed, baseline_timeout, oracle_timeout) == (
        tmp_path,
        tmp_path / "out",
        17,
        300,
        5,
    )


def test_complete_path_trace_and_missing_transition_coverage():
    context = Grammar2FixContext.from_input(("ab", "c"), "ab_c")
    dfa = load_dfa()()
    dfa.gen_dfa(["ab_c"])
    od = PTARPNICandidate(context, dfa)
    snapshot = diagnostic._dfa_snapshot(od)
    trace = diagnostic.dfa_rejection(od, ("ax", "c"), full_path=True)
    assert trace["start_state"] == "S"
    assert trace["path"] == [
        dict(index=0, character="a", state_before="S", next_state="q1"),
        dict(index=1, character="x", state_before="q1", next_state=None),
    ]
    assert trace["character_index"] == 1 and trace["consumed_prefix"] == "a"
    assert trace["outgoing_symbols"] == ["b"] and trace["outgoing_count"] == 1
    assert trace["rejected_character_absent"]
    accepted = diagnostic.dfa_rejection(od, ("ab", "c"), full_path=True)
    assert accepted["reason"] == "accepted" and len(accepted["path"]) == 4
    assert accepted["consumed_prefix"] == "ab_c"
    nonfinal = diagnostic.dfa_rejection(od, ("ab", ""), full_path=True)
    assert nonfinal["reason"] == "non_accepting_final_state"
    assert nonfinal["consumed_prefix"] == "ab_"
    assert snapshot == diagnostic._dfa_snapshot(od)
    assert diagnostic.prefix_coverage(["ab_c", "ax_d", "za_x"], "a", "x") == dict(
        prefix_count=2, extended_prefix_count=1, prefix_substring_count=3, extended_substring_count=1
    )


@pytest.mark.parametrize(
    "index,region", [(0, "component_1"), (2, "separator"), (3, "component_2"), (4, "unknown")]
)
def test_verified_separator_regions(index, region):
    context = Grammar2FixContext.from_input(("ab", "c"), "ab_c")
    assert diagnostic.serialization_region(context, ("ab", "c"), index) == dict(
        region=region, separator_positions=[2]
    )


def test_round_trip_collisions_and_restrictions():
    context = Grammar2FixContext.from_input(("ab", "c"), "ab_c")
    training = {("ab", "c"): F}
    suite = {("a", "bc"): P, ("", "abc"): F}
    result = diagnostic.serialization_checks(context, training, suite, [("", "abc")])
    assert result["round_trip"]["training"]["passed"] == 1
    assert result["round_trip"]["held_out"]["passed"] == 2
    assert result["round_trip"]["false_pass"]["passed"] == 1
    assert result["injectivity"] == dict(
        actual_inputs=3, unique_serialized=3, collision_count=0, collisions=[]
    )
    assert result["restrictions"]["invalid"] == 0
    ambiguous = diagnostic.serialization_checks(context, {}, {("a_b", "c"): P}, [])
    assert ambiguous["restrictions"]["invalid"] == ambiguous["round_trip"]["held_out"]["failed"] == 1
    bad_codec = SimpleNamespace(serialize=lambda x: "".join(x), deserialize=lambda s: (s,))
    collision = diagnostic.serialization_checks(bad_codec, training, suite, [])
    assert collision["injectivity"]["collision_count"] == 2
    assert collision["round_trip"]["training"]["failures"][0]["deserialized"] == ("abc",)


def test_observed_orientation_context_and_immutability():
    context = Grammar2FixContext.from_input(("ab", "c"), "ab_c")
    T = {("ab", "c"): F, ("d", "e"): P}
    before = dict(T)
    od, observed = diagnostic.observed_build(T, context)
    assert observed["pta_calls"] == [["ab_c"]]
    assert observed["merge_calls"] == [dict(negative_samples=["d_e"], fmin="ab_c")]
    assert observed["orientation_verified"] and T == before
    e = SimpleNamespace(T=T, context=context, metadata=dict(f=list(context.f), fmin=context.fmin))
    report = diagnostic.context_consistency(e, od, observed)
    assert report["passed"] and report["fmin_evidence"] == [dict(input=("ab", "c"), label=F)]
    observed["merge_calls"][0]["fmin"] = "wrong"
    assert not diagnostic.context_consistency(e, od, observed)["passed"]
    e.metadata["f"] = ["different", "seed"]
    assert not diagnostic.context_consistency(e, od, observed)["checks"]["f_matches_metadata"]


def test_false_pass_analysis_known_vs_unknown_character():
    context = Grammar2FixContext.from_input(("ab", "c"), "ab_c")
    T = {("ab", "c"): F, ("x", "z"): P}
    before = dict(T)
    od = build_pta_rpni_candidate(T, context)
    snapshot = diagnostic._dfa_snapshot(od)
    known = diagnostic.analyse_false_pass(od, T, ("ax", "c"), F)
    assert not known["rejected_char_seen_in_fail_training"]
    assert known["rejected_char_seen_anywhere_training"]
    assert known["prefix_coverage"]["fail"]["prefix_count"] == 1
    assert known["prefix_coverage"]["all"]["extended_prefix_count"] == 0
    assert known["rejection_region"]["region"] == "component_1"
    assert known["fmin_relationship"]["common_prefix_length"] == 1
    assert known["fmin_relationship"]["missing_position_vs_common_prefix"] == "at_end"
    unknown = diagnostic.analyse_false_pass(od, T, ("a!", "c"), F)
    summary = diagnostic.rejection_summary([known, unknown])
    assert summary["completely_unseen_character"] == summary["known_character_missing_from_state"] == 1
    assert snapshot == diagnostic._dfa_snapshot(od) and T == before


@pytest.fixture
def saved_lcs_fixture(tmp_path, monkeypatch):
    from string_isonoise.io import evidence_digest

    subject = "lcs_length"
    folder = tmp_path / subject
    context = Grammar2FixContext.from_input(("a", "b"), "a_b")
    T = {("a", "b"): F, ("b", "c"): P}
    suite = {("z", "z"): F, ("w", "w"): P}
    e = SimpleNamespace(T=T, context=context, metadata=dict(subject=subject, f=context.f, fmin=context.fmin))
    od = build_pta_rpni_candidate(T, context)
    training, _ = diagnostic.prediction_statistics(od, T)
    odm, ogm, cases = diagnostic.compare_held_out(od, suite.__getitem__, suite)
    write_json(
        folder / "diagnostic.json",
        dict(
            subject=subject,
            run=dict(outcome="completed"),
            context=dict(f=context.f, fmin=context.fmin),
            provenance=dict(evidence_sha256=evidence_digest(T)),
            validation=dict(held_out_size=2, true_pass=1, true_fail=1),
            training=training,
            od_held_out=odm,
            og_held_out=ogm,
            dfa=diagnostic.dfa_structure(od),
        ),
    )
    write_jsonl(folder / "cases.jsonl", cases)
    for name in [
        "context.json",
        "evidence.jsonl",
        "manifest.json",
        "complete_oracle.json",
        "provenance.jsonl",
    ]:
        write_json(folder / "baseline" / name, {})
    write_jsonl(folder / "baseline/upstream_predictions.jsonl", evidence_rows(suite))
    monkeypatch.setattr(diagnostic, "load_evidence", lambda path: e)
    monkeypatch.setattr(diagnostic, "CompleteOracle", lambda *args: suite.__getitem__)
    monkeypatch.setitem(diagnostic.LCS_FALSE_PASS_COUNTS, subject, 1)
    return tmp_path, e, suite


def test_saved_diagnosis_never_trains_on_validation_or_reruns_baseline(monkeypatch, saved_lcs_fixture):
    root, e, suite = saved_lcs_fixture
    before = dict(e.T)
    original = diagnostic.build_pta_rpni_candidate
    calls = []

    def build(T, context):
        calls.append(dict(T))
        assert T == before and not set(T) & set(suite)
        return original(T, context)

    def forbidden(**kwargs):
        pytest.fail("Saved diagnostic must not run a baseline")

    monkeypatch.setattr(diagnostic, "build_pta_rpni_candidate", build)
    monkeypatch.setattr(diagnostic, "export_evidence", forbidden)
    step5, step6, rows, conditions = diagnostic.diagnose_saved_lcs(root, "lcs_length")
    assert calls == [before] and e.T == before
    assert all(conditions.values()) and step6["status"] == "PASS"
    assert step5["evidence_unchanged"] and step5["dfa_unchanged"]
    assert len(rows) == 1


@pytest.mark.parametrize(
    "change,reason",
    [
        ("count", "False-Pass count"),
        ("prediction", "artifact inconsistency"),
        ("fit", "reconstruction mismatch"),
        ("overlap", "overlap"),
    ],
)
def test_saved_diagnosis_stops_on_discrepancy(monkeypatch, saved_lcs_fixture, change, reason):
    root, e, suite = saved_lcs_fixture
    if change == "count":
        monkeypatch.setitem(diagnostic.LCS_FALSE_PASS_COUNTS, "lcs_length", 7)
    elif change == "prediction":
        path = root / "lcs_length/cases.jsonl"
        rows = read_jsonl(path)
        rows[0]["od_prediction"] = "Fail"
        write_jsonl(path, rows)
    elif change == "fit":
        path = root / "lcs_length/diagnostic.json"
        data = read_json(path)
        data["training"]["accuracy"] = 0.5
        write_json(path, data)
    else:
        path = root / "lcs_length/cases.jsonl"
        rows = read_jsonl(path)
        rows[0]["input"] = list(e.context.f)
        write_jsonl(path, rows)
    with pytest.raises(diagnostic.ConfigurationError, match=reason):
        diagnostic.diagnose_saved_lcs(root, "lcs_length")


def test_failed_artifact_audit_records_not_ready(tmp_path):
    summary = diagnostic.run_lcs_path_diagnosis(tmp_path / "missing", tmp_path / "out")
    assert not summary["READY_FOR_STEP_7"]
    assert summary["subjects"]["lcs_length"]["status"] == "FAIL"
    assert (tmp_path / "out/lcs_length/failure.json").is_file()
