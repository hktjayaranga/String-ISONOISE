"""Fresh private service for exactly one V4 validation attempt; no defaults."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from tools.full_rq1_validation_v4 import contract as v4
from tools.full_rq1_validation_envelope_v1.collector import collect
from tools.full_rq1_validation_envelope_v1.contract import authorize_context

from . import contract as c, host


def _save_new(path: Path, data: dict) -> None:
    c.require(not path.exists() and not path.parent.exists(), "Create-only host evidence exists")
    path.parent.mkdir(parents=True, exist_ok=False)
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def _readiness(manifest: dict, authorization_path: Path) -> dict:
    receipt = c.load(c.READINESS)
    snapshot = receipt.get("snapshot", {})
    systemd = snapshot.get("systemd_identity", {})
    c.require(receipt.get("result") == "HOST_READY_ONLY" and
              receipt.get("manifest_sha256") == c.MANIFEST_SHA and
              receipt.get("authorization_sha256") == c.sha(authorization_path) and
              receipt.get("resource_policy_sha256") == c.POLICY_SHA and
              receipt.get("host_wrapper_implementation_list_sha256") == c.implementation_list_sha() and
              receipt.get("service_unit") == c.SERVICE_UNIT and
              receipt.get("fixture_cgroup") == str(c.FIXTURE) and
              receipt.get("subject_programs_executed") is False and
              snapshot.get("fixture_procs") == [] and
              snapshot.get("fixture_memory_max") == manifest["resources"]["aggregate_memory_bytes"] and
              snapshot.get("fixture_memory_swap_max") == "0" and
              snapshot.get("fixture_pids_max") == manifest["resources"]["max_pids"] and
              snapshot.get("fixture_kill_writable") is True and
              snapshot.get("unrelated_service_processes") == 0 and
              systemd.get("ControlGroup") == c.CONTROL_GROUP and
              systemd.get("Delegate") == "yes" and
              systemd.get("DelegateSubgroup") == "controller" and
              systemd.get("User") == "thilina-jayaranga",
              "Prior host-only receipt is not bound or lacks containment evidence")
    return receipt


def host_check(manifest_path: Path, authorization_path: Path) -> dict:
    manifest, policy, _ = c.approved(manifest_path, authorization_path)
    c.require(not c.READINESS.exists() and not c.READINESS.parent.exists(),
              "Create-only host readiness output exists")
    snapshot = None
    failure = None
    try:
        snapshot = host.prepare_fixture(manifest, policy)
        # The official V4 authorization check runs only after the private fixture exists.
        authorize_context(manifest_path, authorization_path)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "reason": str(exc)}
    receipt = {
        "result": "HOST_READY_ONLY" if failure is None else "HOST_PRECHECK_FAILED_CLOSED",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": c.sha(manifest_path),
        "authorization_sha256": c.sha(authorization_path),
        "resource_policy_sha256": c.sha(c.POLICY),
        "host_wrapper_implementation_list_sha256": c.implementation_list_sha(),
        "service_unit": c.SERVICE_UNIT, "fixture_cgroup": str(c.FIXTURE),
        "snapshot": snapshot, "failure": failure, "subject_programs_executed": False,
    }
    _save_new(c.READINESS, receipt)
    return {"result": "HOST_READINESS_RECORDED" if failure is None else "HOST_PRECHECK_FAILED_CLOSED",
            "receipt": str(c.READINESS),
            "receipt_sha256": c.sha(c.READINESS), "subject_programs_executed": False}


def run(manifest_path: Path, authorization_path: Path) -> dict:
    manifest, policy, _ = c.approved(manifest_path, authorization_path)
    _readiness(manifest, authorization_path)
    c.require(not c.RUN_RECEIPT.exists() and not c.RUN_RECEIPT.parent.exists(),
              "Create-only host run receipt exists")
    started = datetime.now(timezone.utc).isoformat()
    before = after = None
    failure = None
    attempt_status = None
    try:
        before = host.prepare_fixture(manifest, policy)
        authorize_context(manifest_path, authorization_path)
        attempt = collect(manifest_path, authorization_path, c.SUBJECT, c.ATTEMPT_ID)
        attempt_status = c.load(attempt / "summary.json")["status"]
        after = host.readback(manifest, policy, require_empty=True)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "reason": str(exc)}
        if before is not None and after is None:
            try:
                after = host.readback(manifest, policy, require_empty=True)
            except BaseException as cleanup_error:
                failure["cleanup_error"] = {"type": type(cleanup_error).__name__,
                                            "reason": str(cleanup_error)}
    attempt_path = c.OUTPUT_ROOT / c.ATTEMPT_ID
    receipt = {
        "result": "RUN_RECORDED" if failure is None else "RUN_FAILED_CLOSED",
        "started_at_utc": started, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "subject": c.SUBJECT, "attempt_id": c.ATTEMPT_ID,
        "manifest_sha256": c.sha(manifest_path),
        "authorization_sha256": c.sha(authorization_path),
        "resource_policy_sha256": c.sha(c.POLICY),
        "host_wrapper_implementation_list_sha256": c.implementation_list_sha(),
        "host_readiness_receipt_sha256": c.sha(c.READINESS),
        "service_unit": c.SERVICE_UNIT,
        "before": before, "after": after,
        "attempt_path": str(attempt_path),
        "attempt_status": attempt_status, "failure": failure,
        "attempt_inventory_sha256": (c.sha(attempt_path / "file_inventory.json")
                                     if (attempt_path / "file_inventory.json").is_file() else None),
        "scientific_eligibility": "NOT_DETERMINED",
    }
    _save_new(c.RUN_RECEIPT, receipt)
    return {"result": receipt["result"], "status": attempt_status,
            "failure": failure, "attempt": str(attempt_path),
            "host_run_receipt": str(c.RUN_RECEIPT),
            "host_run_receipt_sha256": c.sha(c.RUN_RECEIPT)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("static-check", "host-check", "collect"))
    parser.add_argument("--manifest", type=Path, default=c.MANIFEST)
    parser.add_argument("--authorization", type=Path, default=c.AUTH)
    args = parser.parse_args(argv)
    try:
        if args.action == "static-check":
            c.approved(args.manifest, args.authorization)
            result = {"result": "STATIC_AUTHORIZATION_PASS", "subject": c.SUBJECT,
                      "attempt_id": c.ATTEMPT_ID}
        elif args.action == "host-check":
            result = host_check(args.manifest, args.authorization)
        else:
            result = run(args.manifest, args.authorization)
        print(json.dumps(result, sort_keys=True))
        successful = (result.get("result") in
                      {"STATIC_AUTHORIZATION_PASS", "HOST_READINESS_RECORDED", "RUN_RECORDED"} and
                      result.get("status") != "INCOMPLETE")
        return 0 if successful else 3
    except (c.GateError, v4.ContractError, OSError, ValueError, KeyError,
            json.JSONDecodeError) as exc:
        print(json.dumps({"result": "FAIL_CLOSED", "error_type": type(exc).__name__,
                          "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
