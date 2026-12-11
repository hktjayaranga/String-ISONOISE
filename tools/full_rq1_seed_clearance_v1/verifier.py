"""Independent, non-executing reconstruction of the two-call raw record."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ATTEMPT = ROOT / "data/full-rq1-ivp-protected-seed-clearance-v1-20261109/ivp-protected-seed-clearance-001"
SUBJECT = "QuixBugs/is_valid_parenthesization"
SOURCE_SHA = {"buggy": "2340cddfce49b055a5a7a70c3341351bf130702512278bafaed5d5b345d0ba60",
              "golden": "77d7131ce9cadd9876621835bbf18f8299ee52882a1860593409260e41cbb559"}
INPUT_SHA = "3949de33ab7ed844364a63ead3dff7519070dee72f763ae6b555133132023855"
FILES = {"__init__.py", "contract.py", "host.py", "controller.py", "verifier.py", "host_bootstrap.py"}
V4_FILES = {"__init__.py", "contract.py", "execution.py", "python_worker.py",
            "collector.py", "verifier.py", "cli.py"}


class VerificationError(RuntimeError):
    pass


def check(ok: bool, message: str) -> None:
    if not ok:
        raise VerificationError(message)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(path: Path) -> dict:
    check(path.is_file() and not path.is_symlink(), f"Missing or linked file: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    check(type(value) is dict, f"JSON object required: {path}")
    return value


def _inside(attempt: Path, name: str, digest: str) -> Path:
    path = Path(name)
    check(path.is_absolute() and path.is_file() and not path.is_symlink() and
          path.resolve() == path and path.is_relative_to(attempt) and
          sha(path) == digest, "Raw evidence path/hash mismatch")
    return path


def _events(raw: str) -> dict[str, int]:
    result = {}
    for line in raw.splitlines():
        parts = line.split()
        check(len(parts) == 2 and parts[1].isdecimal(), "Malformed cgroup event counter")
        result[parts[0]] = int(parts[1])
    return result


def verify(attempt: Path) -> dict:
    check(attempt == ATTEMPT and attempt.is_dir() and not attempt.is_symlink(),
          "Wrong or missing create-only attempt")
    inventory = load(attempt / "file_inventory.json")
    actual = {str(p.relative_to(attempt)): sha(p) for p in sorted(attempt.rglob("*"))
              if p.is_file() and p.name != "file_inventory.json"}
    check(inventory == actual and not any(p.is_symlink() for p in attempt.rglob("*")),
          "Raw file inventory mismatch")
    manifest = load(attempt / "bindings/manifest.json")
    auth = load(attempt / "bindings/authorization.json")
    policy = load(attempt / "bindings/policy.json")
    readiness = load(attempt / "bindings/host_readiness.json")
    host_auth = load(attempt / "bindings/host_authorization.json")
    check(manifest.get("campaign") == "FULL_RQ1_IVP_PROTECTED_SEED_CLEARANCE_V1" and
          manifest.get("subject") == SUBJECT and manifest.get("protected_input") == ["(("] and
          manifest.get("protected_input_sha256") == INPUT_SHA and
          manifest.get("output_path") == str(attempt), "Manifest subject/input/output mismatch")
    check(auth.get("status") == "APPROVED_TWO_CALL_SOURCE_CLEARANCE" and
          auth.get("campaign") == manifest.get("campaign") and
          auth.get("subject") == SUBJECT and auth.get("attempt_id") == manifest.get("attempt_id") and
          auth.get("output_path") == str(attempt) and
          auth.get("service_unit") == manifest.get("service_unit") and
          auth.get("manifest_sha256") == sha(attempt / "bindings/manifest.json") and
          auth.get("resource_policy_sha256") == sha(attempt / "bindings/policy.json") and
          auth.get("implementation_list_sha256") == manifest.get("implementation_list_sha256") and
          auth.get("confirmation") == manifest.get("required_confirmation") and
          auth.get("maximum_role_calls") == 2 and
          auth.get("host_readiness_receipt_sha256") == sha(attempt / "bindings/host_readiness.json"),
          "Researcher authorization snapshot mismatch")
    check(type(auth.get("researcher_name")) is str and auth["researcher_name"].strip() and
          type(auth.get("review_date")) is str and
          re.fullmatch(r"\d{4}-\d{2}-\d{2}", auth["review_date"]) is not None,
          "Researcher identity or review date missing")
    check(readiness.get("result") == "HOST_READY_ONLY" and
          readiness.get("manifest_sha256") == auth["manifest_sha256"] and
          readiness.get("resource_policy_sha256") == auth["resource_policy_sha256"] and
          readiness.get("implementation_list_sha256") == auth["implementation_list_sha256"] and
          readiness.get("service_unit") == manifest.get("service_unit") and
          readiness.get("fixture_cgroup") == manifest.get("fixture_cgroup") and
          readiness.get("host_authorization_sha256") == sha(attempt / "bindings/host_authorization.json") and
          host_auth.get("status") == "APPROVED_HOST_READINESS_ONLY" and
          host_auth.get("manifest_sha256") == auth["manifest_sha256"] and
          host_auth.get("resource_policy_sha256") == auth["resource_policy_sha256"] and
          host_auth.get("implementation_list_sha256") == auth["implementation_list_sha256"] and
          host_auth.get("confirmation") == manifest.get("required_host_confirmation") and
          type(host_auth.get("researcher_name")) is str and host_auth["researcher_name"].strip() and
          type(host_auth.get("review_date")) is str and
          re.fullmatch(r"\d{4}-\d{2}-\d{2}", host_auth["review_date"]) is not None and
          readiness.get("subject_programs_executed") is False,
          "Host-only readiness snapshot mismatch")
    ready_snapshot = readiness.get("snapshot", {})
    ready_systemd = ready_snapshot.get("systemd_identity", {})
    check(ready_snapshot.get("observed_at_utc") and
          ready_snapshot.get("fixture_procs") == [] and
          ready_snapshot.get("fixture_memory_max") == policy.get("aggregate_memory_bytes") and
          ready_snapshot.get("fixture_pids_max") == policy.get("max_pids") and
          ready_snapshot.get("fixture_kill_writable") is True and
          ready_snapshot.get("unrelated_service_processes") == 0 and
          ready_systemd.get("ControlGroup") == manifest.get("control_group") and
          ready_systemd.get("Delegate") == "yes" and
          ready_systemd.get("DelegateSubgroup") == "controller" and
          ready_systemd.get("User") == "thilina-jayaranga",
          "Host-only capability readbacks not independently supported")
    check(manifest.get("resource_policy_sha256") == sha(attempt / "bindings/policy.json") and
          policy.get("cgroup_path") == manifest.get("fixture_cgroup") and
          policy.get("aggregate_memory_bytes") == 2147483648 and
          policy.get("max_pids") == 32 and
          policy.get("per_call_wall_seconds") == 2 and
          policy.get("whole_attempt_seconds") == 3600 and
          policy.get("address_space_bytes") == 1610612736 and
          policy.get("call_cpu_soft_seconds") == 3 and
          policy.get("call_cpu_hard_seconds") == 4 and
          policy.get("output_cap_bytes") == 4194304 and
          policy.get("file_cap_bytes") == 67108864 and
          policy.get("kill_grace_seconds") == 2 and
          manifest.get("clearance_wall_seconds") == 15 and
          manifest.get("maximum_role_calls") == 2,
          "Resource-policy snapshot mismatch")
    for role, expected in SOURCE_SHA.items():
        check(manifest.get("source_sha256", {}).get(role) == expected and
              sha(attempt / f"{role}.py") == expected,
              f"{role} source fingerprint mismatch")
    check(sha(Path(manifest["interpreter_path"])) == manifest["interpreter_sha256"],
          "Interpreter changed since run")
    for folder, key in ((ROOT / "tools/full_rq1_seed_clearance_v1", "implementation_sha256"),
                        (ROOT / "tools/full_rq1_validation_v4", "v4_implementation_sha256")):
        hashes = manifest.get(key)
        check(type(hashes) is dict and set(hashes) ==
              (FILES if key == "implementation_sha256" else V4_FILES) and
              all(sha(folder / name) == digest for name, digest in hashes.items()),
              f"Implementation changed: {key}")
    own = manifest["implementation_sha256"]
    own_list_sha = hashlib.sha256(json.dumps(own, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    check(manifest.get("implementation_list_sha256") == own_list_sha,
          "Implementation-list fingerprint mismatch")
    summary = load(attempt / "summary.json")
    check(summary.get("subject") == SUBJECT and
          summary.get("attempt_id") == "ivp-protected-seed-clearance-001" and
          summary.get("protected_input_sha256") == INPUT_SHA and
          summary.get("role_calls_recorded", 0) <= 2,
          "Summary subject/call scope mismatch")
    before = load(attempt / "host_before.json") if (attempt / "host_before.json").is_file() else None
    after = load(attempt / "host_after.json") if (attempt / "host_after.json").is_file() else None
    if before and after:
        for snapshot in (before, after):
            systemd = snapshot.get("systemd_identity", {})
            check(snapshot.get("service_unit") == manifest["service_unit"] and
                  snapshot.get("fixture_cgroup") == manifest["fixture_cgroup"] and
                  snapshot.get("controller_cgroup") == manifest["controller_cgroup"] and
                  systemd.get("ControlGroup") == manifest["control_group"] and
                  systemd.get("Delegate") == "yes" and
                  systemd.get("DelegateSubgroup") == "controller" and
                  systemd.get("User") == "thilina-jayaranga" and
                  systemd.get("MainPID") == str(snapshot.get("controller_pid")) and
                  snapshot.get("uid") == manifest["service_uid"] and
                  snapshot.get("fixture_memory_max") == policy["aggregate_memory_bytes"] and
                  snapshot.get("fixture_pids_max") == policy["max_pids"] and
                  snapshot.get("fixture_procs") == [] and
                  snapshot.get("unrelated_service_processes") == 0 and
                  snapshot.get("fixture_kill_writable") is True,
                  "Host containment or cleanup snapshot mismatch")
        for field, names in (("fixture_memory_events", ("oom", "oom_kill")),
                             ("fixture_pids_events", ("max",))):
            start, end = _events(before[field]), _events(after[field])
            check(all(end.get(name, 0) == start.get(name, 0) for name in names),
                  "Resource-limit event during alleged defined result")
    if (attempt / "terminal_failure.json").is_file() or (attempt / "cleanup_failure.json").is_file():
        return {"result": "INCOMPLETE_RECONCILED", "reason": "Terminal or cleanup failure",
                "attempt": str(attempt), "verified_file_inventory_sha256": sha(attempt / "file_inventory.json")}
    check(before is not None and after is not None, "Missing live containment readbacks")
    execution = load(attempt / "execution.json")
    records = execution.get("records")
    if summary.get("status") == "INCOMPLETE_UNLABELLED":
        check(execution.get("outcome") in {"INVALID_INPUT", "UNDEFINED_EXECUTION", "CRASH",
                    "TIMEOUT", "INCONCLUSIVE"} and summary.get("outcome") == execution.get("outcome") and
              type(records) is dict and set(records).issubset({"buggy", "golden"}) and
              len(records) <= 2 and summary.get("role_calls_recorded") == len(records),
              "Invalid execution was not preserved as an unlabelled incomplete observation")
        args = _inside(attempt, execution["args_path"], execution["args_sha256"])
        check(args.read_bytes() == b'["(("]\n', "Protected-seed input serialization changed")
        for role, rec in records.items():
            check(rec.get("cgroup_path") == policy["cgroup_path"] and
                  rec.get("argv") == [manifest["interpreter_path"], "-I",
                     str(ROOT / "tools/full_rq1_validation_v4/python_worker.py"),
                     str(attempt / f"{role}.py"), "is_valid_parenthesization",
                     str(args), str(attempt / "calls/000" / f"{role}-result.json")],
                  "Incomplete call scope or containment mismatch")
            for stream in ("stdout", "stderr"):
                file = _inside(attempt, rec[f"{stream}_path"], rec[f"{stream}_sha256"])
                check(file.stat().st_size == rec[f"{stream}_bytes"],
                      "Incomplete stream byte count mismatch")
            if "result_path" in rec:
                _inside(attempt, rec["result_path"], rec["result_sha256"])
        return {"result": "INCOMPLETE_RECONCILED", "reason": execution.get("reason", execution["outcome"]),
                "attempt": str(attempt), "role_calls": len(records),
                "verified_file_inventory_sha256": sha(attempt / "file_inventory.json"),
                "rq1_subject_eligibility": "NOT_DETERMINED"}
    check(type(records) is dict and set(records) == {"buggy", "golden"} and
          summary.get("role_calls_recorded") == 2, "Exactly two role records required")
    args = _inside(attempt, execution["args_path"], execution["args_sha256"])
    check(args.read_bytes() == b'["(("]\n', "Protected-seed input serialization changed")
    values = {}
    for role in ("buggy", "golden"):
        rec = records[role]
        expected_argv = [manifest["interpreter_path"], "-I",
                         str(ROOT / "tools/full_rq1_validation_v4/python_worker.py"),
                         str(attempt / f"{role}.py"), "is_valid_parenthesization",
                         str(args), str(attempt / "calls/000" / f"{role}-result.json")]
        check(rec.get("argv") == expected_argv and rec.get("cgroup_path") == policy["cgroup_path"] and
              rec.get("returncode") == 0 and rec.get("timed_out") is False and
              rec.get("output_cap_hit") is False and
              0 < rec.get("wall_limit_seconds", 0) <= 2 and
              rec.get("stdout_bytes") == 0 and rec.get("stderr_bytes") == 0,
              f"{role} invocation, containment or termination mismatch")
        for stream in ("stdout", "stderr"):
            file = _inside(attempt, rec[f"{stream}_path"], rec[f"{stream}_sha256"])
            check(file.stat().st_size == rec[f"{stream}_bytes"],
                  f"{role} {stream} byte count mismatch")
        result_file = _inside(attempt, rec["result_path"], rec["result_sha256"])
        result = load(result_file)
        check(result.get("status") == "RETURNED" and result.get("type") == "bool" and
              type(result.get("value")) is bool, f"{role} lacks a defined Boolean return")
        values[role] = result["value"]
    expected = "DEFINED_PASS" if values["buggy"] == values["golden"] else "DEFINED_FAIL"
    check(execution.get("outcome") == expected and summary.get("outcome") == expected,
          "Semantic comparison differs from raw returns")
    check((summary.get("status") == "PROVISIONAL_DEFINED_FAIL_AWAITING_INDEPENDENT_VERIFICATION"
           if expected == "DEFINED_FAIL" else
           summary.get("status") == "DEFINED_PASS_NOT_A_FAILING_SEED"),
          "Summary status differs from reconstructed outcome")
    return {"result": "VERIFIED_DEFINED_FAIL" if expected == "DEFINED_FAIL" else "VERIFIED_DEFINED_PASS",
            "attempt": str(attempt), "subject": SUBJECT, "input": ["(("],
            "buggy_value": values["buggy"], "golden_value": values["golden"],
            "role_calls": 2, "verified_file_inventory_sha256": sha(attempt / "file_inventory.json"),
            "rq1_subject_eligibility": "NOT_DETERMINED"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempt", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        check(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(args.attempt.resolve()),
              "Independent receipt must be create-only and outside attempt")
        result = verify(args.attempt)
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        with args.receipt.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps(result, sort_keys=True))
        return 0 if result["result"] == "VERIFIED_DEFINED_FAIL" else 3
    except (VerificationError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"result": "VERIFICATION_FAILED", "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
