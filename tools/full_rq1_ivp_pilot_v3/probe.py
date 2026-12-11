"""Separately gated disposable CLEAN real-source integration check.

This is a prospective engineering check, never an RQ1 observation.  Its
authorization, service and output scope differ from the four-run pilot.
"""

from __future__ import annotations

import argparse
import json
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from tools.full_rq1_stage_c3_v1.contract import require, sha

from . import contract as c, controller, host
from .verifier import _snapshot, _verify_run

MANIFEST, AUTH = c.MANIFEST, c.AUTH
ATTEMPT, READINESS, RUN_RECEIPT = c.ATTEMPT, c.READINESS, c.RUN_RECEIPT
CONFIRMATION = c.CONFIRMATION


def static(*, allow_readiness: bool = False):
    return c.static(allow_readiness=allow_readiness)


def authorized(*, allow_readiness: bool = False):
    return c.authorized(allow_readiness=allow_readiness)


def host_check() -> dict:
    manifest, policy, _, _ = authorized()
    snapshot, failure = None, None
    try:
        snapshot = host.prepare(manifest, policy)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "reason": str(exc),
                   "traceback": traceback.format_exc()}
    receipt = {"result": "HOST_READY_ONLY" if failure is None else "HOST_PRECHECK_FAILED_CLOSED",
               "observed_at_utc": datetime.now(timezone.utc).isoformat(),
               "manifest_sha256": sha(MANIFEST), "authorization_sha256": sha(AUTH),
               "implementation_list_sha256": c.implementation_list_sha(),
               "policy_sha256": c.POLICY_SHA, "snapshot": snapshot, "failure": failure,
               "subject_programs_executed": False}
    controller._save_receipt(READINESS, receipt)
    return {"result": receipt["result"], "receipt": str(READINESS),
            "receipt_sha256": sha(READINESS)}


def run() -> dict:
    manifest, policy, dataset, split = authorized(allow_readiness=True)
    ready = c.load(READINESS)
    require(ready.get("result") == "HOST_READY_ONLY" and
            ready.get("manifest_sha256") == sha(MANIFEST) and
            ready.get("authorization_sha256") == sha(AUTH) and
            ready.get("implementation_list_sha256") == c.implementation_list_sha() and
            ready.get("policy_sha256") == c.POLICY_SHA and
            ready.get("subject_programs_executed") is False,
            "Disposable host readiness receipt missing or changed")
    _snapshot(ready["snapshot"], manifest, policy)
    require(not RUN_RECEIPT.exists(), "Disposable run receipt already exists")
    before = host.prepare(manifest, policy)
    ATTEMPT.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    row, failure = None, None
    try:
        row = controller._run_one(manifest["runs"][0], manifest, policy, split, ATTEMPT)
    except BaseException as exc:
        failure = {"stage": "INTEGRATION_ERROR", "type": type(exc).__name__,
                   "reason": str(exc), "traceback": traceback.format_exc()}
        row = {"run_id": "clean-101", "status": "INCOMPLETE_INTEGRATION", "metrics": None}
    finally:
        try:
            after = host.readback(manifest, policy, require_empty=True)
        except BaseException as exc:
            after = None
            failure = dict(failure or {}, cleanup_failure={"type": type(exc).__name__, "reason": str(exc)})
        complete = row["status"] == "COMPLETED_UNVERIFIED" and failure is None
        summary = {"status": "COMPLETE_UNVERIFIED" if complete else "INCOMPLETE",
                   "scientific_rq1_result": False, "attempt_id": ATTEMPT.name,
                   "run_results": [row], "failure": failure,
                   "manifest_sha256": sha(MANIFEST),
                   "source_validation_dataset_sha256": c.DATASET_SHA,
                   "elapsed_seconds": time.monotonic() - started}
        controller._new_json(ATTEMPT / "summary.json", summary)
        inventory_sha = controller._inventory(ATTEMPT)
        receipt = {"result": "RUN_RECORDED" if after is not None else "CLEANUP_UNVERIFIED",
                   "attempt": str(ATTEMPT), "manifest_sha256": sha(MANIFEST),
                   "authorization_sha256": sha(AUTH), "policy_sha256": c.POLICY_SHA,
                   "implementation_list_sha256": c.implementation_list_sha(),
                   "host_readiness_sha256": sha(READINESS), "before": before, "after": after,
                   "attempt_inventory_sha256": inventory_sha,
                   "summary_status": summary["status"], "failure": failure}
        controller._save_receipt(RUN_RECEIPT, receipt)
    return {"result": receipt["result"], "status": summary["status"],
            "attempt": str(ATTEMPT)}


def verify() -> dict:
    manifest, policy, dataset, split = c.bindings()
    c.verify_approval(manifest)
    ready, receipt = c.load(READINESS), c.load(RUN_RECEIPT)
    require(ready.get("result") == "HOST_READY_ONLY" and
            ready.get("subject_programs_executed") is False and
            receipt.get("result") == "RUN_RECORDED" and
            receipt.get("attempt") == str(ATTEMPT) and
            receipt.get("manifest_sha256") == sha(MANIFEST) and
            receipt.get("authorization_sha256") == sha(AUTH) and
            receipt.get("host_readiness_sha256") == sha(READINESS) and
            ready.get("manifest_sha256") == sha(MANIFEST) and
            ready.get("authorization_sha256") == sha(AUTH) and
            ready.get("implementation_list_sha256") == c.implementation_list_sha() and
            ready.get("policy_sha256") == c.POLICY_SHA and
            receipt.get("implementation_list_sha256") == c.implementation_list_sha() and
            receipt.get("policy_sha256") == c.POLICY_SHA, "Disposable receipts changed")
    for snapshot in (ready["snapshot"], receipt["before"], receipt["after"]):
        _snapshot(snapshot, manifest, policy)
    inventory = c.load(ATTEMPT / "file_inventory.json")
    actual = {str(p.relative_to(ATTEMPT)): sha(p) for p in sorted(ATTEMPT.rglob("*"))
              if p.is_file() and p.name != "file_inventory.json"}
    require(inventory == actual and receipt["attempt_inventory_sha256"] == sha(ATTEMPT / "file_inventory.json"),
            "Disposable raw evidence changed")
    summary = c.load(ATTEMPT / "summary.json")
    require(summary.get("scientific_rq1_result") is False and
            summary.get("manifest_sha256") == sha(MANIFEST) and
            summary.get("source_validation_dataset_sha256") == c.DATASET_SHA and
            len(summary.get("run_results", [])) == 1 and
            summary["run_results"][0].get("run_id") == "clean-101",
            "Disposable scope changed")
    row = summary["run_results"][0]
    require(row.get("run_id") == "clean-101" and summary.get("attempt_id") == ATTEMPT.name,
            "Disposable outcome identity changed")
    if row["status"] != "COMPLETED_UNVERIFIED":
        require(summary.get("status") == "INCOMPLETE" and row.get("metrics") is None and
                row.get("status") in {"INCOMPLETE_LEARNING", "INCOMPLETE_EVALUATION", "INCOMPLETE_INTEGRATION"},
                "Incomplete disposable run has metrics or unsupported status")
        return {"result": "INCOMPLETE_DISPOSABLE_RECONCILED", "status": row["status"]}
    require(summary.get("status") == "COMPLETE_UNVERIFIED" and summary.get("failure") is None and
            receipt.get("failure") is None, "Incomplete evidence was marked complete")
    for field, names in (("fixture_memory_events", ("oom", "oom_kill")),
                         ("fixture_pids_events", ("max",))):
        from .verifier import _events
        before, after = _events(receipt["before"][field]), _events(receipt["after"][field])
        require(all(before.get(name, 0) == after.get(name, 0) for name in names),
                "Containment event during alleged complete disposable run")
    checked = _verify_run(manifest["runs"][0], ATTEMPT, dataset, split, manifest)
    return {"result": "DISPOSABLE_CLEAN_VERIFIED", "run": checked,
            "attempt_inventory_sha256": sha(ATTEMPT / "file_inventory.json")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("static-check", "host-check", "run", "verify"))
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "static-check":
            authorized()
            value = {"result": "STATIC_AUTHORIZATION_PASS"}
        elif args.action == "host-check":
            value = host_check()
        elif args.action == "run":
            value = run()
        else:
            require(args.receipt is not None and not args.receipt.exists() and
                    not args.receipt.is_relative_to(ATTEMPT),
                    "Independent receipt must be create-only outside attempt")
            value = verify()
            controller._new_json(args.receipt, value)
        print(json.dumps(value, sort_keys=True))
        success = (value["result"] in {"STATIC_AUTHORIZATION_PASS", "HOST_READY_ONLY",
                                       "RUN_RECORDED", "DISPOSABLE_CLEAN_VERIFIED"} and
                   value.get("status") != "INCOMPLETE")
        return 0 if success else 3
    except BaseException as exc:
        print(json.dumps({"result": "FAIL_CLOSED", "error_type": type(exc).__name__,
                          "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
