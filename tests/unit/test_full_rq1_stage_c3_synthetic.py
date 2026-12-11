"""Synthetic-only Stage C3 integration checks. Never loads benchmark sources."""

import json
from pathlib import Path

import pytest

from string_isonoise.models import Label
from tools.full_rq1_stage_c3_v1.audit import AuditedRecorder, EventLog, StrictExecutionOracle, UnlabelledExecution
from tools.full_rq1_stage_c3_v1.bridge import worker_hooks
from tools.full_rq1_stage_c3_v1.backend import StrictPairBackend
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, IntegrationError, input_identity, validate_sources
from tools.full_rq1_stage_c3_v1.containment import check_private_leaf, run_contained_worker
from tools.full_rq1_stage_c3_v1.source_adapter import StageBSourcePairEvaluator
from tools.full_rq1_stage_c3_v1.verification import verify_event_log, verify_graph, verify_noise, verify_predictions, verify_query_accounting, verify_worker_receipt, verify_pair_receipts


def split():
    validation = [{"input": [f"v{i:02d}"], "label": "PASS" if i < 10 else "FAIL"} for i in range(20)]
    return FrozenSplit(validation, [("f",), ("t",)], ("f",))


class SyntheticBackend:
    def __init__(self, outcome="RETURNED"):
        self.outcome, self.calls = outcome, []

    def execute(self, role, value):
        self.calls.append((role, value))
        return {"outcome": self.outcome, "value": 0 if role == "buggy" else 1,
                "evidence_sha256": "a" * 64}


def test_frozen_split_guards_before_physical_call(tmp_path):
    fixed, backend = split(), SyntheticBackend()
    log = EventLog(tmp_path / "events.jsonl")
    oracle = StrictExecutionOracle(backend, fixed, log, lambda: "pre_scan")
    with pytest.raises(IntegrationError, match="Held-out collision"):
        oracle.run("buggy", ("v00",))
    assert backend.calls == []
    assert oracle.label(("x",)) is Label.FAIL
    log.close()
    rows = verify_event_log(log.path, fixed.validation_ids)["rows"]
    assert rows[0]["event"] == "BLOCKED_VALIDATION_COLLISION"
    assert [r["role"] for r in rows if r["event"] == "ROLE_REQUEST_FINISHED"] == ["buggy", "golden"]


@pytest.mark.parametrize("outcome", ["INVALID_INPUT", "UNDEFINED_EXECUTION", "CRASH", "TIMEOUT", "INCONCLUSIVE"])
def test_nonsemantic_outcomes_never_label(tmp_path, outcome):
    log = EventLog(tmp_path / "events.jsonl")
    oracle = StrictExecutionOracle(SyntheticBackend(outcome), split(), log, lambda: "learning")
    with pytest.raises(UnlabelledExecution):
        oracle.label(("x",))
    log.close()
    assert all(row.get("label") is None for row in verify_event_log(log.path, split().validation_ids)["rows"])


def test_backend_exception_remains_unlabelled(tmp_path):
    class Broken:
        def execute(self, role, value):
            raise ValueError("synthetic exception")
    log = EventLog(tmp_path / "events.jsonl")
    with pytest.raises(UnlabelledExecution) as error:
        StrictExecutionOracle(Broken(), split(), log, lambda: "learning").label(("x",))
    assert error.value.record["outcome"] == "INCONCLUSIVE"
    log.close()


def test_noise_cache_and_protected_seed_replay(tmp_path):
    fixed = split()
    log = EventLog(tmp_path / "events.jsonl")
    recorder = AuditedRecorder("synthetic", 101, online_rate=1.0, noise_seed=202,
                               split=fixed, log=log)
    recorder.begin(("f",))
    assert recorder.record(("x",), Label.PASS, False) is Label.FAIL
    assert recorder.record(("x",), Label.PASS, True) is Label.FAIL
    assert recorder.record(("f",), Label.FAIL, True) is Label.FAIL
    log.close()
    rows = verify_event_log(log.path, fixed.validation_ids)["rows"]
    stats = verify_noise(rows, protected_id=fixed.protected_id, rate=1.0, noise_seed=202)
    assert stats == {"logical_queries": 3, "eligible_unique_inputs": 1,
                     "injected_flips": 1, "realized_noise_rate": 1.0}
    assert [r["cache_hit"] for r in rows if r["event"] == "LOGICAL_HUMAN_QUERY"] == [False, True, True]


def test_noise_replay_rejects_changed_answer(tmp_path):
    fixed = split()
    log = EventLog(tmp_path / "events.jsonl")
    recorder = AuditedRecorder("synthetic", 101, online_rate=1.0, noise_seed=202, split=fixed, log=log)
    recorder.begin(("f",))
    recorder.record(("x",), Label.PASS, False)
    log.close()
    rows = verify_event_log(log.path, fixed.validation_ids)["rows"]
    rows[-1]["recorded_label"] = "Pass"
    with pytest.raises(IntegrationError, match="Noise/cache replay"):
        verify_noise(rows, protected_id=fixed.protected_id, rate=1.0, noise_seed=202)


def test_worker_hook_routes_restore_and_reject_exception_sentinel(tmp_path):
    from string_isonoise.grammar2fix import baseline_worker, c_baseline_worker
    old_quix, old_c = baseline_worker.QuixBugsOracle, c_baseline_worker.CProgramTrustedOracle
    class SyntheticDriver:
        def get_test_cases(self):
            return [[["f"], 0], [["t"], 1]]
    old_get_cases = SyntheticDriver.get_test_cases
    for family in ("QuixBugs", "Codeflaws", "IntroClass"):
        log = EventLog(tmp_path / f"{family}.jsonl")
        with worker_hooks(family=family, subject="synthetic", backend=SyntheticBackend(), split=split(),
                          log=log, settings={"subject": "synthetic", "benchmark_type": family,
                                             "oracle_timeout": 1, "f": ["f"]},
                          driver_class=SyntheticDriver if family == "QuixBugs" else None) as (worker, strict, state):
            assert worker.QueryRecorder is not None
            assert strict.label(("x",)) is Label.FAIL
            assert state["recorder"] is None
            if family == "QuixBugs":
                oracle = worker.QuixBugsOracle("/synthetic", "synthetic", timeout_seconds=1)
                assert worker.bounded_driver_test(oracle, "synthetic", "x") == 0
                assert SyntheticDriver().get_test_cases()[0][0] == ["f"]
        log.close()
    assert baseline_worker.QuixBugsOracle is old_quix
    assert c_baseline_worker.CProgramTrustedOracle is old_c
    assert SyntheticDriver.get_test_cases is old_get_cases


def test_worker_hook_refuses_unbounded_legacy_oracle(tmp_path):
    log = EventLog(tmp_path / "events.jsonl")
    with pytest.raises(IntegrationError, match="Strict finite oracle route"):
        with worker_hooks(family="QuixBugs", subject="synthetic", backend=SyntheticBackend(),
                          split=split(), log=log, settings={"subject": "synthetic",
                          "benchmark_type": "QuixBugs", "oracle_timeout": None, "f": ["f"]},
                          driver_class=object):
            pass
    log.close()


def test_prescan_suite_order_and_collision_fail_closed():
    fixed = split()
    binding = fixed.worker_binding()
    assert "PASS" not in json.dumps(binding) and "FAIL" not in json.dumps(binding)
    assert FrozenSplit.from_worker_binding(binding).validation_ids == fixed.validation_ids
    assert fixed.guard_loaded_suite([[["f"], 0], [["t"], 1]])
    with pytest.raises(IntegrationError, match="identity/order"):
        fixed.guard_loaded_suite([[["t"], 1], [["f"], 0]])
    with pytest.raises(IntegrationError, match="Held-out collision"):
        fixed.guard_loaded_suite([[["f"], 0], [["v00"], 1]])
    with pytest.raises(IntegrationError, match="unexpected data"):
        FrozenSplit.from_worker_binding(dict(binding, held_out_label="FAIL"))


def test_graph_structure_and_event_tampering(tmp_path):
    graph = {"schema_version": 1, "oracle_kind": "OG_complete_Grammar2Fix", "parsers": [
        {"start": "s0", "fmin": "a", "assignment": "All", "negative_assignment": [],
         "states": {"s0": {"start": True, "final": False, "transitions": {"all_fmin1": "s1"}},
                                     "s1": {"start": False, "final": True, "transitions": {}}}}]}
    assert verify_graph(graph) == {"parser_branches": 1, "dfa_states": 2}
    graph["parsers"][0]["states"]["s0"]["transitions"]["all_fmin1"] = "absent"
    with pytest.raises(IntegrationError, match="target missing"):
        verify_graph(graph)
    log = EventLog(tmp_path / "events.jsonl")
    log.append({"event": "SYNTHETIC"})
    log.close()
    rows = log.path.read_text().replace("SYNTHETIC", "ALTERED")
    log.path.write_text(rows)
    with pytest.raises(IntegrationError, match="Event row changed"):
        verify_event_log(log.path, frozenset())


def test_complete_oracle_prediction_reconstruction_on_synthetic_dfa():
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    graph = {"schema_version": 1, "oracle_kind": "OG_complete_Grammar2Fix", "multiple_inputs": False,
             "parsers": [{"fmin": "a", "assignment": "All", "negative_assignment": [], "start": "s0",
                          "states": {"s0": {"start": True, "final": False, "transitions": {"all_fmin1": "s1"}},
                                     "s1": {"start": False, "final": True, "transitions": None}}}]}
    oracle = CompleteOracle(graph, Serialization(1))
    values = [(f"a{i}",) for i in range(10)] + [(f"b{i}",) for i in range(10)]
    validation = [{"input": list(value), "label": "FAIL" if i < 10 else "PASS"}
                  for i, value in enumerate(values)]
    predictions = [{"input_sha256": input_identity(value),
                    "predicted_label": "PASS" if oracle(value) is Label.PASS else "FAIL"}
                   for value in values]
    result = verify_predictions(graph, validation, predictions)
    assert result["n"] == 20
    assert sum(sum(row.values()) for row in result["confusion"].values()) == 20
    predictions[0]["predicted_label"] = "FAIL" if predictions[0]["predicted_label"] == "PASS" else "PASS"
    with pytest.raises(IntegrationError, match="does not reconstruct"):
        verify_predictions(graph, validation, predictions)


def test_fingerprint_and_split_rejections(tmp_path):
    source = tmp_path / "source.py"
    source.write_text("synthetic")
    validate_sources({"buggy": {"path": str(source), "sha256": __import__("hashlib").sha256(b"synthetic").hexdigest()}})
    source.write_text("altered")
    with pytest.raises(IntegrationError, match="fingerprint"):
        validate_sources({"buggy": {"path": str(source), "sha256": __import__("hashlib").sha256(b"synthetic").hexdigest()}})
    with pytest.raises(IntegrationError, match="overlap"):
        FrozenSplit([{"input": [f"v{i:02d}"], "label": "PASS" if i < 10 else "FAIL"}
                     for i in range(20)], [("f",), ("v00",)], ("f",))


def test_strict_pair_backend_counts_physical_work_and_rejects_bad_pair(tmp_path):
    import hashlib
    bindings = {}
    for role in ("buggy", "golden", "training_suite"):
        path = tmp_path / role
        path.write_text("synthetic " + role)
        bindings[role] = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    calls = []
    def evaluator(value):
        calls.append(value)
        return {"outcome": "DEFINED_FAIL", "values": {"buggy": 0, "golden": 1},
                "evidence_sha256": "a" * 64, "physical_execution_count": 4}
    backend = StrictPairBackend(domain={"components": [{"min_length": 1, "max_length": 5,
        "alphabet": "abcdefghijklmnopqrstuvwxyz", "first_alphabet": "abcdefghijklmnopqrstuvwxyz"}],
        "transport": "GNU_ECHO_ONE_ARGUMENT"}, split=split(), source_bindings=bindings,
        evaluate_pair=evaluator)
    assert backend.execute("buggy", ("x",))["physical_execution_count"] == 4
    assert backend.execute("golden", ("x",))["physical_execution_count"] == 0
    assert calls == [("x",)] and backend.pair_evaluations == 1 and backend.role_requests == 2
    assert backend.execute("buggy", ("!",))["outcome"] == "INVALID_INPUT"
    assert len(calls) == 1
    bad = StrictPairBackend(domain=backend.domain, split=split(), source_bindings=bindings,
        evaluate_pair=lambda _: {"outcome": "DEFINED_PASS", "values": {"buggy": 0, "golden": 1},
                                "evidence_sha256": "a" * 64, "physical_execution_count": 4})
    with pytest.raises(IntegrationError, match="disagreement"):
        bad.execute("buggy", ("x",))
    rejected = StrictPairBackend(domain=backend.domain, split=split(), source_bindings=bindings,
        evaluate_pair=lambda _: {"outcome": "INVALID_INPUT", "reason": "synthetic conversion",
                                "evidence_sha256": "a" * 64, "physical_execution_count": 0})
    assert rejected.execute("buggy", ("x",))["outcome"] == "INVALID_INPUT"


def test_query_accounting_distinguishes_pair_cache(tmp_path):
    log = EventLog(tmp_path / "events.jsonl")
    backend = SyntheticBackend()
    def physical(role, value):
        result = backend.execute(role, value)
        result["physical_execution_count"] = 1
        result["pair_cache_hit"] = False
        return result
    oracle = StrictExecutionOracle(type("Adapter", (), {"execute": staticmethod(physical)})(),
                                   split(), log, lambda: "learning")
    assert oracle.label(("x",)) is Label.FAIL
    log.close()
    rows = verify_event_log(log.path, split().validation_ids)["rows"]
    assert verify_query_accounting(rows)["physical_executions"] == 2


def test_no_executable_campaign_entrypoint():
    root = Path(__file__).resolve().parents[2] / "tools/full_rq1_stage_c3_v1"
    assert not (root / "cli.py").exists()
    assert not (root / "__main__.py").exists()


def test_containment_rejects_unbound_host_and_executable_before_output(tmp_path):
    with pytest.raises(IntegrationError, match="Unexpected service identity"):
        check_private_leaf({"service_cgroup": str(tmp_path), "service_unit": "fake.service"})
    output = tmp_path / "attempt"
    with pytest.raises(IntegrationError, match="Executable fingerprint mismatch"):
        run_contained_worker([str(Path(__file__).resolve())], tmp_path, output,
                             {"executable_sha256": "0" * 64})
    assert not output.exists()


def test_independent_worker_receipt_requires_cleanup_and_raw_hashes(tmp_path):
    import hashlib
    for name, content in (("stdout", b"synthetic out"), ("stderr", b"")):
        (tmp_path / f"{name}.bin").write_bytes(content)
    receipt = {"cleanup": {"attempted": True, "verified_empty": True, "error": None},
               "complete": True, "returncode": 0, "timed_out": False, "error": None}
    for name in ("stdout", "stderr"):
        data = (tmp_path / f"{name}.bin").read_bytes()
        receipt[f"{name}_sha256"] = hashlib.sha256(data).hexdigest()
        receipt[f"{name}_bytes"] = len(data)
    (tmp_path / "worker_receipt.json").write_text(json.dumps(receipt))
    assert verify_worker_receipt(tmp_path)["complete"] is True
    (tmp_path / "stdout.bin").write_bytes(b"altered")
    with pytest.raises(IntegrationError, match="stream changed"):
        verify_worker_receipt(tmp_path)


def test_pinned_upstream_instrumentation_routes_are_source_compatible():
    from string_isonoise.grammar2fix.baseline_worker import instrument_source
    from string_isonoise.grammar2fix.c_baseline_worker import instrument_c_source
    from string_isonoise.grammar2fix.dfa_adapter import upstream_root, verify_upstream
    verify_upstream()
    root = upstream_root()
    assert "sison_recorder.begin" in instrument_source((root / "QuixBugs_GE.py").read_text())
    assert "sison_recorder.begin" in instrument_c_source((root / "Codeflaws_GE.py").read_text(), "Codeflaws")
    assert "sison_recorder.begin" in instrument_c_source((root / "Introclass_GE.py").read_text(), "IntroClass")


def test_stage_b_python_pair_adapter_preserves_typed_raw_evidence(tmp_path, monkeypatch):
    import hashlib
    from tools.full_rq1_stage_c3_v1 import source_adapter
    def synthetic_evaluate(subject, value, attempt, index, resources, deadline):
        case = attempt / "calls" / f"{index:03d}"
        case.mkdir(parents=True)
        records = {}
        for role, number in (("buggy", 1), ("golden", 2)):
            path = case / f"{role}-result.json"
            path.write_text(json.dumps({"status": "RETURNED", "type": "int", "value": number}))
            records[role] = {"result_path": str(path), "result_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        return {"outcome": "DEFINED_FAIL", "records": records}
    monkeypatch.setattr(source_adapter, "evaluate_python", synthetic_evaluate)
    adapter = StageBSourcePairEvaluator(family="QuixBugs", subject={"canonical_identity": "QuixBugs/synthetic"},
        attempt=tmp_path, resources={"cgroup_path": "/sys/fs/cgroup/synthetic"},
        deadline=__import__("time").monotonic() + 1)
    result = adapter(("x",))
    assert result["values"] == {"buggy": ["int", 1], "golden": ["int", 2]}
    assert result["physical_execution_count"] == 2
    assert (tmp_path / "calls/000/pair_result.json").is_file()
    assert verify_pair_receipts(tmp_path, expected_subject="QuixBugs/synthetic")["physical_execution_records"] == 2
    (tmp_path / "calls/000/golden-result.json").write_text("altered")
    with pytest.raises(IntegrationError, match="Raw source evidence changed"):
        verify_pair_receipts(tmp_path, expected_subject="QuixBugs/synthetic")


def test_stage_b_c_pair_adapter_preserves_full_stdout(tmp_path, monkeypatch):
    import hashlib
    from tools.full_rq1_stage_c3_v1 import source_adapter
    def synthetic_evaluate(subject, value, attempt, index, build, resources, deadline):
        case = attempt / "calls" / f"{index:03d}"
        case.mkdir(parents=True)
        records = {}
        for role, raw in (("buggy", b"A\r\n"), ("golden", b"B\n")):
            path = case / f"{role}.stdout"
            path.write_bytes(raw)
            records[f"{role}_normal"] = {"stdout_path": str(path),
                "stdout_sha256": hashlib.sha256(raw).hexdigest()}
            records[f"{role}_diagnostic"] = {"synthetic": True}
        return {"outcome": "DEFINED_FAIL", "records": records}
    monkeypatch.setattr(source_adapter, "evaluate_c", synthetic_evaluate)
    adapter = StageBSourcePairEvaluator(family="Codeflaws", subject={"canonical_identity": "Codeflaws/synthetic"},
        attempt=tmp_path, resources={"cgroup_path": "/sys/fs/cgroup/synthetic"},
        deadline=__import__("time").monotonic() + 1, c_build={"synthetic": True})
    result = adapter(("x",))
    assert result["values"] == {"buggy": "A\n", "golden": "B\n"}
    assert result["physical_execution_count"] == 4
    assert verify_pair_receipts(tmp_path, expected_subject="Codeflaws/synthetic")["physical_execution_records"] == 4
