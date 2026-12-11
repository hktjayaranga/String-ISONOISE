"""Synthetic-only host/V4 dispatch tests. No benchmark source is imported or run."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tools.full_rq1_validation_host_v1 import bootstrap, contract as c, host, verifier
from tools.full_rq1_validation_v4 import contract as v4


def write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(manifest: dict) -> dict:
    return {
        "service_unit": c.SERVICE_UNIT,
        "fixture_cgroup": str(c.FIXTURE),
        "controller_cgroup": str(c.CONTROLLER),
        "controller_pid": 1234,
        "uid": 1000,
        "delegated_controllers": ["cpu", "memory", "pids"],
        "enabled_controllers": ["cpu", "memory", "pids"],
        "systemd_identity": {"ControlGroup": c.CONTROL_GROUP, "Delegate": "yes",
                             "DelegateSubgroup": "controller", "User": "thilina-jayaranga",
                             "MainPID": "1234"},
        "fixture_memory_max": manifest["resources"]["aggregate_memory_bytes"],
        "fixture_memory_swap_max": "0",
        "fixture_pids_max": manifest["resources"]["max_pids"],
        "fixture_procs": [], "fixture_kill_writable": True,
        "fixture_pids_current": "0",
        "unrelated_service_processes": 0,
        "fixture_memory_events": "oom 0\noom_kill 0\n",
        "fixture_pids_events": "max 0\n",
    }


def synthetic_context(tmp_path: Path, monkeypatch) -> tuple[Path, Path, dict, dict]:
    manifest_path, auth_path, policy_path = (tmp_path / name for name in
                                             ("manifest.json", "auth.json", "policy.json"))
    policy = {"aggregate_memory_bytes": 2147483648, "max_pids": 32}
    write(policy_path, policy)
    manifest = {"resources": policy, "implementation_sha256": {},
                "required_researcher_confirmation": "SYNTHETIC ONLY"}
    write(manifest_path, manifest)
    write(auth_path, {"status": "APPROVED_EXECUTABLE_COLLECTION",
                      "manifest_sha256": sha(manifest_path)})
    monkeypatch.setattr(c, "POLICY", policy_path)
    monkeypatch.setattr(c, "POLICY_SHA", sha(policy_path))
    monkeypatch.setattr(c, "MANIFEST", manifest_path)
    monkeypatch.setattr(c, "MANIFEST_SHA", sha(manifest_path))
    monkeypatch.setattr(c, "AUTH", auth_path)
    monkeypatch.setattr(c, "READINESS", tmp_path / "readiness/receipt.json")
    monkeypatch.setattr(c, "RUN_RECEIPT", tmp_path / "run/receipt.json")
    monkeypatch.setattr(c, "OUTPUT_ROOT", tmp_path / "v4-output")
    monkeypatch.setattr(c, "approved", lambda *args: (manifest, policy, {}))
    return manifest_path, auth_path, manifest, policy


def test_exact_static_bindings_are_read_only() -> None:
    manifest, policy = c.static()
    assert manifest["subjects"][0]["canonical_identity"] == c.SUBJECT
    assert manifest["subjects"][0]["python_return_type"] == "bool"
    assert policy["per_call_wall_seconds"] == 2
    assert policy["whole_attempt_seconds"] == 3600
    assert manifest["fixture_swap_max_bytes"] == 0


def test_v4_scientific_bindings_dry_run_without_live_cgroup(tmp_path: Path, monkeypatch) -> None:
    manifest, _ = c.static()
    synthetic = {
        "schema_version": "1.0", "campaign": v4.CAMPAIGN,
        "status": "APPROVED_EXECUTABLE_COLLECTION",
        "manifest_sha256": c.sha(c.MANIFEST),
        "researcher_name": "Synthetic Fixture Only", "review_date": "2026-11-09",
        "confirmation": manifest["required_researcher_confirmation"],
        "permitted_subjects": [c.SUBJECT], "output_root": str(c.OUTPUT_ROOT),
    }
    temp_auth = tmp_path / "synthetic-do-not-use.json"
    write(temp_auth, synthetic)
    monkeypatch.setattr(v4, "verify_cgroup", lambda resources: None)
    context = v4.authorize(c.MANIFEST, temp_auth, c.SUBJECT, c.ATTEMPT_ID)
    assert context.subject["source_decision_sha256"] == c.SOURCE_DECISION_SHA
    assert context.attempt_path == c.OUTPUT_ROOT / c.ATTEMPT_ID


def test_pending_approval_rejected_before_host_mutation(monkeypatch) -> None:
    touched = []
    monkeypatch.setattr(host, "prepare_fixture", lambda *args: touched.append(True))
    assert bootstrap.main(["host-check", "--manifest", str(c.MANIFEST),
                           "--authorization", str(c.AUTH)]) == 2
    assert touched == []


def test_host_check_and_single_collection_dispatch_are_create_only(tmp_path: Path, monkeypatch) -> None:
    mpath, apath, manifest, policy = synthetic_context(tmp_path, monkeypatch)
    observed = []
    monkeypatch.setattr(host, "prepare_fixture", lambda *args: snapshot(manifest))
    monkeypatch.setattr(host, "readback", lambda *args, **kwargs: snapshot(manifest))
    monkeypatch.setattr(bootstrap.v4, "authorize", lambda *args: observed.append("v4-check"))

    def fake_collect(*args):
        observed.append("v4-collect")
        assert args == (mpath, apath, c.SUBJECT, c.ATTEMPT_ID)
        attempt = c.OUTPUT_ROOT / c.ATTEMPT_ID
        attempt.mkdir(parents=True, exist_ok=False)
        write(attempt / "summary.json", {"status": "INSUFFICIENT_VALIDATION_EVIDENCE"})
        write(attempt / "file_inventory.json", {"summary.json": sha(attempt / "summary.json")})
        return attempt

    monkeypatch.setattr(bootstrap, "collect", fake_collect)
    ready = bootstrap.host_check(mpath, apath)
    assert ready["result"] == "HOST_READINESS_RECORDED"
    assert json.loads(c.READINESS.read_text())["subject_programs_executed"] is False
    with pytest.raises(c.GateError, match="Create-only"):
        bootstrap.host_check(mpath, apath)
    done = bootstrap.run(mpath, apath)
    assert done["result"] == "RUN_RECORDED"
    assert done["status"] == "INSUFFICIENT_VALIDATION_EVIDENCE"
    assert observed == ["v4-check", "v4-check", "v4-collect"]
    assert (json.loads(c.RUN_RECEIPT.read_text())["attempt_inventory_sha256"] ==
            sha(c.OUTPUT_ROOT / c.ATTEMPT_ID / "file_inventory.json"))
    with pytest.raises(c.GateError, match="Create-only"):
        bootstrap.run(mpath, apath)


def test_host_verifier_rejects_resource_event_increase() -> None:
    before = verifier._events("oom 0\noom_kill 0\n")
    after = verifier._events("oom 1\noom_kill 0\n")
    assert after["oom"] != before["oom"]
    with pytest.raises(c.GateError, match="Host containment"):
        verifier._snapshot({"fixture_procs": []}, {"resources": {
            "aggregate_memory_bytes": 2147483648, "max_pids": 32}})


def test_host_verifier_rejects_nonzero_fixture_swap() -> None:
    manifest = {"resources": {"aggregate_memory_bytes": 2147483648, "max_pids": 32}}
    value = snapshot(manifest)
    verifier._snapshot(value, manifest)
    value["fixture_memory_swap_max"] = "1048576"
    with pytest.raises(c.GateError, match="Host containment"):
        verifier._snapshot(value, manifest)


def test_host_precheck_failure_is_preserved_without_source_execution(tmp_path: Path, monkeypatch) -> None:
    mpath, apath, _, _ = synthetic_context(tmp_path, monkeypatch)
    monkeypatch.setattr(host, "prepare_fixture", lambda *args: (_ for _ in ()).throw(
        c.GateError("missing delegated cpu")))
    outcome = bootstrap.host_check(mpath, apath)
    assert outcome["result"] == "HOST_PRECHECK_FAILED_CLOSED"
    receipt = json.loads(c.READINESS.read_text())
    assert receipt["subject_programs_executed"] is False
    assert receipt["failure"]["reason"] == "missing delegated cpu"


def test_host_and_v4_receipts_reconcile_synthetically(tmp_path: Path, monkeypatch) -> None:
    mpath, apath, manifest, _ = synthetic_context(tmp_path, monkeypatch)
    auth = json.loads(apath.read_text())
    auth.update(resource_policy_sha256=c.POLICY_SHA,
                source_clearance_verification_sha256=c.SEED_RECEIPT_SHA,
                source_decision_sha256=c.SOURCE_DECISION_SHA,
                v4_implementation_list_sha256=hashlib.sha256(b"{}").hexdigest(),
                host_wrapper_implementation_list_sha256=c.implementation_list_sha())
    write(apath, auth)
    monkeypatch.setattr(host, "prepare_fixture", lambda *args: snapshot(manifest))
    monkeypatch.setattr(host, "readback", lambda *args, **kwargs: snapshot(manifest))
    monkeypatch.setattr(bootstrap.v4, "authorize", lambda *args: None)

    def fake_collect(*args):
        attempt = c.OUTPUT_ROOT / c.ATTEMPT_ID
        attempt.mkdir(parents=True, exist_ok=False)
        write(attempt / "summary.json", {"status": "INSUFFICIENT_VALIDATION_EVIDENCE"})
        write(attempt / "file_inventory.json", {"summary.json": sha(attempt / "summary.json")})
        return attempt

    monkeypatch.setattr(bootstrap, "collect", fake_collect)
    bootstrap.host_check(mpath, apath)
    bootstrap.run(mpath, apath)
    v4_result = {"result": "PASS", "status": "INSUFFICIENT_VALIDATION_EVIDENCE",
                 "verified_retained_inputs": 3, "label_counts": {"DEFINED_PASS": 2,
                                                           "DEFINED_FAIL": 1},
                 "file_inventory_sha256": sha(c.OUTPUT_ROOT / c.ATTEMPT_ID / "file_inventory.json")}
    v4_receipt = tmp_path / "independent-v4.json"
    write(v4_receipt, v4_result)
    monkeypatch.setattr(verifier, "verify_attempt", lambda *args: v4_result)
    result = verifier.verify(v4_receipt)
    assert result["result"] == "HOST_AND_V4_RECONCILED"
    assert result["retained_inputs"] == 3
    changed = json.loads(c.RUN_RECEIPT.read_text())
    changed["after"]["fixture_memory_events"] = "oom 1\noom_kill 0\n"
    write(c.RUN_RECEIPT, changed)
    with pytest.raises(c.GateError, match="Containment event"):
        verifier.verify(v4_receipt)
