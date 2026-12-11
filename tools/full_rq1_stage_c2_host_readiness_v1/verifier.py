"""Offline reconstruction of a host-readiness receipt; no host mutations."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path

from .readiness import (CONTROLLERS, FIXTURE, MANIFEST, MEMORY, OUTPUT, PIDS,
                        SERVICE_GROUP, SETUP_APPROVAL, V2_POLICY, check_host_setup_approval,
                        check_manifest, load, require, sha)


def verify(manifest_path: Path, receipt_path: Path) -> dict:
    m = check_manifest(manifest_path)
    check_host_setup_approval(m)
    require(receipt_path == OUTPUT / "capability_receipt.json" and
            receipt_path.is_file() and not receipt_path.is_symlink(), "Wrong or missing receipt")
    sidecar = receipt_path.with_name(receipt_path.name + ".sha256")
    require(sidecar.is_file() and not sidecar.is_symlink() and
            sidecar.read_text(encoding="ascii") == sha(receipt_path) + "  capability_receipt.json\n",
            "Receipt digest mismatch")
    r = load(receipt_path)
    require(r.get("status") == "HOST_CAPABILITY_READBACK_ONLY" and
            r.get("manifest_sha256") == sha(MANIFEST) and
            r.get("host_setup_approval_sha256") == sha(SETUP_APPROVAL) and
            r.get("v2_policy_sha256") == sha(V2_POLICY) and
            r.get("source_sha256") == m["source_sha256"] and
            r.get("python_executable") == m["python_executable"] and
            r.get("python_sha256") == m["python_sha256"] and
            r.get("synthetic_probes_executed") == 0 and
            r.get("benchmark_programs_executed") == 0 and
            isinstance(r.get("started_utc"), str) and
            isinstance(r.get("completed_utc"), str), "Receipt binding or scope mismatch")
    started = datetime.fromisoformat(r["started_utc"])
    completed = datetime.fromisoformat(r["completed_utc"])
    require(started.tzinfo is not None and completed.tzinfo is not None and completed >= started,
            "Receipt timestamps invalid")
    service, fixture = r["service"], r["fixture"]
    props = service["systemd_properties"]
    require(props.get("ActiveState") == "active" and
            props.get("ControlGroup") == SERVICE_GROUP and
            props.get("MainPID") == str(service.get("controller_pid")) and
            props.get("User") == "thilina-jayaranga" and
            props.get("DelegateSubgroup") == "controller" and
            (props.get("Delegate") == "yes" or CONTROLLERS.issubset(set(props.get("Delegate", "").split()))) and
            service.get("self_cgroup") == "0::" + SERVICE_GROUP + "/controller" and
            service.get("service_root_procs") == [] and
            service.get("controller_procs") == [str(service.get("controller_pid"))] and
            service.get("controller_children") == [] and
            service.get("service_children") == ["controller"] and
            service.get("service_root_uid") == 1000 and
            service.get("controller_uid") == 1000 and
            service.get("delegation_xattr") == "1" and
            CONTROLLERS.issubset(set(service.get("available_controllers", []))) and
            " /sys/fs/cgroup " in service.get("mountinfo", "") and
            " rw," in service.get("mountinfo", "") and
            " - cgroup2 " in service.get("mountinfo", ""),
            "Service containment evidence incomplete")
    require(fixture.get("fixture_path") == str(FIXTURE) and
            fixture.get("fixture_uid") == 1000 and fixture.get("fixture_mode") == "0o700" and
            fixture.get("memory_max") == str(MEMORY) and
            fixture.get("pids_max") == str(PIDS) and
            CONTROLLERS.issubset(set(fixture.get("root_enabled_controllers", []))) and
            {"memory", "pids"}.issubset(set(fixture.get("fixture_enabled_controllers", []))) and
            fixture.get("fixture_procs") == [] and
            fixture.get("fixture_children") == [] and
            fixture.get("kill_interface_present") is True and
            "populated 0" in fixture.get("fixture_events", "") and
            {"cgroup.procs", "cgroup.kill", "memory.max", "pids.max", "cgroup.subtree_control"}.issubset(
                set(fixture.get("writable_controls", []))), "Fixture evidence incomplete")
    return {"status": "HISTORICAL_HOST_READBACK_RECONSTRUCTED",
            "receipt_sha256": sha(receipt_path), "service_control_group": SERVICE_GROUP,
            "current_execution_readiness": "NOT_ESTABLISHED"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(verify(args.manifest, args.receipt), sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "READINESS_VERIFICATION_FAILED", "error": str(exc),
                          "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
