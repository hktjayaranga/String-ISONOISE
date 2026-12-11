"""Synthetic-only seed-clearance tests: never import or execute benchmark sources."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

from tools.full_rq1_seed_clearance_v1 import contract as c, controller, host, host_bootstrap, verifier


PREPARED = c.ROOT / "assessments/full-rq1-seed-clearance-v1-20261109"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, sort_keys=True) + "\n", encoding="utf-8")


def test_host_rejects_wrong_uid_before_fixture(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(host.os, "getuid", lambda: 999)
    monkeypatch.setattr(host, "_mount_rw", lambda: True)
    with pytest.raises(c.GateError, match="Wrong UID"):
        host._service_preconditions({"service_uid": 1000})


def _fake_cgroup(tmp_path: Path, monkeypatch, *, unrelated: bool = False) -> tuple[Path, Path]:
    service = tmp_path / "private.service"
    controller = service / "controller"
    controller.mkdir(parents=True)
    (service / "cgroup.procs").write_text("")
    (service / "cgroup.controllers").write_text("cpu memory pids")
    (service / "cgroup.subtree_control").write_text("cpu memory pids")
    (controller / "cgroup.procs").write_text(str(os.getpid()))
    if unrelated:
        (service / "unrelated").mkdir()
    monkeypatch.setattr(c, "CGROUP_ROOT", service)
    monkeypatch.setattr(c, "CONTROLLER", controller)
    monkeypatch.setattr(c, "FIXTURE", service / "fixture")
    monkeypatch.setattr(host, "_mount_rw", lambda: True)
    monkeypatch.setattr(host, "_self_group", lambda: controller)
    monkeypatch.setattr(host, "_systemd_identity", lambda: {
        "ControlGroup": c.CONTROL_GROUP, "Delegate": "yes",
        "DelegateSubgroup": "controller", "User": "thilina-jayaranga",
        "MainPID": str(os.getpid())})
    monkeypatch.setattr(host.os, "getxattr", lambda *args: b"1")
    return service, controller


def test_host_rejects_unrelated_cgroup(tmp_path: Path, monkeypatch) -> None:
    _fake_cgroup(tmp_path, monkeypatch, unrelated=True)
    with pytest.raises(c.GateError, match="unrelated or old"):
        host._service_preconditions({"service_uid": os.getuid()})


def test_host_prepares_owner_only_empty_fixture_and_reads_limits(tmp_path: Path, monkeypatch) -> None:
    service, _ = _fake_cgroup(tmp_path, monkeypatch)
    original_mkdir = Path.mkdir

    def kernel_fixture_mkdir(path, *args, **kwargs):
        original_mkdir(path, *args, **kwargs)
        if path == service / "fixture":
            for name, value in {
                "cgroup.procs": "", "cgroup.kill": "", "cgroup.subtree_control": "",
                "memory.max": "max", "pids.max": "max", "memory.swap.max": "max",
                "memory.current": "0", "pids.current": "0", "memory.events": "oom 0\noom_kill 0\n",
                "pids.events": "max 0\n", "cpu.stat": "usage_usec 0\n", "cpu.max": "max 100000",
            }.items():
                (path / name).write_text(value)

    monkeypatch.setattr(Path, "mkdir", kernel_fixture_mkdir)
    policy = {"aggregate_memory_bytes": 2147483648, "max_pids": 32}
    result = host.prepare_fixture({"service_uid": os.getuid()}, policy)
    assert result["fixture_memory_max"] == 2147483648
    assert result["fixture_pids_max"] == 32
    assert result["fixture_procs"] == []
    assert result["unrelated_service_processes"] == 0
    with pytest.raises(c.GateError, match="unrelated or old"):
        host.prepare_fixture({"service_uid": os.getuid()}, policy)


def test_host_only_receipt_is_create_only_and_executes_no_source(tmp_path: Path, monkeypatch) -> None:
    receipt = tmp_path / "readiness/receipt.json"
    monkeypatch.setattr(c, "HOST_RECEIPT", receipt)
    monkeypatch.setattr(c, "host_authorized", lambda *args: ({"service_uid": 1000,
        "resource_policy_sha256": "a" * 64, "implementation_list_sha256": "b" * 64}, {}, {}))
    monkeypatch.setattr(host_bootstrap.host, "prepare_fixture", lambda *args: {"fixture_procs": []})
    monkeypatch.setattr(c, "SERVICE_UNIT", "synthetic.service")
    monkeypatch.setattr(c, "CONTROL_GROUP", "/synthetic.service")
    monkeypatch.setattr(c, "FIXTURE", tmp_path / "fixture")
    manifest = tmp_path / "manifest.json"
    write(manifest, {"synthetic": True})
    host_auth = tmp_path / "host_auth.json"
    write(host_auth, {"synthetic": True})
    result = host_bootstrap.host_check(manifest, host_auth)
    assert result["result"] == "HOST_READINESS_RECORDED"
    assert json.loads(receipt.read_text())["subject_programs_executed"] is False
    with pytest.raises(c.GateError, match="already exists"):
        host_bootstrap.host_check(manifest, host_auth)


def test_execution_authorization_rejected_before_host_mutation(tmp_path: Path, monkeypatch) -> None:
    manifest, auth = tmp_path / "manifest.json", tmp_path / "auth.json"
    write(manifest, {"synthetic": True})
    write(auth, {"status": "PENDING"})
    monkeypatch.setattr(c, "static", lambda path: ({"resource_policy_sha256": "a" * 64,
                                                    "implementation_list_sha256": "b" * 64}, {}))
    called = []
    monkeypatch.setattr(host_bootstrap.host, "prepare_fixture", lambda *args: called.append(True))
    assert host_bootstrap.main(["run", "--manifest", str(manifest),
                                "--authorization", str(auth)]) == 2
    assert not called


def _synthetic_attempt(tmp_path: Path, monkeypatch) -> Path:
    buggy, golden = tmp_path / "buggy.py", tmp_path / "golden.py"
    buggy.write_text("def is_valid_parenthesization(s): return True\n")
    golden.write_text("def is_valid_parenthesization(s): return False\n")
    monkeypatch.setattr(c, "BUGGY", buggy)
    monkeypatch.setattr(c, "GOLDEN", golden)
    source_sha = {"buggy": digest(buggy), "golden": digest(golden)}
    monkeypatch.setattr(c, "SOURCE_HASHES", source_sha)
    monkeypatch.setattr(c, "OUTPUT", tmp_path / "data/attempt")
    monkeypatch.setattr(c, "HOST_RECEIPT", tmp_path / "readiness.json")
    monkeypatch.setattr(c, "HOST_AUTH", tmp_path / "host_auth.json")
    monkeypatch.setattr(verifier, "ATTEMPT", c.OUTPUT)
    monkeypatch.setattr(verifier, "SOURCE_SHA", source_sha)
    v4 = c.ROOT / "tools/full_rq1_validation_v4"
    manifest = {
        "campaign": c.CAMPAIGN, "subject": c.SUBJECT,
        "attempt_id": c.ATTEMPT, "protected_input": c.INPUT,
        "protected_input_sha256": c.INPUT_SHA256,
        "output_path": str(c.OUTPUT), "source_sha256": source_sha,
        "resource_policy_sha256": "", "source_paths": {"buggy": str(buggy), "golden": str(golden)},
        "interpreter_path": sys.executable, "interpreter_sha256": digest(Path(sys.executable)),
        "service_unit": c.SERVICE_UNIT, "fixture_cgroup": "/synthetic/private/fixture",
        "controller_cgroup": "/synthetic/private/controller",
        "control_group": c.CONTROL_GROUP, "service_uid": os.getuid(),
        "implementation_sha256": {n: digest(c.PACKAGE / n) for n in c.FILES},
        "v4_implementation_sha256": {n: digest(v4 / n) for n in
            ("__init__.py", "contract.py", "execution.py", "python_worker.py",
             "collector.py", "verifier.py", "cli.py")},
        "required_confirmation": c.CONFIRMATION,
        "required_host_confirmation": c.HOST_CONFIRMATION,
        "clearance_wall_seconds": 15,
        "maximum_role_calls": 2,
    }
    policy = {"cgroup_path": manifest["fixture_cgroup"], "aggregate_memory_bytes": 2147483648,
              "max_pids": 32, "per_call_wall_seconds": 2,
              "whole_attempt_seconds": 3600, "address_space_bytes": 1610612736,
              "call_cpu_soft_seconds": 3, "call_cpu_hard_seconds": 4,
              "output_cap_bytes": 4194304, "file_cap_bytes": 67108864,
              "kill_grace_seconds": 2}
    policy_path = tmp_path / "policy.json"
    write(policy_path, policy)
    manifest["resource_policy_path"] = str(policy_path)
    manifest["resource_policy_sha256"] = digest(policy_path)
    manifest["implementation_list_sha256"] = hashlib.sha256(
        json.dumps(manifest["implementation_sha256"], sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    manifest_path = tmp_path / "manifest.json"
    write(manifest_path, manifest)
    write(c.HOST_AUTH, {"status": "APPROVED_HOST_READINESS_ONLY",
                        "manifest_sha256": digest(manifest_path),
                        "resource_policy_sha256": digest(policy_path),
                        "implementation_list_sha256": manifest["implementation_list_sha256"],
                        "confirmation": c.HOST_CONFIRMATION,
                        "researcher_name": "Synthetic Researcher", "review_date": "2026-11-09"})
    readiness = {"result": "HOST_READY_ONLY", "manifest_sha256": digest(manifest_path),
                 "host_authorization_sha256": digest(c.HOST_AUTH),
                 "resource_policy_sha256": digest(policy_path),
                 "implementation_list_sha256": manifest["implementation_list_sha256"],
                 "service_unit": c.SERVICE_UNIT,
                 "fixture_cgroup": manifest["fixture_cgroup"],
                 "snapshot": {"observed_at_utc": "2026-11-09T00:00:00+00:00",
                    "fixture_procs": [], "fixture_memory_max": 2147483648,
                    "fixture_pids_max": 32, "fixture_kill_writable": True,
                    "unrelated_service_processes": 0,
                    "systemd_identity": {"ControlGroup": c.CONTROL_GROUP, "Delegate": "yes",
                        "DelegateSubgroup": "controller", "User": "thilina-jayaranga"}},
                 "subject_programs_executed": False}
    write(c.HOST_RECEIPT, readiness)
    auth = {"status": "APPROVED_TWO_CALL_SOURCE_CLEARANCE",
            "manifest_sha256": digest(manifest_path),
            "resource_policy_sha256": digest(policy_path),
            "host_readiness_receipt_sha256": digest(c.HOST_RECEIPT),
            "confirmation": c.CONFIRMATION, "maximum_role_calls": 2,
            "campaign": c.CAMPAIGN, "subject": c.SUBJECT,
            "attempt_id": c.ATTEMPT, "output_path": str(c.OUTPUT),
            "service_unit": c.SERVICE_UNIT,
            "implementation_list_sha256": manifest["implementation_list_sha256"],
            "researcher_name": "Synthetic Researcher", "review_date": "2026-11-09"}
    auth_path = tmp_path / "auth.json"
    write(auth_path, auth)

    def fake_eval(subject, value, attempt, index, resources, deadline):
        assert subject["python_return_type"] == "bool" and value == ("((",)
        case = attempt / "calls/000"
        case.mkdir()
        args = case / "args.json"
        args.write_bytes(b'["(("]\n')
        records = {}
        for role, value in (("buggy", True), ("golden", False)):
            evidence = case / role
            evidence.mkdir()
            stdout, stderr = evidence / "stdout.bin", evidence / "stderr.bin"
            stdout.write_bytes(b"")
            stderr.write_bytes(b"")
            result = case / f"{role}-result.json"
            write(result, {"status": "RETURNED", "type": "bool", "value": value})
            records[role] = {
                "argv": [sys.executable, "-I", str(v4 / "python_worker.py"),
                         str(attempt / f"{role}.py"), "is_valid_parenthesization",
                         str(args), str(result)],
                "cgroup_path": policy["cgroup_path"], "returncode": 0,
                "timed_out": False, "output_cap_hit": False, "wall_limit_seconds": 2,
                "stdout_path": str(stdout), "stdout_sha256": digest(stdout), "stdout_bytes": 0,
                "stderr_path": str(stderr), "stderr_sha256": digest(stderr), "stderr_bytes": 0,
                "result_path": str(result), "result_sha256": digest(result),
            }
        return {"outcome": "DEFINED_FAIL", "records": records,
                "args_path": str(args), "args_sha256": digest(args)}

    def fake_readback(manifest, policy, *, require_empty):
        return {"service_unit": c.SERVICE_UNIT, "fixture_cgroup": manifest["fixture_cgroup"],
                "controller_cgroup": manifest["controller_cgroup"],
                "systemd_identity": {"ControlGroup": c.CONTROL_GROUP, "Delegate": "yes",
                    "DelegateSubgroup": "controller", "User": "thilina-jayaranga",
                    "MainPID": str(os.getpid())},
                "controller_pid": os.getpid(), "uid": os.getuid(),
                "fixture_memory_max": 2147483648, "fixture_pids_max": 32,
                "fixture_procs": [], "unrelated_service_processes": 0,
                "fixture_kill_writable": True,
                "fixture_memory_events": "oom 0\noom_kill 0\n",
                "fixture_pids_events": "max 0\n"}

    monkeypatch.setattr(controller, "evaluate_python", fake_eval)
    monkeypatch.setattr(controller, "readback", fake_readback)
    monkeypatch.setattr(c, "approved", lambda *args: (manifest, policy, auth))
    attempt, status = controller.run(manifest_path, auth_path, manifest, policy, auth)
    assert status == "PROVISIONAL_DEFINED_FAIL_AWAITING_INDEPENDENT_VERIFICATION"
    return attempt


def test_two_call_synthetic_evidence_is_independently_reconstructed(tmp_path: Path, monkeypatch) -> None:
    attempt = _synthetic_attempt(tmp_path, monkeypatch)
    result = verifier.verify(attempt)
    assert result["result"] == "VERIFIED_DEFINED_FAIL"
    assert result["role_calls"] == 2
    assert result["buggy_value"] is True and result["golden_value"] is False


def test_independent_verifier_rejects_raw_tampering(tmp_path: Path, monkeypatch) -> None:
    attempt = _synthetic_attempt(tmp_path, monkeypatch)
    target = attempt / "calls/000/golden-result.json"
    write(target, {"status": "RETURNED", "type": "bool", "value": True})
    with pytest.raises(verifier.VerificationError, match="inventory mismatch"):
        verifier.verify(attempt)


def test_invalid_boolean_evidence_remains_incomplete(tmp_path: Path, monkeypatch) -> None:
    attempt = _synthetic_attempt(tmp_path, monkeypatch)
    raw = attempt / "calls/000/buggy-result.json"
    write(raw, {"status": "RETURNED", "type": "int", "value": 1})
    execution_path = attempt / "execution.json"
    execution = json.loads(execution_path.read_text())
    execution["outcome"] = "INCONCLUSIVE"
    execution["reason"] = "buggy non-Boolean RETURNED"
    execution["records"] = {"buggy": execution["records"]["buggy"]}
    execution["records"]["buggy"]["result_sha256"] = digest(raw)
    write(execution_path, execution)
    summary_path = attempt / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary.update(status="INCOMPLETE_UNLABELLED", outcome="INCONCLUSIVE",
                   role_calls_recorded=1)
    write(summary_path, summary)
    write(attempt / "file_inventory.json", controller._inventory(attempt))
    verified = verifier.verify(attempt)
    assert verified["result"] == "INCOMPLETE_RECONCILED"
    assert "buggy_value" not in verified and "golden_value" not in verified


def test_create_only_clearance_attempt(tmp_path: Path, monkeypatch) -> None:
    attempt = _synthetic_attempt(tmp_path, monkeypatch)
    assert attempt.exists()
    with pytest.raises(c.GateError, match="already exists"):
        controller.run(tmp_path / "manifest.json", tmp_path / "auth.json", {}, {}, {})


def test_real_static_bindings_without_source_execution(tmp_path: Path) -> None:
    manifest_path = PREPARED / "PROTECTED_SEED_CLEARANCE_MANIFEST_PENDING_v1.json"
    manifest, policy = c.static(manifest_path)
    assert manifest["subject"] == c.SUBJECT
    assert policy["per_call_wall_seconds"] == 2
    changed = dict(manifest, resource_policy_sha256="0" * 64)
    altered = tmp_path / "altered.json"
    write(altered, changed)
    with pytest.raises(c.GateError, match="Resource policy fingerprint"):
        c.static(altered)


def test_pending_host_and_source_approvals_fail_closed(tmp_path: Path, monkeypatch) -> None:
    manifest_path = tmp_path / "manifest.json"
    host_auth_path = tmp_path / "host_auth.json"
    run_auth_path = tmp_path / "run_auth.json"
    write(manifest_path, {"synthetic": True})
    write(host_auth_path, {"status": "PENDING_RESEARCHER_HOST_READINESS"})
    write(run_auth_path, {"status": "PENDING_RESEARCHER_TWO_CALL_CLEARANCE"})
    monkeypatch.setattr(c, "HOST_AUTH", host_auth_path)
    monkeypatch.setattr(c, "RUN_AUTH", run_auth_path)
    monkeypatch.setattr(c, "HOST_RECEIPT", tmp_path / "missing_readiness.json")
    monkeypatch.setattr(c, "static", lambda path: ({"resource_policy_sha256": "a" * 64,
                                                    "implementation_list_sha256": "b" * 64}, {}))
    with pytest.raises(c.GateError, match="Host-only researcher authorization"):
        c.host_authorized(manifest_path, host_auth_path)
    with pytest.raises(c.GateError, match="Researcher authorization scope"):
        c.approved(manifest_path, run_auth_path)
