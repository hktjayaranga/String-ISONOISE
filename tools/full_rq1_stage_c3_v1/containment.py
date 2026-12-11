"""Fail-closed worker supervision in an approved private cgroup leaf.

This is an integration component, not a launcher. A future approved controller
must bind its service/leaf path and numerical policy before calling it.
"""

from __future__ import annotations

import os
import json
from pathlib import Path
import resource
import signal
import subprocess
import time

from .contract import require, sha


def _number(path: Path) -> int:
    raw = path.read_text().strip()
    require(raw.isdecimal(), f"Unbounded or invalid cgroup control: {path}")
    return int(raw)


def check_private_leaf(policy: dict) -> dict:
    service = Path(policy["service_cgroup"])
    controller = service / "controller"
    leaf = service / "worker"
    require(service.is_absolute() and service.is_relative_to(Path("/sys/fs/cgroup/system.slice")) and
            service.name == policy["service_unit"], "Unexpected service identity")
    require(not any(path.is_symlink() for path in (service, controller, leaf)), "Linked cgroup path")
    require(all(path.is_dir() and path.stat().st_uid == os.getuid() for path in (service, controller, leaf)),
            "Missing delegated private service")
    require(os.getxattr(service, "user.delegate") == b"1", "Systemd delegation absent")
    require(not (leaf.stat().st_mode & 0o077), "Worker leaf is not owner-only")
    require({p.name for p in service.iterdir() if p.is_dir()} == {"controller", "worker"},
            "Unrelated service subgroup")
    require((controller / "cgroup.procs").read_text().split() == [str(os.getpid())],
            "Controller subgroup contains another process")
    require(not (service / "cgroup.procs").read_text().strip() and
            not (leaf / "cgroup.procs").read_text().strip(), "Service or worker leaf is occupied")
    require(_number(leaf / "memory.max") == policy["aggregate_memory_bytes"] and
            _number(leaf / "pids.max") == policy["aggregate_max_pids"], "Resource readback mismatch")
    require((leaf / "cgroup.kill").is_file() and os.access(leaf / "cgroup.procs", os.W_OK) and
            os.access(leaf / "cgroup.kill", os.W_OK), "Private cleanup controls unavailable")
    current = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1].lstrip("/")
    require(current == controller and not current.is_relative_to(leaf), "Controller is not isolated")
    require({"cpu", "memory", "pids"}.issubset(set((service / "cgroup.subtree_control").read_text().split())),
            "Required controllers not delegated")
    return {"service": str(service), "controller_pid": os.getpid(), "worker_leaf": str(leaf),
            "memory_max": _number(leaf / "memory.max"), "pids_max": _number(leaf / "pids.max")}


def _enter_leaf(policy: dict) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (policy["address_space_bytes"], policy["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_CPU, (policy["cpu_soft_seconds"], policy["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (policy["file_cap_bytes"], policy["file_cap_bytes"]))
    (Path(policy["service_cgroup"]) / "worker" / "cgroup.procs").write_text(str(os.getpid()))


def run_contained_worker(argv: list[str], cwd: Path, output: Path, policy: dict) -> dict:
    """One create-only worker. Kill only its private leaf, including descendants."""
    require(type(argv) is list and bool(argv) and all(type(x) is str for x in argv), "Unbound command")
    require(Path(argv[0]).is_absolute() and sha(Path(argv[0])) == policy["executable_sha256"],
            "Executable fingerprint mismatch")
    require(policy["cpu_hard_seconds"] > policy["cpu_soft_seconds"] > 0 and
            policy["whole_run_wall_seconds"] > 0 and policy["cleanup_grace_seconds"] > 0,
            "Invalid worker limits")
    before = check_private_leaf(policy)
    output.mkdir(parents=True, exist_ok=False)
    stdout_path, stderr_path = output / "stdout.bin", output / "stderr.bin"
    start, timed_out, returncode, proc, error = time.monotonic(), False, None, None, None
    cleanup = {"attempted": False, "verified_empty": False, "error": None}
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            proc = subprocess.Popen(argv, cwd=cwd, stdout=stdout, stderr=stderr,
                                    stdin=subprocess.DEVNULL, start_new_session=True, close_fds=True,
                                    preexec_fn=lambda: _enter_leaf(policy))
            try:
                returncode = proc.wait(timeout=policy["whole_run_wall_seconds"])
            except subprocess.TimeoutExpired:
                timed_out = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if proc is not None:
            try:
                cleanup["attempted"] = True
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=policy["cleanup_grace_seconds"])
                except subprocess.TimeoutExpired:
                    pass
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                leaf = Path(policy["service_cgroup"]) / "worker"
                require(leaf.is_dir() and leaf.stat().st_uid == os.getuid(), "Cleanup target changed")
                (leaf / "cgroup.kill").write_text("1")
                proc.wait()
                check_private_leaf(policy)
                cleanup["verified_empty"] = True
            except BaseException as exc:
                cleanup["error"] = {"type": type(exc).__name__, "message": str(exc)}
    sizes = [path.stat().st_size if path.exists() else None for path in (stdout_path, stderr_path)]
    receipt = {"argv": argv, "elapsed_seconds": time.monotonic() - start,
               "returncode": returncode, "timed_out": timed_out,
               "complete": returncode == 0 and not timed_out and error is None and cleanup["verified_empty"],
               "error": error, "cleanup": cleanup,
               "stdout_sha256": sha(stdout_path) if stdout_path.exists() else None,
               "stderr_sha256": sha(stderr_path) if stderr_path.exists() else None,
               "stdout_bytes": sizes[0], "stderr_bytes": sizes[1], "containment_before": before}
    if any(size is not None and size > policy["output_stream_cap_bytes"] for size in sizes):
        receipt["complete"] = False
        receipt["output_cap_exceeded"] = True
    with (output / "worker_receipt.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True)
        stream.write("\n")
    require(cleanup["verified_empty"], "Worker cleanup unverified; stop campaign")
    require(error is None and not receipt.get("output_cap_exceeded"), "Worker execution incomplete")
    return receipt
