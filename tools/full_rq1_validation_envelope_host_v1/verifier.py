"""Read-only independent reconciliation of envelope evidence and private host receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tools.full_rq1_validation_envelope_v1.verifier import verify_attempt
from tools.full_rq1_validation_envelope_v1 import contract as envelope

from . import contract as c


def _events(raw: str) -> dict[str, int]:
    result = {}
    for line in raw.splitlines():
        parts = line.split()
        c.require(len(parts) == 2 and parts[1].isdecimal(), "Malformed cgroup event counter")
        result[parts[0]] = int(parts[1])
    return result


def _snapshot(value: object, manifest: dict) -> None:
    c.require(type(value) is dict, "Missing live host snapshot")
    systemd = value.get("systemd_identity", {})
    c.require(value.get("service_unit") == c.SERVICE_UNIT and
              value.get("fixture_cgroup") == str(c.FIXTURE) and
              value.get("controller_cgroup") == str(c.CONTROLLER) and
              value.get("uid") == 1000 and
              {"cpu", "memory", "pids"}.issubset(set(value.get("delegated_controllers", []))) and
              {"cpu", "memory", "pids"}.issubset(set(value.get("enabled_controllers", []))) and
              value.get("fixture_procs") == [] and
              value.get("fixture_pids_current") == "0" and
              value.get("unrelated_service_processes") == 0 and
              value.get("fixture_memory_max") == manifest["resources"]["aggregate_memory_bytes"] and
              value.get("fixture_memory_swap_max") == "0" and
              value.get("fixture_pids_max") == manifest["resources"]["max_pids"] and
              value.get("fixture_kill_writable") is True and
              systemd.get("ControlGroup") == c.CONTROL_GROUP and
              systemd.get("Delegate") == "yes" and
              systemd.get("DelegateSubgroup") == "controller" and
              systemd.get("User") == "thilina-jayaranga" and
              systemd.get("MainPID") == str(value.get("controller_pid")),
              "Host containment readback or cleanup mismatch")


def verify(envelope_receipt_path: Path) -> dict:
    """No cgroup creation and no benchmark execution."""
    manifest, auth = c.load(c.MANIFEST), c.load(c.AUTH)
    v4_list_sha = hashlib.sha256(json.dumps(manifest["implementation_sha256"], sort_keys=True,
                                            separators=(",", ":")).encode()).hexdigest()
    c.require(c.sha(c.MANIFEST) == c.MANIFEST_SHA and
              auth.get("status") == "APPROVED_EXECUTABLE_COLLECTION" and
              auth.get("manifest_sha256") == c.MANIFEST_SHA and
              auth.get("resource_policy_sha256") == c.POLICY_SHA and
              auth.get("source_clearance_verification_sha256") == c.SEED_RECEIPT_SHA and
              auth.get("source_decision_sha256") == c.SOURCE_DECISION_SHA and
              auth.get("v4_implementation_list_sha256") == v4_list_sha and
              auth.get("host_wrapper_implementation_list_sha256") == c.implementation_list_sha() and
              auth.get("envelope_adapter_implementation_list_sha256") == envelope.implementation_list_sha() and
              auth.get("collision_policy_implementation_list_sha256") == envelope.COLLISION_SHA and
              auth.get("envelope_config_sha256") == envelope.CONFIG_SHA and
              auth.get("envelope_preview_sha256") == envelope.PREVIEW_SHA and
              auth.get("envelope_methodology_acknowledgement") ==
              "Prospective envelope amendment adopted after disposable attempt 002 collision" and
              auth.get("no_automatic_retry") is True,
              "Final authorization or implementation changed")
    readiness = c.load(c.READINESS)
    run = c.load(c.RUN_RECEIPT)
    c.require(readiness.get("result") == "HOST_READY_ONLY" and
              readiness.get("authorization_sha256") == c.sha(c.AUTH) and
              run.get("host_readiness_receipt_sha256") == c.sha(c.READINESS) and
              run.get("authorization_sha256") == c.sha(c.AUTH) and
              run.get("manifest_sha256") == c.MANIFEST_SHA and
              run.get("resource_policy_sha256") == c.POLICY_SHA and
              run.get("host_wrapper_implementation_list_sha256") == c.implementation_list_sha() and
              run.get("service_unit") == c.SERVICE_UNIT and
              run.get("subject") == c.SUBJECT and run.get("attempt_id") == c.ATTEMPT_ID and
              run.get("attempt_path") == str(c.OUTPUT_ROOT / c.ATTEMPT_ID),
              "Host receipt or attempt binding changed")
    _snapshot(readiness["snapshot"], manifest)
    _snapshot(run["before"], manifest)
    _snapshot(run["after"], manifest)
    for field, names in (("fixture_memory_events", ("oom", "oom_kill")),
                         ("fixture_pids_events", ("max",))):
        before = _events(run["before"][field])
        after = _events(run["after"][field])
        c.require(all(after.get(name, 0) == before.get(name, 0) for name in names),
                  "Containment event during alleged clean collection")
    attempt = c.OUTPUT_ROOT / c.ATTEMPT_ID
    c.require(run.get("attempt_inventory_sha256") == c.sha(attempt / "file_inventory.json"),
              "envelope attempt inventory differs from host receipt")
    independent = verify_attempt(attempt)
    envelope_receipt = c.load(envelope_receipt_path)
    c.require(independent == envelope_receipt and
              envelope_receipt.get("file_inventory_sha256") == run["attempt_inventory_sha256"] and
              run.get("attempt_status") == envelope_receipt.get("status") and
              run.get("failure") is None,
              "envelope independent result or host outcome changed")
    return {"result": "HOST_AND_ENVELOPE_RECONCILED", "subject": c.SUBJECT,
            "attempt_id": c.ATTEMPT_ID, "envelope_result": envelope_receipt["result"],
            "envelope_status": envelope_receipt["status"],
            "retained_inputs": envelope_receipt["verified_retained_inputs"],
            "label_counts": envelope_receipt["label_counts"],
            "envelope_receipt_sha256": c.sha(envelope_receipt_path),
            "host_readiness_sha256": c.sha(c.READINESS),
            "host_run_sha256": c.sha(c.RUN_RECEIPT),
            "rq1_subject_eligibility": "NOT_DETERMINED"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--envelope-receipt", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        c.require(not args.receipt.exists() and not args.receipt.is_relative_to(c.OUTPUT_ROOT),
                  "Independent host receipt must be create-only and outside envelope output")
        result = verify(args.envelope_receipt)
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        with args.receipt.open("x", encoding="utf-8") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print(json.dumps(result, sort_keys=True))
        return 0 if result["envelope_result"] == "PASS" else 3
    except (c.GateError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"result": "VERIFICATION_FAILED", "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
