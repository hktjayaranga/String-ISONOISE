"""Read-only evidence replay and synthetic-only one-CLEAN binding regressions."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from tools.full_rq1_ivp_pilot_v3 import contract as c, dataset as d, controller, probe, worker, evaluation
from tools.full_rq1_stage_c3_v1.contract import IntegrationError, FrozenSplit, sha


def test_new_dataset_reconstructs_exact_source_and_host_evidence():
    data, result = d.verify_dataset()
    assert result["validation_count"] == 64
    assert data["label_counts"] == {"PASS": 52, "FAIL": 12}
    assert result["forbidden_overlap"] == result["query_envelope_overlap"] == 0
    assert result["source_result"] == "PASS"
    assert result["host_result"] == "HOST_AND_ENVELOPE_RECONCILED"


def test_dataset_acceptance_is_a_separate_gate():
    with pytest.raises(IntegrationError, match="acceptance is pending"):
        d.require_acceptance()
    with pytest.raises(IntegrationError, match="acceptance is pending"):
        c.authorized()


def test_pending_execution_stops_before_host_mutation(monkeypatch):
    touched = []
    monkeypatch.setattr(probe.host, "prepare", lambda *_: touched.append(True))
    assert probe.main(["host-check"]) == 2
    assert touched == []


def test_synthetic_acceptance_rejects_wrong_dataset_or_confirmation():
    record = d.load(d.ACCEPTANCE)
    record.update(status="APPROVED_VALIDATION_DATASET_ACCEPTANCE", researcher_name="SYNTHETIC",
                  review_date="2026-11-10", confirmation=d.ACCEPTANCE_CONFIRMATION)
    d.validate_acceptance(record)
    record["dataset_sha256"] = "0" * 64
    with pytest.raises(IntegrationError):
        d.validate_acceptance(record)
    record["dataset_sha256"] = d.DATASET_SHA
    record["confirmation"] += " changed"
    with pytest.raises(IntegrationError):
        d.validate_acceptance(record)


@pytest.mark.parametrize("field,value", [("accepted_validation_sha256", "0" * 64),
                                         ("manifest_sha256", "0" * 64),
                                         ("resource_policy_sha256", "0" * 64),
                                         ("dataset_acceptance_record_sha256", "0" * 64),
                                         ("permitted_run_ids", ["noisy-05-101"]),
                                         ("implementation_list_sha256", "0" * 64)])
def test_synthetic_execution_record_rejects_altered_bindings(monkeypatch, field, value):
    manifest = c.load(c.MANIFEST)
    auth = c.load(c.AUTH)
    auth.update(status="APPROVED_DISPOSABLE_CLEAN_ONLY", researcher_name="SYNTHETIC",
                review_date="2026-11-10", confirmation=c.CONFIRMATION,
                implementation_list_sha256=c.implementation_list_sha(),
                dataset_acceptance_record_sha256=sha(d.ACCEPTANCE))
    monkeypatch.setattr(d, "require_acceptance", lambda: None)
    original_load = c.load
    monkeypatch.setattr(c, "load", lambda path: auth if path == c.AUTH else original_load(path))
    c.verify_approval(manifest)
    auth[field] = value
    with pytest.raises(IntegrationError, match="execution approval"):
        c.verify_approval(manifest)


def test_unmodified_upstream_worker_host_and_adapter_are_reused():
    old = c.ROOT / "tools/full_rq1_ivp_pilot_v2"
    for name in ("worker.py", "host.py", "adapter.py"):
        assert (c.PACKAGE / name).read_bytes() == (old / name).read_bytes()
    manifest, _, _, _ = c.static()
    assert manifest["runs"] == [{"base_seed": 101, "mode": "CLEAN", "online_rate": 0.0,
                                 "noise_seed": None, "run_id": "clean-101"}]


def test_worker_binding_contains_no_validation_values_or_labels(tmp_path):
    m, policy, dataset, split = c.static()
    run_root = tmp_path / "synthetic-attempt"
    run_root.mkdir()
    run_dir, settings_path = controller._prepare_run(m["runs"][0], m, policy, split, run_root)
    settings = json.loads(settings_path.read_text())
    assert settings["worker_split"] == split.worker_binding()
    assert set(settings["worker_split"]) == {"validation_input_sha256", "training_input_sha256",
                                             "protected_input_sha256"}
    assert "validation" not in settings and "accepted_validation_path" not in settings
    assert str(d.DATASET) not in settings_path.read_text()
    assert settings["online_rate"] == 0 and settings["noise_seed"] is None
    assert run_dir.parent == run_root
    with pytest.raises(FileExistsError):
        controller._prepare_run(m["runs"][0], m, policy, split, run_root)


def test_unforeseen_collision_is_blocked_before_synthetic_loader(tmp_path):
    m, _, dataset, split = c.static()
    suite = tmp_path / "json_testcases/is_valid_parenthesization.json"
    suite.parent.mkdir()
    suite.write_bytes(Path(m["training_suite_path"]).read_bytes())
    touched = []

    class SyntheticDriver:
        def __init__(self):
            self._QuixbugsDriver__bug_path = str(tmp_path)

        def get_test_cases(self, *_args, **_kwargs):
            touched.append(True)
            return []

    with worker.preloader_guard(SyntheticDriver, subject="is_valid_parenthesization",
                                benchmark_mirror=tmp_path, suite_sha256=sha(suite), split=split):
        SyntheticDriver().get_test_cases("is_valid_parenthesization")
        assert touched == [True]
        suite.write_text(json.dumps([dataset["validation"][0]["input"], True]) + "\n")
        with pytest.raises(IntegrationError):
            SyntheticDriver().get_test_cases("is_valid_parenthesization")
        assert touched == [True]
    with pytest.raises(IntegrationError, match="Held-out collision"):
        split.guard(dataset["validation"][0]["input"], "synthetic-unforeseen-query")


def test_relabelled_or_duplicate_frozen_input_is_rejected():
    dataset = d.load(d.DATASET)
    summary = d.load(Path(dataset["attempt_path"]) / "summary.json")
    config, preview = d.load(Path(dataset["envelope_config_path"])), d.load(Path(dataset["envelope_preview_path"]))
    exclusions = d.load(Path(dataset["exclusions_path"]))
    modified = copy.deepcopy(dataset)
    modified["validation"][0]["label"] = "FAIL" if dataset["validation"][0]["label"] == "PASS" else "PASS"
    with pytest.raises(IntegrationError, match="defined raw outcome"):
        d.validate_rows(modified, summary, config, preview, exclusions)
    modified = copy.deepcopy(dataset)
    modified["validation"][1] = modified["validation"][0]
    with pytest.raises(IntegrationError):
        d.validate_rows(modified, summary, config, preview, exclusions)


def test_synthetic_incomplete_one_run_is_preserved_without_retry(tmp_path, monkeypatch):
    m, policy, dataset, split = c.static()
    monkeypatch.setattr(probe, "ATTEMPT", tmp_path / "attempt" / c.ATTEMPT.name)
    monkeypatch.setattr(probe, "READINESS", tmp_path / "ready/receipt.json")
    monkeypatch.setattr(probe, "RUN_RECEIPT", tmp_path / "run/receipt.json")
    monkeypatch.setattr(probe, "authorized", lambda **_: (m, policy, dataset, split))
    snapshot = {"service_unit": m["service_unit"], "controller_pid": 123,
                "systemd_identity": {"ControlGroup": m["control_group"], "Delegate": "yes",
                                     "DelegateSubgroup": "controller", "MainPID": "123"},
                "fixture_memory_max": 2147483648, "fixture_memory_swap_max": 0,
                "fixture_pids_max": 32, "fixture_memory_events": "oom 0\noom_kill 0\n",
                "fixture_pids_events": "max 0\n",
                "leaves": {name: {"procs": [], "memory_max": 2147483648,
                                   "memory_swap_max": 0, "pids_max": 32}
                           for name in ("worker", "call", "evaluation")}}
    monkeypatch.setattr(probe.host, "prepare", lambda *_: snapshot)
    monkeypatch.setattr(probe.host, "readback", lambda *_, **__: snapshot)
    observed = []

    def fake_one(run, *_):
        observed.append(run["run_id"])
        return {"run_id": run["run_id"], "status": "INCOMPLETE_LEARNING", "metrics": None}

    monkeypatch.setattr(probe.controller, "_run_one", fake_one)
    assert probe.host_check()["result"] == "HOST_READY_ONLY"
    assert probe.run()["status"] == "INCOMPLETE"
    monkeypatch.setattr(c, "bindings", lambda: (m, policy, dataset, split))
    monkeypatch.setattr(c, "verify_approval", lambda *_: None)
    assert probe.verify()["result"] == "INCOMPLETE_DISPOSABLE_RECONCILED"
    with pytest.raises(IntegrationError, match="run receipt already exists"):
        probe.run()
    assert observed == ["clean-101"]
    summary = json.loads((probe.ATTEMPT / "summary.json").read_text())
    assert summary["scientific_rq1_result"] is False
    assert summary["run_results"][0]["metrics"] is None


def test_separate_evaluation_reconstructs_a_synthetic_grammar_on_64_synthetic_cases(tmp_path, monkeypatch):
    from tools.full_rq1_stage_c3_v1.contract import input_identity
    from tools.full_rq1_stage_c3_v1.verification import verify_predictions
    graph = {"schema_version": 1, "oracle_kind": "OG_complete_Grammar2Fix", "multiple_inputs": False,
             "parsers": [{"fmin": "(", "assignment": "All", "negative_assignment": [], "start": "s0",
                          "states": {"s0": {"start": True, "final": False,
                                             "transitions": {"all_fmin1": "s1"}},
                                     "s1": {"start": False, "final": True, "transitions": None}}}]}
    rows = []
    for index in range(64):
        value = ["".join("(" if bit == "0" else ")" for bit in f"{index:06b}")]
        rows.append({"input": value, "input_sha256": input_identity(value),
                     "label": "PASS" if index < 52 else "FAIL"})
    path = tmp_path / "synthetic-validation.json"
    path.write_text(json.dumps({"status": "VERIFIED_FROZEN_PENDING_RESEARCHER_ACCEPTANCE",
                                "canonical_identity": "QuixBugs/is_valid_parenthesization",
                                "validation_count": 64, "validation": rows}))
    graph_path = tmp_path / "synthetic-oracle.json"
    graph_path.write_text(json.dumps(graph))
    monkeypatch.setattr(evaluation.frozen, "DATASET", path)
    monkeypatch.setattr(evaluation.frozen, "DATASET_SHA", sha(path))
    monkeypatch.setattr(evaluation.frozen, "require_acceptance", lambda: None)
    out = tmp_path / "synthetic-predictions"
    result = evaluation.evaluate(path, graph_path, out)
    predictions = json.loads((out / "predictions.json").read_text())
    reconstructed = verify_predictions(graph, rows, predictions, allowed_characters="()")
    assert result["n"] == reconstructed["n"] == 64
    assert reconstructed == json.loads((out / "metrics.json").read_text())
    predictions[0]["predicted_label"] = "FAIL" if predictions[0]["predicted_label"] == "PASS" else "PASS"
    with pytest.raises(IntegrationError, match="does not reconstruct"):
        verify_predictions(graph, rows, predictions, allowed_characters="()")
