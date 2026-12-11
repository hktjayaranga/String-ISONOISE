"""Independent raw-evidence reconstruction for a future synthetic C2 attempt."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .contract import (ATTEMPT, CAMPAIGN, CASES, FILES, FIXTURE, OUTPUT, PACKAGE,
                       SERVICE_GROUP, SERVICE_UNIT, GateError, load, require, sha, validate_policy)


def _safe(attempt: Path, value: str, digest: str) -> Path:
    path = Path(value)
    require(path.is_absolute() and path == path.resolve(strict=True) and path.is_relative_to(attempt) and
            path.is_file() and not path.is_symlink() and sha(path) == digest, "Raw evidence path/hash mismatch")
    return path


def _event_increase(record: dict, scope: str, keys: tuple[str, ...]) -> bool:
    old = record["events_before"][scope]
    new = record["events_after"][scope]
    return any(int(new.get(k, 0)) > int(old.get(k, 0)) for k in keys)


def verify(attempt: Path, manifest_path: Path, authorization_path: Path) -> dict:
    require(attempt == OUTPUT and attempt.is_dir() and not attempt.is_symlink(), "Wrong or missing attempt")
    manifest, approval = load(manifest_path), load(authorization_path)
    require(manifest.get("campaign") == CAMPAIGN and approval.get("campaign") == CAMPAIGN and
            manifest.get("attempt_id") == ATTEMPT and manifest.get("output_path") == str(attempt), "Wrong campaign/attempt")
    require(manifest.get("service_unit") == approval.get("service_unit") == SERVICE_UNIT and
            manifest.get("service_control_group") == approval.get("service_control_group") == SERVICE_GROUP and
            manifest.get("service_uid") == approval.get("service_uid") == 1000,
            "Dedicated service binding mismatch")
    require(manifest.get("status") == "PREPARED_PENDING_RESEARCHER_AUTHORIZATION" and
            approval.get("status") == "APPROVED_C2_DISPOSABLE_EXECUTION" and
            approval.get("manifest_sha256") == sha(manifest_path), "Unauthorized evidence")
    require(type(approval.get("researcher_name")) is str and bool(approval["researcher_name"].strip()) and
            type(approval.get("review_date")) is str and bool(approval["review_date"].strip()) and
            approval.get("confirmation") == manifest.get("required_confirmation") and
            approval.get("output_path") == str(attempt), "Researcher attestation mismatch")
    policy_path = Path(manifest["resource_policy_path"])
    policy = load(policy_path)
    require(sha(policy_path) == manifest.get("resource_policy_sha256"), "Resource policy mismatch")
    validate_policy(policy)
    require(policy.get("cgroup_path") == str(FIXTURE) and
            manifest.get("cgroup_path") == approval.get("cgroup_path") == str(FIXTURE),
            "Fixture path binding mismatch")
    impl = manifest.get("implementation_sha256")
    require(type(impl) is dict and set(impl) == set(FILES) and
            all(sha(PACKAGE / n) == impl[n] for n in FILES), "Implementation changed")
    receipt = load(attempt / "binding_receipt.json")
    require(receipt.get("manifest_sha256") == sha(manifest_path) and
            receipt.get("authorization_sha256") == sha(authorization_path) and
            receipt.get("resource_policy_sha256") == sha(policy_path) and
            receipt.get("implementation_sha256") == impl and
            receipt.get("attempt_id") == ATTEMPT, "Binding receipt mismatch")
    before = receipt["cgroup_before"]
    require(before["path"] == policy["cgroup_path"] and not before["cgroup.procs"] and
            before["memory.max"] == policy["aggregate_memory_bytes"] and
            before["pids.max"] == policy["aggregate_max_pids"], "Initial cgroup readback mismatch")
    negatives = json.loads((attempt / "negative_gates.json").read_text())
    require(type(negatives) is list and [x.get("gate") for x in negatives] ==
            ["missing_approval", "pending_approval", "modified_fixture_hash", "outside_output",
             "missing_cgroup", "altered_memory_control", "create_only_output"] and
            all(x.get("status") == "REJECTED_AS_REQUIRED" for x in negatives), "Negative gate evidence incomplete")
    inventory = load(attempt / "file_inventory.json")
    actual = {str(p.relative_to(attempt)): sha(p) for p in attempt.rglob("*")
              if p.is_file() and p.name != "file_inventory.json" and not p.is_symlink()}
    require(inventory == actual and not any(p.is_symlink() for p in attempt.rglob("*")), "File inventory mismatch")
    terminal = load(attempt / "terminal_failure.json") if (attempt / "terminal_failure.json").exists() else None
    if terminal is None:
        summary = load(attempt / "summary.json")
        require(summary.get("status") == "COMPLETE_PENDING_INDEPENDENT_VERIFICATION" and
                summary.get("cases") == len(CASES), "Incomplete summary")
    lines = (attempt / "events.jsonl").read_text().splitlines() if (attempt / "events.jsonl").exists() else []
    require(len(lines) <= len(CASES) and (terminal is not None or len(lines) == len(CASES)),
            "Missing or extra probe records")
    for expected, line in zip(CASES, lines):
        record = json.loads(line)
        require(record["case"] == expected and type(record["pid"]) is int and record["pid"] > 0,
                "Case identity or pid mismatch")
        require(record["argv"] == [manifest["python_executable"], "-I", str(PACKAGE / "probe_child.py"), expected] +
                ([str(attempt / expected / "synthetic-output.bin")] if expected == "file" else []),
                "Unexpected executable/argv")
        require(record["python_sha256"] == manifest["python_sha256"] and
                record["probe_source_sha256"] == impl["probe_child.py"], "Executable source changed")
        group = Path(policy["cgroup_path"]) / expected
        require(record["cgroup_path"] == str(group) and group.is_dir() and not group.is_symlink(), "Wrong probe cgroup")
        require(not record["remaining_cgroup_procs"] and not (group / "cgroup.procs").read_text().strip() and
                "populated 0" in record["cgroup_events_after"].splitlines() and
                "populated 0" in (group / "cgroup.events").read_text().splitlines(),
                "Incomplete process-tree cleanup")
        require(record["cgroup_memory_max"] == str(policy["probe_memory_bytes"] if expected == "memory" else policy["aggregate_memory_bytes"]) and
                record["cgroup_pids_max"] == str(policy["probe_max_pids"] if expected == "pids" else policy["aggregate_max_pids"]),
                "Resource readback mismatch")
        require(record["address_space_limit"] == (policy["probe_address_space_bytes"] if expected == "address_space" else policy["address_space_bytes"]) and
                record["file_limit"] == (policy["probe_file_cap_bytes"] if expected == "file" else min(policy["file_cap_bytes"], policy["output_stream_cap_bytes"])) and
                record["cpu_soft_hard"] == [policy["call_cpu_soft_seconds"], policy["call_cpu_hard_seconds"]],
                "Child resource-binding mismatch")
        require(0 < record["wall_limit_seconds"] <= policy["probe_attempt_max_seconds"] and
                record["elapsed_seconds"] >= 0 and
                type(record["cleanup_elapsed_seconds"]) in (int, float) and
                0 <= record["cleanup_elapsed_seconds"] <= policy["cleanup_grace_seconds"] + 0.05,
                "Deadline or cleanup evidence invalid")
        if expected == "whole_deadline":
            require(record["deadline_kind"] == "SHORTENED_WHOLE_ATTEMPT" and
                    record["wall_limit_seconds"] <= policy["probe_whole_deadline_seconds"],
                    "Whole-attempt deadline propagation not demonstrated")
        if expected == "compiler_wall":
            require(record["deadline_kind"] == "SHORTENED_COMPILER" and
                    record["wall_limit_seconds"] <= policy["probe_compiler_wall_seconds"],
                    "Compiler deadline propagation not demonstrated")
        for stream in ("stdout", "stderr"):
            path = _safe(attempt, record[f"{stream}_path"], record[f"{stream}_sha256"])
            require(path.stat().st_size == record[f"{stream}_bytes"], "Raw stream size mismatch")
        if expected == "normal":
            raw = json.loads(Path(record["stdout_path"]).read_text())
            require(record["returncode"] == 0 and not record["timed_out"] and raw ==
                    {"pid": record["pid"], "mode": "normal", "status": "SYNTHETIC_OK",
                     "as": [policy["address_space_bytes"]] * 2,
                     "cpu": [policy["call_cpu_soft_seconds"], policy["call_cpu_hard_seconds"]],
                     "file": [min(policy["file_cap_bytes"], policy["output_stream_cap_bytes"])] * 2},
                    "Normal probe or candidate RLIMIT readback mismatch")
        elif expected in ("wall", "tree", "compiler_wall", "whole_deadline"):
            require(record["timed_out"] and record["returncode"] is None, "Deadline not demonstrated")
            if expected == "tree":
                tree = json.loads(Path(record["stdout_path"]).read_text())
                require(tree["parent_pid"] == record["pid"] and type(tree["child_pid"]) is int,
                        "Process-tree evidence missing")
        elif expected == "cpu":
            require(not record["timed_out"] and type(record["returncode"]) is int and
                    record["returncode"] < 0, "CPU limit not demonstrated")
        elif expected == "address_space":
            raw = json.loads(Path(record["stdout_path"]).read_text())
            require(raw["as"] == [policy["probe_address_space_bytes"]] * 2 and
                    record["returncode"] != 0 and not record["timed_out"], "Address-space limit not demonstrated")
        elif expected == "memory":
            require(_event_increase(record, "memory", ("oom", "oom_kill")), "Aggregate memory limit not demonstrated")
        elif expected == "pids":
            require(_event_increase(record, "pids", ("max",)), "Aggregate process limit not demonstrated")
        elif expected == "output":
            require(record["stdout_bytes"] == policy["output_stream_cap_bytes"] and record["output_cap_hit"] and
                    record["returncode"] != 0,
                    "Output cap not demonstrated")
        elif expected == "file":
            _safe(attempt, record["file_path"], record["file_sha256"])
            require(record["file_bytes"] == policy["probe_file_cap_bytes"] and record["file_cap_hit"] and
                    record["returncode"] != 0,
                    "File cap not demonstrated")
    if terminal is not None:
        require(terminal.get("status") == "INCOMPLETE", "Terminal status mismatch")
        return {"status": "INCOMPLETE_VERIFIED_FAILURE_EVIDENCE", "verified_prior_cases": len(lines),
                "reason": terminal}
    return {"status": "VERIFIED_SYNTHETIC_C2", "verified_cases": len(CASES),
            "attempt_sha256": sha(attempt / "file_inventory.json")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempt", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = verify(args.attempt, args.manifest, args.authorization)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "VERIFIED_SYNTHETIC_C2" else 3
    except Exception as exc:
        print(json.dumps({"status": "VERIFICATION_FAILED", "error": str(exc), "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
