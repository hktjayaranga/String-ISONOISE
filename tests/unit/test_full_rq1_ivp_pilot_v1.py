"""Synthetic-only checks; no real QuixBugs or complete GE execution."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, IntegrationError, input_identity, sha
from tools.full_rq1_stage_c3_v1.audit import EventLog, StrictExecutionOracle, UnlabelledExecution
from tools.full_rq1_stage_c3_v1.backend import StrictPairBackend
from tools.full_rq1_ivp_pilot_v1 import adapter, contract as c, controller, host, probe, worker


def test_frozen_validation_and_static_scientific_bindings() -> None:
    manifest, policy, dataset, split = c.static()
    assert manifest["accepted_validation_sha256"] == c.DATASET_SHA
    assert len(split.validation_ids) == 64
    assert len(split.training_ids) == 3
    assert dataset["label_counts"] == {"PASS": 48, "FAIL": 16}
    assert [row["online_rate"] for row in manifest["runs"]] == [0.0, 0.05, 0.1, 0.2]
    assert policy["aggregate_fixture_swap_bytes"] == 0


def test_pending_pilot_authorization_rejected_before_host_mutation(monkeypatch) -> None:
    observed = []
    monkeypatch.setattr(controller.host, "prepare", lambda *args: observed.append(True))
    assert controller.main(["host-check", "--manifest", str(c.MANIFEST),
                            "--authorization", str(c.AUTH)]) == 2
    assert observed == []


def test_disposable_scope_is_one_clean_arm_and_separately_gated(monkeypatch) -> None:
    manifest, _, _, _ = probe.static()
    assert [row["run_id"] for row in manifest["runs"]] == ["clean-101"]
    assert manifest["attempt_id"] != c.load(c.MANIFEST)["attempt_id"]
    observed = []
    monkeypatch.setattr(probe.host, "prepare", lambda *args: observed.append(True))
    assert probe.main(["host-check"]) == 2
    assert observed == []


def test_private_nested_cgroup_paths_are_exact() -> None:
    manifest, _, _, _ = c.static()
    service, controller_path, fixture, leaves = host._paths(manifest)
    assert service.name == manifest["service_unit"]
    assert controller_path.parent == fixture.parent == service
    assert set(leaves) == {"worker", "call", "evaluation"}
    changed = dict(manifest, leaf_cgroups={**manifest["leaf_cgroups"], "call": "/tmp/unsafe"})
    with pytest.raises(IntegrationError, match="Private cgroup paths changed"):
        host._paths(changed)


def test_preloader_guard_blocks_heldout_before_source_loader(tmp_path: Path) -> None:
    validation = [{"input": ["()"], "label": "PASS"}]
    validation += [{"input": [f"({i})"], "label": "PASS" if i < 10 else "FAIL"}
                   for i in range(20)]
    training = [("((",), (")()(",), ("((()()))()",)]
    split = FrozenSplit(validation, training, ("((",))
    suite = tmp_path / "json_testcases/is_valid_parenthesization.json"
    suite.parent.mkdir(parents=True)
    suite.write_text("\n".join(json.dumps([list(x), False]) for x in training) + "\n")
    calls = []

    class Driver:
        def __init__(self):
            self._QuixbugsDriver__bug_path = str(tmp_path)

        def get_test_cases(self, *args, **kwargs):
            calls.append("source_loader")
            return []

    original = sha(suite)
    with worker.preloader_guard(Driver, subject="is_valid_parenthesization",
                                benchmark_mirror=tmp_path, suite_sha256=original, split=split):
        Driver().get_test_cases("is_valid_parenthesization")
        assert calls == ["source_loader"]
        suite.write_text(json.dumps([["()"], False]) + "\n")
        with pytest.raises(IntegrationError):
            Driver().get_test_cases("is_valid_parenthesization")
        assert calls == ["source_loader"]
    assert Driver.get_test_cases.__name__ == "get_test_cases"


def test_v4_boolean_adapter_preserves_raw_defined_pair(tmp_path: Path, monkeypatch) -> None:
    subject = {"canonical_identity": "QuixBugs/is_valid_parenthesization",
               "python_return_type": "bool"}
    for role in ("buggy", "golden"):
        source = tmp_path / f"{role}.py"
        source.write_text("# synthetic only\n")
        subject[f"{role}_sha256"] = sha(source)
    (tmp_path / "calls").mkdir()

    def synthetic_evaluate(subject, value, attempt, index, resources, deadline):
        case = attempt / "calls" / f"{index:03d}"
        case.mkdir()
        records = {}
        for role, answer in (("buggy", True), ("golden", False)):
            path = case / f"{role}-result.json"
            path.write_text(json.dumps({"status": "RETURNED", "type": "bool", "value": answer}))
            records[role] = {"result_path": str(path), "result_sha256": sha(path)}
        return {"outcome": "DEFINED_FAIL", "records": records}

    monkeypatch.setattr(adapter, "evaluate_python", synthetic_evaluate)
    pair = adapter.V4BooleanPair(subject, tmp_path, {}, 10**20)
    actual = pair(("((",))
    assert actual["outcome"] == "DEFINED_FAIL"
    assert actual["values"] == {"buggy": True, "golden": False}
    assert actual["physical_execution_count"] == 2
    assert sha(tmp_path / "calls/000/pair_result.json") == actual["evidence_sha256"]


def test_adaptive_query_outside_approved_parentheses_domain_stays_unlabelled(tmp_path: Path) -> None:
    manifest, _, dataset, split = c.static()
    source = tmp_path / "synthetic.py"
    source.write_text("# synthetic fixture\n")
    bindings = {role: {"path": str(source), "sha256": sha(source)}
                for role in ("buggy", "golden", "training_suite")}
    backend = StrictPairBackend(domain=manifest["subject"]["domain"], split=split,
                                source_bindings=bindings,
                                evaluate_pair=lambda _: pytest.fail("Out-of-domain query was executed"))
    log = EventLog(tmp_path / "events.jsonl")
    try:
        oracle = StrictExecutionOracle(backend, split, log, lambda: "learning")
        with pytest.raises(UnlabelledExecution, match="INVALID_INPUT"):
            oracle.run("buggy", ("A",))
    finally:
        log.close()
    assert backend.pair_evaluations == 0
    assert '"outcome":"INVALID_INPUT"' in (tmp_path / "events.jsonl").read_text()


def test_worker_settings_exclude_heldout_values_and_labels(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, _, split = c.static()
    monkeypatch.setattr(c, "ATTEMPT", tmp_path / "attempt")
    c.ATTEMPT.mkdir()
    run_dir, path = controller._prepare_run(manifest["runs"][0], manifest, policy, split)
    settings = json.loads(path.read_text())
    assert settings["worker_split"] == split.worker_binding()
    assert "validation" not in settings and "accepted_validation_path" not in settings
    assert settings["online_rate"] == 0.0 and settings["noise_seed"] is None
    assert len(settings["upstream_sha256"]) == 10
    assert (run_dir / "working_copy/QuixBugs_GE.py").is_file()


def test_four_run_scope_and_create_only_paths(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, _, split = c.static()
    monkeypatch.setattr(c, "ATTEMPT", tmp_path / "attempt")
    c.ATTEMPT.mkdir()
    run_dir, _ = controller._prepare_run(manifest["runs"][0], manifest, policy, split)
    assert run_dir.exists()
    with pytest.raises(FileExistsError):
        controller._prepare_run(manifest["runs"][0], manifest, policy, split)
    assert len(manifest["runs"]) == 4 and policy["concurrency"] == 1


@pytest.mark.parametrize("fail_at,expected", [(None, ["COMPLETED_UNVERIFIED"] * 4),
                                               (1, ["COMPLETED_UNVERIFIED", "INCOMPLETE_LEARNING",
                                                    "NOT_ATTEMPTED", "NOT_ATTEMPTED"])])
def test_host_receipts_and_four_run_stop_are_synthetic(tmp_path: Path, monkeypatch,
                                                        fail_at, expected) -> None:
    manifest, policy, dataset, split = c.static()
    monkeypatch.setattr(c, "ATTEMPT", tmp_path / "output/attempt")
    monkeypatch.setattr(c, "READINESS", tmp_path / "readiness/receipt.json")
    monkeypatch.setattr(c, "RUN_RECEIPT", tmp_path / "run/receipt.json")
    monkeypatch.setattr(c, "authorized", lambda *args, **kwargs: (manifest, policy, dataset, split))
    seen = []
    fake_snapshot = {"fixture_memory_max": policy["aggregate_fixture_memory_bytes"],
                     "fixture_memory_swap_max": 0,
                     "fixture_pids_max": policy["aggregate_fixture_max_pids"],
                     "leaves": {name: {"procs": []} for name in ("worker", "call", "evaluation")}}
    monkeypatch.setattr(controller.host, "prepare", lambda *args: fake_snapshot)
    monkeypatch.setattr(controller.host, "readback", lambda *args, **kwargs: fake_snapshot)

    def fake_one(arm, *args):
        seen.append(arm["run_id"])
        return {"run_id": arm["run_id"],
                "status": "INCOMPLETE_LEARNING" if len(seen) - 1 == fail_at else
                          "COMPLETED_UNVERIFIED", "metrics": None}

    monkeypatch.setattr(controller, "_run_one", fake_one)
    first = controller.host_check(c.MANIFEST, c.AUTH)
    assert first["result"] == "HOST_READY_ONLY"
    assert json.loads(c.READINESS.read_text())["subject_programs_executed"] is False
    result = controller.run(c.MANIFEST, c.AUTH)
    summary = json.loads((c.ATTEMPT / "summary.json").read_text())
    assert [row["status"] for row in summary["run_results"]] == expected
    assert len(seen) == (4 if fail_at is None else 2)
    assert result["status"] == ("COMPLETE_UNVERIFIED" if fail_at is None else "INCOMPLETE")
    assert c.RUN_RECEIPT.is_file() and (c.ATTEMPT / "file_inventory.json").is_file()


def test_disposable_one_clean_run_receipts_are_synthetic(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, dataset, split = probe.static()
    monkeypatch.setattr(probe, "ATTEMPT", tmp_path / "attempt/ivp-grammar2fix-disposable-001")
    monkeypatch.setattr(probe, "READINESS", tmp_path / "readiness/receipt.json")
    monkeypatch.setattr(probe, "RUN_RECEIPT", tmp_path / "run/receipt.json")
    monkeypatch.setattr(probe, "authorized", lambda **kwargs: (manifest, policy, dataset, split))
    snapshot = {"fixture_memory_max": policy["aggregate_fixture_memory_bytes"],
                "fixture_memory_swap_max": 0, "fixture_pids_max": 32,
                "leaves": {name: {"procs": []} for name in ("worker", "call", "evaluation")}}
    monkeypatch.setattr(probe.host, "prepare", lambda *args: snapshot)
    monkeypatch.setattr(probe.host, "readback", lambda *args, **kwargs: snapshot)
    monkeypatch.setattr(probe, "_snapshot", lambda *args: None)
    observed = []

    def fake_run_one(arm, *args):
        observed.append(arm["run_id"])
        return {"run_id": arm["run_id"], "status": "INCOMPLETE_LEARNING", "metrics": None}

    monkeypatch.setattr(probe.controller, "_run_one", fake_run_one)
    assert probe.host_check()["result"] == "HOST_READY_ONLY"
    result = probe.run()
    assert result["status"] == "INCOMPLETE"
    assert observed == ["clean-101"]
    assert json.loads((probe.ATTEMPT / "summary.json").read_text())["scientific_rq1_result"] is False
    assert probe.RUN_RECEIPT.is_file()
