"""Separately gated disposable CLEAN real-source integration check.

This is a prospective engineering check, never an RQ1 observation.  Its
authorization, service and output scope differ from the four-run pilot.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from tools.full_rq1_stage_c3_v1.contract import require, sha

from . import contract as c, controller, host
from .verifier import _snapshot, _verify_run

MANIFEST = c.ROOT / "assessments/full-rq1-ivp-disposable-host-policy-v2-20261109/DISPOSABLE_CLEAN_MANIFEST_PENDING_v2.json"
AUTH = c.ROOT / "assessments/full-rq1-ivp-disposable-host-policy-v2-20261109/DISPOSABLE_CLEAN_AUTHORIZATION_PENDING_v2.json"
ATTEMPT = c.ROOT / "data/full-rq1-ivp-disposable-v2-20261109/ivp-grammar2fix-disposable-002"
READINESS = c.ROOT / "data/full-rq1-ivp-disposable-host-readiness-v2-20261109/ivp-grammar2fix-disposable-002.json"
RUN_RECEIPT = c.ROOT / "data/full-rq1-ivp-disposable-host-run-v2-20261109/ivp-grammar2fix-disposable-002.json"
CONFIRMATION = ("I authorize one disposable CLEAN full Grammar2Fix integration check for "
                "QuixBugs/is_valid_parenthesization, base seed 101, in the exact private "
                "create-only attempt ivp-grammar2fix-disposable-002 only; it is not a "
                "scientific RQ1 result.")


def _expected(pilot: dict) -> dict:
    expected = copy.deepcopy(pilot)
    expected.update({
        "campaign": "FULL_GRAMMAR2FIX_RQ1_IVP_DISPOSABLE_V2",
        "status": "PENDING_DISPOSABLE_REAL_SOURCE_AUTHORIZATION",
        "attempt_id": ATTEMPT.name,
        "output_root": str(ATTEMPT.parent),
        "host_readiness_path": str(READINESS),
        "host_run_receipt_path": str(RUN_RECEIPT),
        "service_unit": "string-isonoise-rq1-ivp-disposable-002.service",
        "control_group": "/system.slice/string-isonoise-rq1-ivp-disposable-002.service",
        "service_cgroup": "/sys/fs/cgroup/system.slice/string-isonoise-rq1-ivp-disposable-002.service",
        "required_researcher_confirmation": CONFIRMATION,
        "runs": pilot["runs"][:1],
    })
    expected["controller_cgroup"] = expected["service_cgroup"] + "/controller"
    expected["fixture_cgroup"] = expected["service_cgroup"] + "/fixture"
    expected["leaf_cgroups"] = {name: expected["fixture_cgroup"] + "/" + name
                                for name in ("worker", "call", "evaluation")}
    return expected


def static(*, allow_readiness: bool = False) -> tuple[dict, dict, dict, object]:
    pilot, policy, dataset, split = c.static()
    manifest = c.load(MANIFEST)
    require(manifest == _expected(pilot), "Disposable manifest differs from bound pilot except scope and one CLEAN arm")
    require(not ATTEMPT.exists() and not ATTEMPT.parent.exists() and
            (allow_readiness or not READINESS.exists()) and not RUN_RECEIPT.exists(),
            "Disposable output already exists")
    return manifest, policy, dataset, split


def authorized(*, allow_readiness: bool = False) -> tuple[dict, dict, dict, object]:
    manifest, policy, dataset, split = static(allow_readiness=allow_readiness)
    a = c.load(AUTH)
    require(a.get("status") == "APPROVED_DISPOSABLE_CLEAN_ONLY" and
            a.get("campaign") == manifest["campaign"] and
            a.get("manifest_sha256") == sha(MANIFEST) and
            a.get("resource_policy_sha256") == c.POLICY_SHA and
            a.get("accepted_validation_sha256") == c.DATASET_SHA and
            a.get("implementation_list_sha256") == c.implementation_list_sha() and
            a.get("attempt_id") == ATTEMPT.name and
            a.get("service_unit") == manifest["service_unit"] and
            a.get("permitted_run_ids") == ["clean-101"] and
            a.get("confirmation") == CONFIRMATION and
            type(a.get("researcher_name")) is str and a["researcher_name"].strip() and
            type(a.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", a["review_date"]),
            "Separate disposable CLEAN authorization absent or changed")
    if not allow_readiness:
        require(not READINESS.exists(), "Readiness receipt already exists")
    return manifest, policy, dataset, split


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
    require(sha(c.MANIFEST) == c.MANIFEST_SHA and sha(c.POLICY) == c.POLICY_SHA and
            sha(c.DATASET) == c.DATASET_SHA, "Disposable base binding changed")
    manifest, policy, dataset = c.load(MANIFEST), c.load(c.POLICY), c.load(c.DATASET)
    require(manifest == _expected(c.load(c.MANIFEST)),
            "Disposable scientific binding changed")
    authorization = c.load(AUTH)
    require(authorization.get("status") == "APPROVED_DISPOSABLE_CLEAN_ONLY" and
            authorization.get("manifest_sha256") == sha(MANIFEST) and
            authorization.get("implementation_list_sha256") == c.implementation_list_sha(),
            "Disposable authorization changed")
    from tools.full_rq1_stage_c3_v1.contract import FrozenSplit
    training = [tuple(json.loads(line)[0]) for line in Path(manifest["training_suite_path"]).read_text().splitlines() if line.strip()]
    split = FrozenSplit(dataset["validation"], training, tuple(manifest["protected_seed"]))
    ready, receipt = c.load(READINESS), c.load(RUN_RECEIPT)
    require(ready.get("result") == "HOST_READY_ONLY" and
            ready.get("subject_programs_executed") is False and
            receipt.get("result") == "RUN_RECORDED" and
            receipt.get("attempt") == str(ATTEMPT) and
            receipt.get("manifest_sha256") == sha(MANIFEST) and
            receipt.get("authorization_sha256") == sha(AUTH) and
            receipt.get("host_readiness_sha256") == sha(READINESS), "Disposable receipts changed")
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
    if row["status"] != "COMPLETED_UNVERIFIED":
        require(row.get("metrics") is None, "Incomplete disposable run has metrics")
        return {"result": "INCOMPLETE_DISPOSABLE_RECONCILED", "status": row["status"]}
    checked = _verify_run(manifest["runs"][0], ATTEMPT, dataset, split, manifest)
    return {"result": "DISPOSABLE_CLEAN_VERIFIED", "run": checked,
            "attempt_inventory_sha256": sha(ATTEMPT / "file_inventory.json")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("static-check", "host-check", "run", "verify"))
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
            value = verify()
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
