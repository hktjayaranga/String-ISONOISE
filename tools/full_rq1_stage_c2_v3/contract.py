"""Fail-closed bindings for a future, separately approved V3 disposable C2 run."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
FILES = ("__init__.py", "contract.py", "probe_child.py", "negative_checks.py", "controller.py", "verifier.py", "host_bootstrap.py")
CAMPAIGN = "FULL_RQ1_STAGE_C2_DISPOSABLE_V3"
OUTPUT = ROOT / "data/full-rq1-validation-c2-disposable-v3-20261108/attempt-c2-003"
ATTEMPT = "attempt-c2-003"
REQUIRED_CONFIRMATION = ("I authorize one Stage C2 V3 synthetic containment attempt attempt-c2-003 "
                         "in the dedicated string-isonoise-stagec2-setup.service, bound to the exact "
                         "V3 manifest, implementation and resource policy, with no benchmark or "
                         "scientific execution.")
SERVICE_UNIT = "string-isonoise-stagec2-setup.service"
SERVICE_GROUP = "/system.slice/" + SERVICE_UNIT
SERVICE_ROOT = Path("/sys/fs/cgroup") / SERVICE_GROUP.lstrip("/")
FIXTURE = SERVICE_ROOT / "fixture"
CONTROLLER = SERVICE_ROOT / "controller"
HOST_RECEIPT = ROOT / "assessments/full-rq1-stage-c2-host-readback-20261108/host_capability_receipt.txt"
HOST_RECEIPT_SHA256 = "82afe908d969258ac950f53610fd6713d83dc7c47a29a5a46161532356a81530"
HOST_READINESS_RECEIPT = ROOT / "data/full-rq1-stage-c2-host-readiness-v1-20261108/attempt-readiness-001/capability_receipt.json"
HOST_READINESS_RECEIPT_SHA256 = "83406d9e34bc1322c6ee9084bae099b6c1afcbe71ffdff570f22a1878495783b"
CASES = ("normal", "wall", "cpu", "address_space", "memory", "pids",
         "tree", "output", "file", "compiler_wall", "whole_deadline")


class GateError(RuntimeError):
    pass


def require(ok: bool, why: str) -> None:
    if not ok:
        raise GateError(why)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def load(path: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), f"Missing or linked binding: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, f"Invalid JSON object: {path}")
    return value


def _mount_is_rw() -> bool:
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        if len(fields) > 9 and fields[4] == "/sys/fs/cgroup" and "- cgroup2 " in line:
            return "rw" in fields[5].split(",")
    return False


def _no_links(path: Path) -> bool:
    return all(not node.is_symlink() for node in (path, *path.parents))


def _read_number(path: Path) -> int:
    value = path.read_text().strip()
    require(value.isdecimal(), f"Unbounded or invalid cgroup control: {path}")
    return int(value)


def validate_policy(policy: dict) -> None:
    required = {"schema_version", "campaign", "status", "attempt_id", "cgroup_path",
                "aggregate_memory_bytes", "aggregate_max_pids", "address_space_bytes",
                "call_cpu_soft_seconds", "call_cpu_hard_seconds", "per_call_wall_seconds",
                "compiler_wall_seconds", "whole_attempt_seconds", "file_cap_bytes",
                "output_stream_cap_bytes", "cleanup_grace_seconds", "concurrency",
                "probe_memory_bytes", "probe_max_pids", "probe_address_space_bytes",
                "probe_file_cap_bytes", "probe_wall_seconds", "probe_cpu_wall_seconds",
                "probe_compiler_wall_seconds", "probe_whole_deadline_seconds",
                "probe_attempt_max_seconds", "memory_probe_wall_seconds",
                "memory_probe_swap_max_bytes"}
    require(set(policy) == required, "Resource-policy fields changed")
    require(policy["schema_version"] == "3.0" and
            policy["campaign"] == CAMPAIGN and policy["attempt_id"] == ATTEMPT and
            policy["status"] == "PROPOSED_PENDING_CALIBRATION", "Wrong provisional resource policy")
    numbers = required - {"schema_version", "campaign", "status", "attempt_id", "cgroup_path",
                          "memory_probe_swap_max_bytes"}
    require(all(type(policy[k]) in (int, float) and math.isfinite(policy[k]) and policy[k] > 0 for k in numbers),
            "Invalid resource number")
    require(all(type(policy[k]) is int for k in ("aggregate_memory_bytes", "aggregate_max_pids",
            "address_space_bytes", "call_cpu_soft_seconds", "call_cpu_hard_seconds",
            "file_cap_bytes", "output_stream_cap_bytes", "concurrency", "probe_memory_bytes",
            "probe_max_pids", "probe_address_space_bytes", "probe_file_cap_bytes",
            "memory_probe_swap_max_bytes")),
            "Byte, process and CPU limits must be integers")
    require(policy["concurrency"] == 1 and policy["aggregate_memory_bytes"] == 2048 * 1024 * 1024 and
            policy["aggregate_max_pids"] == 32 and policy["address_space_bytes"] == 1536 * 1024 * 1024 and
            policy["call_cpu_soft_seconds"] == 3 and policy["call_cpu_hard_seconds"] == 4 and
            policy["per_call_wall_seconds"] == 2 and policy["compiler_wall_seconds"] == 120 and
            policy["whole_attempt_seconds"] == 3600 and policy["file_cap_bytes"] == 64 * 1024 * 1024 and
            policy["output_stream_cap_bytes"] == 4 * 1024 * 1024 and policy["cleanup_grace_seconds"] <= 2,
            "Provisional resource candidates changed")
    require(policy["memory_probe_wall_seconds"] == 2 and
            policy["memory_probe_swap_max_bytes"] == 0,
            "V3 memory-only wall or swap control changed")
    require(0 < policy["probe_memory_bytes"] < policy["aggregate_memory_bytes"] and
            0 < policy["probe_max_pids"] < policy["aggregate_max_pids"] and
            0 < policy["probe_address_space_bytes"] < policy["address_space_bytes"] and
            0 < policy["probe_file_cap_bytes"] < policy["file_cap_bytes"] and
            0 < policy["probe_wall_seconds"] < policy["per_call_wall_seconds"] and
            policy["call_cpu_hard_seconds"] < policy["probe_cpu_wall_seconds"] < 10 and
            0 < policy["probe_compiler_wall_seconds"] < policy["compiler_wall_seconds"] and
            0 < policy["probe_whole_deadline_seconds"] < policy["whole_attempt_seconds"] and
            policy["probe_attempt_max_seconds"] <= 45, "Unsafe disposable probe envelope")
    require(type(policy["cgroup_path"]) is str and bool(policy["cgroup_path"]), "Cgroup path not bound")


def cgroup_snapshot(path: Path, policy: dict, *, require_empty: bool) -> dict:
    root = Path("/sys/fs/cgroup")
    require(path.is_absolute() and path != root and path.is_relative_to(root),
            "Cgroup must be a dedicated descendant")
    require(_no_links(path) and path.is_dir(), "Missing or linked dedicated cgroup")
    require(path == FIXTURE, "Cgroup must be the bound dedicated fixture")
    require(_mount_is_rw(), "Cgroup mount is not writable in this execution environment")
    require(path.stat().st_uid == os.getuid(), "Cgroup is not delegated to this UID")
    require(os.access(path, os.W_OK) and all(os.access(path / name, os.W_OK) for name in
            ("cgroup.procs", "cgroup.kill", "memory.max", "pids.max")),
            "Dedicated cgroup controls are not writable")
    rel = Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1].lstrip("/")
    current = root / rel
    require(current == CONTROLLER and os.getuid() == 1000, "Controller outside approved service subgroup")
    require(SERVICE_ROOT.stat().st_uid == os.getuid() and not (SERVICE_ROOT / "cgroup.procs").read_text().strip(),
            "Service root is not private and process-free")
    require(os.getxattr(SERVICE_ROOT, "user.delegate") == b"1", "Systemd delegation not confirmed")
    require({p.name for p in SERVICE_ROOT.iterdir() if p.is_dir()} == {"controller", "fixture"},
            "Unexpected cgroup in dedicated service")
    require((CONTROLLER / "cgroup.procs").read_text().split() == [str(os.getpid())],
            "Unrelated process in controller subgroup")
    require(not (path.stat().st_mode & 0o077), "Fixture permits access outside its owner")
    require(path != current and not current.is_relative_to(path), "Controller is inside target cgroup")
    require(path != current and not path.is_relative_to(current), "Target is inside shared controller cgroup")
    require({"memory", "pids", "cpu"}.issubset(set((path.parent / "cgroup.controllers").read_text().split())) and
            {"memory", "pids", "cpu"}.issubset(set((path.parent / "cgroup.subtree_control").read_text().split())),
            "Parent lacks delegated memory, pid or CPU controllers")
    require({"memory", "pids"}.issubset(set((path / "cgroup.subtree_control").read_text().split())),
            "Dedicated parent cannot control nested probe groups")
    require((path / "cgroup.kill").is_file(), "Dedicated cgroup.kill unavailable")
    require(_read_number(path / "memory.max") == policy["aggregate_memory_bytes"], "Aggregate memory control mismatch")
    require(_read_number(path / "pids.max") == policy["aggregate_max_pids"], "Aggregate pid control mismatch")
    procs = (path / "cgroup.procs").read_text().split()
    require(not require_empty or not procs, "Dedicated cgroup contains processes")
    require(not any(p.is_dir() for p in path.iterdir()), "Dedicated cgroup has pre-existing children")
    return {"path": str(path), "owner_uid": path.stat().st_uid,
            "memory.max": _read_number(path / "memory.max"), "pids.max": _read_number(path / "pids.max"),
            "cpu.max": (path / "cpu.max").read_text().strip(),
            "cgroup.subtree_control": (path / "cgroup.subtree_control").read_text().strip(),
            "cgroup.procs": procs, "memory.events": (path / "memory.events").read_text(),
            "pids.events": (path / "pids.events").read_text(), "cpu.stat": (path / "cpu.stat").read_text()}


def authorize_static(manifest_path: Path, authorization_path: Path) -> tuple[dict, dict, dict]:
    manifest = load(manifest_path)
    approval = load(authorization_path)
    require(manifest.get("schema_version") == approval.get("schema_version") == "3.0" and
            manifest.get("required_confirmation") == REQUIRED_CONFIRMATION,
            "V3 schema or required confirmation changed")
    require(manifest.get("campaign") == CAMPAIGN and approval.get("campaign") == CAMPAIGN, "Wrong campaign")
    require(manifest.get("status") == "PREPARED_PENDING_RESEARCHER_AUTHORIZATION", "Manifest binding changed")
    require(approval.get("status") == "APPROVED_C2_DISPOSABLE_EXECUTION", "Researcher approval absent")
    require(approval.get("permitted_attempts") == 1, "Attempt count not authorized")
    require(approval.get("manifest_sha256") == sha(manifest_path), "Approval/manifest hash mismatch")
    require(type(approval.get("researcher_name")) is str and bool(approval["researcher_name"].strip()) and
            type(approval.get("review_date")) is str and bool(approval["review_date"].strip()) and
            approval.get("confirmation") == manifest.get("required_confirmation"), "Researcher attestation incomplete")
    require(manifest.get("attempt_id") == ATTEMPT and manifest.get("output_path") == str(OUTPUT), "Output/attempt binding mismatch")
    require(approval.get("output_path") == str(OUTPUT), "Approval output mismatch")
    require(manifest.get("service_unit") == SERVICE_UNIT and approval.get("service_unit") == SERVICE_UNIT and
            manifest.get("service_control_group") == SERVICE_GROUP and
            approval.get("service_control_group") == SERVICE_GROUP and
            manifest.get("service_uid") == approval.get("service_uid") == 1000,
            "Dedicated service identity mismatch")
    require(manifest.get("host_receipt_sha256") == approval.get("host_receipt_sha256") ==
            HOST_RECEIPT_SHA256 == sha(HOST_RECEIPT), "Historical host receipt mismatch")
    require(manifest.get("host_readiness_receipt_sha256") ==
            approval.get("host_readiness_receipt_sha256") ==
            HOST_READINESS_RECEIPT_SHA256 == sha(HOST_READINESS_RECEIPT),
            "Host-only readiness receipt mismatch")
    require(not OUTPUT.exists() and not OUTPUT.parent.exists(), "Create-only output namespace already exists")
    require(tuple(manifest.get("cases", ())) == CASES, "Fixture case list changed")
    require(manifest.get("implementation_version") == "full-rq1-stage-c2-fixture-0.3.1-pending", "Fixture version changed")
    require(manifest.get("python_executable") == str(Path(os.sys.executable).absolute()) and
            manifest.get("python_sha256") == sha(Path(os.sys.executable).resolve()), "Python identity changed")
    expected = manifest.get("implementation_sha256")
    require(type(expected) is dict and set(expected) == set(FILES), "Implementation inventory missing")
    require(all(sha(PACKAGE / name) == expected[name] for name in FILES), "Fixture implementation changed")
    policy_path = Path(manifest.get("resource_policy_path", ""))
    require(policy_path.is_absolute() and sha(policy_path) == manifest.get("resource_policy_sha256"), "Resource policy changed")
    policy = load(policy_path)
    validate_policy(policy)
    require(policy.get("cgroup_path") == str(FIXTURE) and
            manifest.get("cgroup_path") == policy.get("cgroup_path") and
            approval.get("cgroup_path") == policy.get("cgroup_path"), "Cgroup binding mismatch")
    return manifest, approval, policy


def authorize(manifest_path: Path, authorization_path: Path) -> tuple[dict, dict, dict]:
    manifest, approval, policy = authorize_static(manifest_path, authorization_path)
    cgroup_snapshot(Path(policy["cgroup_path"]), policy, require_empty=True)
    return manifest, approval, policy
