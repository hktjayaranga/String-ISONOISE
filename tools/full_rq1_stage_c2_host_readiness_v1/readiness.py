"""Private-service readiness receipt, separate from Stage C2 execution approval.

The `readiness` action uses the previously approved HOST SETUP authorization.
It prepares only an empty cgroup fixture and emits a create-only receipt.
The `run-gate` action is a future, separately approved handoff to V2; it
rechecks the fresh service before exec and cannot run with host setup alone.
Importing this module has no side effects. Neither action has been run.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from tools.full_rq1_stage_c2_v2.contract import (
    CONTROLLER, FIXTURE, ROOT, SERVICE_GROUP, SERVICE_ROOT, SERVICE_UNIT,
    _mount_is_rw, authorize_static,
)

PACKAGE = Path(__file__).resolve().parent
FILES = ("__init__.py", "readiness.py", "verifier.py")
MANIFEST = ROOT / "assessments/full-rq1-stage-c2-host-readiness-v1-20261108/HOST_READINESS_MANIFEST_PENDING_v1.json"
SETUP_APPROVAL = ROOT / "assessments/full-rq1-stage-c2-host-setup-authorization-v1-20261108/STAGE_C2_HOST_SETUP_RESEARCHER_AUTHORIZATION_v1.json"
SETUP_APPROVAL_SHA256 = "bc5556f04b430880102ebe15525fbf2358f114774eed080d29097f8be005df44"
HOST_DOCS = ROOT / "assessments/full-rq1-stage-c2-host-delegation-v1-20261108"
V2_POLICY = ROOT / "assessments/full-rq1-stage-c2-execution-preparation-v2-20261108/STAGE_C2_PROPOSED_RESOURCE_POLICY_v2.json"
OUTPUT = ROOT / "data/full-rq1-stage-c2-host-readiness-v1-20261108/attempt-readiness-001"
MEMORY = 2147483648
PIDS = 32
CONTROLLERS = {"cpu", "memory", "pids"}


class ReadinessError(RuntimeError):
    pass


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ReadinessError(message)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def load(path: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), f"Missing or linked binding: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, f"Invalid JSON object: {path}")
    return value


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_new(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, sort_keys=True, indent=2)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())


def _hash_sidecar(path: Path) -> None:
    with path.with_name(path.name + ".sha256").open("x", encoding="ascii") as out:
        out.write(sha(path) + "  " + path.name + "\n")
        out.flush()
        os.fsync(out.fileno())


def check_manifest(path: Path) -> dict:
    require(path == MANIFEST, "Wrong host-readiness manifest path")
    m = load(path)
    require(m.get("campaign") == "FULL_RQ1_STAGE_C2_HOST_READINESS_V1" and
            m.get("status") == "PREPARED_HOST_SETUP_ONLY" and
            m.get("service_unit") == SERVICE_UNIT and
            m.get("service_control_group") == SERVICE_GROUP and
            m.get("controller_cgroup") == str(CONTROLLER) and
            m.get("fixture_cgroup") == str(FIXTURE) and
            m.get("service_uid") == 1000 and
            m.get("output_path") == str(OUTPUT) and
            m.get("memory_max_bytes") == MEMORY and m.get("pids_max") == PIDS and
            m.get("host_setup_authorization_path") == str(SETUP_APPROVAL) and
            m.get("v2_policy_path") == str(V2_POLICY) and
            m.get("synthetic_probes_authorized") is False and
            m.get("benchmark_programs_authorized") is False, "Readiness scope changed")
    require(m.get("python_executable") == str(Path(sys.executable).absolute()) and
            m.get("python_sha256") == sha(Path(sys.executable).resolve()), "Python binding changed")
    require(type(m.get("source_sha256")) is dict and set(m["source_sha256"]) == set(FILES) and
            all(sha(PACKAGE / n) == m["source_sha256"][n] for n in FILES),
            "Readiness implementation changed")
    canonical = json.dumps(m["source_sha256"], sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    require(m.get("source_list_sha256") == hashlib.sha256(canonical).hexdigest(),
            "Readiness source-list digest changed")
    require(m.get("v2_policy_sha256") == sha(V2_POLICY), "V2 resource policy changed")
    policy = load(V2_POLICY)
    require(policy.get("cgroup_path") == str(FIXTURE) and
            policy.get("aggregate_memory_bytes") == MEMORY and
            policy.get("aggregate_max_pids") == PIDS, "Fixture limit binding changed")
    return m


def check_host_setup_approval(m: dict) -> None:
    require(m.get("host_setup_authorization_sha256") == SETUP_APPROVAL_SHA256 == sha(SETUP_APPROVAL),
            "Host-setup approval changed")
    a = load(SETUP_APPROVAL)
    require(a.get("campaign") == "FULL_RQ1_STAGE_C2_PRIVATE_HOST_SETUP_V1" and
            a.get("status") == "APPROVED_HOST_SETUP_AND_CAPABILITY_INSPECTION_ONLY" and
            bool(a.get("researcher_name")) and bool(a.get("review_date")) and
            a.get("fixture_execution_authorized") is False and
            a.get("synthetic_workload_probes_authorized") is False and
            a.get("benchmark_or_scientific_execution_authorized") is False,
            "Host-setup-only authorization missing")
    docs = a.get("approved_documents_sha256")
    require(type(docs) is dict and len(docs) == 4 and
            all(sha(HOST_DOCS / name) == digest for name, digest in docs.items()),
            "Host-setup approval document binding mismatch")


def _systemd_properties() -> dict[str, str]:
    result = subprocess.run(
        ["/usr/bin/systemctl", "show", SERVICE_UNIT, "-p", "ActiveState", "-p", "ControlGroup",
         "-p", "Delegate", "-p", "DelegateSubgroup", "-p", "MainPID", "-p", "User",
         "--no-pager"],
        capture_output=True, text=True, check=False, timeout=5,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
    )
    require(result.returncode == 0, "Cannot independently read systemd unit properties")
    props = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    delegation = props.get("Delegate", "")
    require(props.get("ActiveState") == "active" and
            props.get("ControlGroup") == SERVICE_GROUP and
            props.get("MainPID") == str(os.getpid()) and
            props.get("User") == "thilina-jayaranga" and
            (delegation == "yes" or CONTROLLERS.issubset(set(delegation.split()))) and
            props.get("DelegateSubgroup") == "controller", "Wrong systemd unit or delegation")
    return props


def inspect_private_service() -> dict:
    require(os.getuid() == 1000 and _mount_is_rw(), "Wrong UID or read-only cgroup mount")
    require(SERVICE_ROOT.is_dir() and CONTROLLER.is_dir() and not SERVICE_ROOT.is_symlink() and
            not CONTROLLER.is_symlink() and SERVICE_ROOT.stat().st_uid == os.getuid() and
            CONTROLLER.stat().st_uid == os.getuid() and
            os.getxattr(SERVICE_ROOT, "user.delegate") == b"1", "Service delegation unavailable")
    current = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1].lstrip("/")
    require(current == CONTROLLER and
            (CONTROLLER / "cgroup.procs").read_text().split() == [str(os.getpid())] and
            not any(p.is_dir() for p in CONTROLLER.iterdir()) and
            not (SERVICE_ROOT / "cgroup.procs").read_text().strip() and
            {p.name for p in SERVICE_ROOT.iterdir() if p.is_dir()} == {"controller"} and
            not FIXTURE.exists(), "Unexpected process or cgroup in dedicated service")
    require(CONTROLLERS.issubset(set((SERVICE_ROOT / "cgroup.controllers").read_text().split())),
            "Required controllers not delegated")
    properties = _systemd_properties()
    mount = next((line for line in Path("/proc/self/mountinfo").read_text().splitlines()
                  if line.split()[4] == "/sys/fs/cgroup" and "- cgroup2 " in line), "")
    require(bool(mount), "Cgroup v2 mount not found")
    return {"systemd_properties": properties, "mountinfo": mount,
            "self_cgroup": Path("/proc/self/cgroup").read_text().strip(),
            "service_root": str(SERVICE_ROOT), "controller": str(CONTROLLER),
            "controller_pid": os.getpid(),
            "service_children": [p.name for p in SERVICE_ROOT.iterdir() if p.is_dir()],
            "service_root_uid": SERVICE_ROOT.stat().st_uid,
            "controller_uid": CONTROLLER.stat().st_uid,
            "delegation_xattr": os.getxattr(SERVICE_ROOT, "user.delegate").decode(),
            "controller_procs": (CONTROLLER / "cgroup.procs").read_text().split(),
            "controller_children": [p.name for p in CONTROLLER.iterdir() if p.is_dir()],
            "service_root_procs": (SERVICE_ROOT / "cgroup.procs").read_text().split(),
            "available_controllers": (SERVICE_ROOT / "cgroup.controllers").read_text().split()}


def prepare_empty_fixture() -> dict:
    enabled = set((SERVICE_ROOT / "cgroup.subtree_control").read_text().split())
    if not CONTROLLERS.issubset(enabled):
        (SERVICE_ROOT / "cgroup.subtree_control").write_text("+cpu +memory +pids")
    require(CONTROLLERS.issubset(set((SERVICE_ROOT / "cgroup.subtree_control").read_text().split())),
            "Delegated controllers not activated")
    FIXTURE.mkdir(mode=0o700, exist_ok=False)
    FIXTURE.chmod(0o700)
    require(FIXTURE.stat().st_uid == os.getuid() and not (FIXTURE.stat().st_mode & 0o077),
            "Fixture owner or mode unsafe")
    (FIXTURE / "memory.max").write_text(str(MEMORY))
    (FIXTURE / "pids.max").write_text(str(PIDS))
    require({"memory", "pids"}.issubset(set((FIXTURE / "cgroup.controllers").read_text().split())),
            "Nested memory or pids unavailable")
    (FIXTURE / "cgroup.subtree_control").write_text("+memory +pids")
    controls = ("cgroup.procs", "cgroup.kill", "memory.max", "pids.max", "cgroup.subtree_control")
    require(all((FIXTURE / name).is_file() and os.access(FIXTURE / name, os.W_OK) for name in controls) and
            (FIXTURE / "memory.max").read_text().strip() == str(MEMORY) and
            (FIXTURE / "pids.max").read_text().strip() == str(PIDS) and
            {"memory", "pids"}.issubset(set((FIXTURE / "cgroup.subtree_control").read_text().split())) and
            not (FIXTURE / "cgroup.procs").read_text().strip() and
            not any(p.is_dir() for p in FIXTURE.iterdir()), "Fixture control or emptiness check failed")
    return {"fixture_path": str(FIXTURE), "fixture_uid": FIXTURE.stat().st_uid,
            "fixture_mode": oct(FIXTURE.stat().st_mode & 0o777),
            "root_enabled_controllers": (SERVICE_ROOT / "cgroup.subtree_control").read_text().split(),
            "fixture_available_controllers": (FIXTURE / "cgroup.controllers").read_text().split(),
            "fixture_enabled_controllers": (FIXTURE / "cgroup.subtree_control").read_text().split(),
            "memory_max": (FIXTURE / "memory.max").read_text().strip(),
            "pids_max": (FIXTURE / "pids.max").read_text().strip(),
            "fixture_procs": (FIXTURE / "cgroup.procs").read_text().split(),
            "fixture_children": [p.name for p in FIXTURE.iterdir() if p.is_dir()],
            "fixture_events": (FIXTURE / "cgroup.events").read_text().strip(),
            "kill_interface_present": (FIXTURE / "cgroup.kill").is_file(),
            "writable_controls": list(controls)}


def readiness(manifest_path: Path) -> int:
    m = check_manifest(manifest_path)
    check_host_setup_approval(m)
    require(not OUTPUT.exists() and not OUTPUT.parent.exists(), "Readiness output namespace already exists")
    OUTPUT.parent.mkdir(parents=True, exist_ok=False)
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    started = now()
    try:
        service = inspect_private_service()
        fixture = prepare_empty_fixture()
        receipt = {"schema_version": "1.0", "status": "HOST_CAPABILITY_READBACK_ONLY",
                   "started_utc": started, "completed_utc": now(),
                   "manifest_sha256": sha(manifest_path),
                   "host_setup_approval_sha256": sha(SETUP_APPROVAL),
                   "v2_policy_sha256": sha(V2_POLICY),
                   "source_sha256": m["source_sha256"],
                   "python_executable": str(Path(sys.executable).absolute()),
                   "python_sha256": sha(Path(sys.executable).resolve()),
                   "service": service, "fixture": fixture,
                   "synthetic_probes_executed": 0, "benchmark_programs_executed": 0}
        path = OUTPUT / "capability_receipt.json"
        _write_new(path, receipt)
        _hash_sidecar(path)
        print(json.dumps({"status": "HOST_READINESS_RECEIPT_CREATED",
                          "path": str(path), "sha256": sha(path)}))
        return 0
    except BaseException as exc:
        path = OUTPUT / "terminal_failure.json"
        _write_new(path, {"status": "HOST_READINESS_INCOMPLETE", "started_utc": started,
                          "failed_utc": now(), "error_type": type(exc).__name__, "error": str(exc)})
        _hash_sidecar(path)
        raise


def run_gate(manifest_path: Path, execution_manifest: Path, execution_authorization: Path) -> int:
    m = check_manifest(manifest_path)
    approval = load(execution_authorization)
    require(approval.get("readiness_manifest_sha256") == sha(manifest_path) and
            approval.get("readiness_source_sha256") == m["source_sha256"],
            "Execution adapter not approved")
    authorize_static(execution_manifest, execution_authorization)
    service = inspect_private_service()
    print(json.dumps({"status": "FRESH_SERVICE_READBACK_PASS", "service": service}), flush=True)
    os.execv(sys.executable, [sys.executable, "-m", "tools.full_rq1_stage_c2_v2.host_bootstrap",
                              "run", "--manifest", str(execution_manifest),
                              "--authorization", str(execution_authorization)])
    raise AssertionError("execv returned unexpectedly")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("readiness", "run-gate"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--execution-manifest", type=Path)
    parser.add_argument("--execution-authorization", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "readiness":
            require(args.execution_manifest is None and args.execution_authorization is None,
                    "Readiness cannot receive execution authorization")
            return readiness(args.manifest)
        require(args.execution_manifest is not None and args.execution_authorization is not None,
                "Missing separately approved execution bindings")
        return run_gate(args.manifest, args.execution_manifest, args.execution_authorization)
    except Exception as exc:
        print(json.dumps({"status": "HOST_READINESS_FAIL_CLOSED", "error_type": type(exc).__name__,
                          "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
