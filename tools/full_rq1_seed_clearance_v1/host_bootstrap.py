"""Fresh-service host precheck and separately approved two-call dispatch."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import contract as c
from . import controller, host


def host_check(manifest_path: Path, host_auth_path: Path) -> dict:
    manifest, policy, _ = c.host_authorized(manifest_path, host_auth_path)
    c.require(not c.HOST_RECEIPT.exists() and not c.HOST_RECEIPT.parent.exists(),
              "Create-only host readiness receipt already exists")
    snapshot = host.prepare_fixture(manifest, policy)
    receipt = {
        "result": "HOST_READY_ONLY", "manifest_sha256": c.sha(manifest_path),
        "resource_policy_sha256": manifest["resource_policy_sha256"],
        "implementation_list_sha256": manifest["implementation_list_sha256"],
        "host_authorization_sha256": c.sha(host_auth_path),
        "service_unit": c.SERVICE_UNIT, "control_group": c.CONTROL_GROUP,
        "fixture_cgroup": str(c.FIXTURE), "snapshot": snapshot,
        "subject_programs_executed": False,
    }
    c.HOST_RECEIPT.parent.mkdir(parents=True, exist_ok=False)
    with c.HOST_RECEIPT.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return {"result": "HOST_READINESS_RECORDED", "receipt": str(c.HOST_RECEIPT),
            "receipt_sha256": c.sha(c.HOST_RECEIPT), "subject_programs_executed": False}


def run(manifest_path: Path, authorization_path: Path) -> dict:
    manifest, policy, auth = c.approved(manifest_path, authorization_path)
    snapshot = host.prepare_fixture(manifest, policy)
    c.require(snapshot["fixture_procs"] == [], "Fixture not empty before real-source calls")
    attempt, status = controller.run(manifest_path, authorization_path, manifest, policy, auth)
    return {"result": "ATTEMPT_RECORDED", "attempt": str(attempt),
            "status": status, "file_inventory_sha256": c.sha(attempt / "file_inventory.json"),
            "independent_verification": "PENDING"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("host-check", "run"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--host-authorization", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "host-check":
            c.require(args.authorization is None, "Host-only precheck does not accept execution approval")
            c.require(args.host_authorization is not None, "Host-only researcher authorization required")
            result = host_check(args.manifest, args.host_authorization)
        else:
            c.require(args.authorization is not None, "Researcher execution approval required")
            c.require(args.host_authorization is None, "Run uses bound host receipt, not a new host approval")
            result = run(args.manifest, args.authorization)
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("status") in (None, "PROVISIONAL_DEFINED_FAIL_AWAITING_INDEPENDENT_VERIFICATION") else 3
    except (c.GateError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"result": "FAIL_CLOSED", "error_type": type(exc).__name__,
                          "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
