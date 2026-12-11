"""Create-only, synthetic-only V3 C2 supervisor. Importing runs nothing."""

from __future__ import annotations

import argparse
import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

from .contract import ATTEMPT, CASES, OUTPUT, PACKAGE, GateError, authorize, cgroup_snapshot, require, sha
from . import negative_checks


def _write_new(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, sort_keys=True)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())


def _ledger(path: Path, value: dict) -> None:
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(value, sort_keys=True) + "\n")
        out.flush()
        os.fsync(out.fileno())


def _events(path: Path) -> dict[str, int]:
    return {line.split()[0]: int(line.split()[1]) for line in path.read_text().splitlines() if len(line.split()) == 2}


def _memory_probe_snapshot(group: Path, policy: dict) -> dict:
    names = ("memory.max", "memory.peak", "memory.events", "memory.events.local",
             "memory.swap.max", "memory.swap.peak", "memory.swap.events")
    parent = group.parent
    require(all((scope / name).is_file() and not (scope / name).is_symlink()
                for scope in (group, parent) for name in names),
            "Required leaf memory or swap readback unavailable")
    memory_max = (group / "memory.max").read_text().strip()
    swap_max = (group / "memory.swap.max").read_text().strip()
    peak = (group / "memory.peak").read_text().strip()
    swap_peak = (group / "memory.swap.peak").read_text().strip()
    parent_memory_max = (parent / "memory.max").read_text().strip()
    parent_swap_max = (parent / "memory.swap.max").read_text().strip()
    parent_peak = (parent / "memory.peak").read_text().strip()
    parent_swap_peak = (parent / "memory.swap.peak").read_text().strip()
    require(memory_max == str(policy["probe_memory_bytes"]) and
            swap_max == str(policy["memory_probe_swap_max_bytes"]) and
            parent_memory_max == str(policy["aggregate_memory_bytes"]) and
            peak.isdecimal() and swap_peak.isdecimal() and
            parent_peak.isdecimal() and parent_swap_peak.isdecimal() and
            (parent_swap_max == "max" or parent_swap_max.isdecimal()),
            "Leaf memory or swap limit/readback mismatch")
    return {"memory_max_bytes": int(memory_max), "memory_peak_bytes": int(peak),
            "memory_events": _events(group / "memory.events"),
            "memory_events_local": _events(group / "memory.events.local"),
            "swap_max_bytes": int(swap_max), "swap_peak_bytes": int(swap_peak),
            "swap_events": _events(group / "memory.swap.events"),
            "parent_memory_max_bytes": int(parent_memory_max),
            "parent_memory_peak_bytes": int(parent_peak),
            "parent_memory_events": _events(parent / "memory.events"),
            "parent_memory_events_local": _events(parent / "memory.events.local"),
            "parent_swap_max": parent_swap_max,
            "parent_swap_peak_bytes": int(parent_swap_peak),
            "parent_swap_events": _events(parent / "memory.swap.events")}


def _leaf(parent: Path, name: str, policy: dict) -> Path:
    require(name in CASES, "Unauthorized synthetic case")
    path = parent / name
    require(path.parent == parent and not path.exists(), "Probe cgroup already exists")
    path.mkdir(mode=0o700, exist_ok=False)
    memory = policy["probe_memory_bytes"] if name == "memory" else policy["aggregate_memory_bytes"]
    pids = policy["probe_max_pids"] if name == "pids" else policy["aggregate_max_pids"]
    (path / "memory.max").write_text(str(memory))
    (path / "pids.max").write_text(str(pids))
    if name == "memory":
        swap_control = path / "memory.swap.max"
        require(swap_control.is_file() and not swap_control.is_symlink() and
                os.access(swap_control, os.W_OK), "Dedicated leaf swap control unavailable or unwritable")
        swap_control.write_text(str(policy["memory_probe_swap_max_bytes"]))
        require(swap_control.read_text().strip() == str(policy["memory_probe_swap_max_bytes"]),
                "Dedicated leaf swap limit readback mismatch")
    require((path / "cgroup.kill").is_file() and
            (path / "memory.max").read_text().strip() == str(memory) and
            (path / "pids.max").read_text().strip() == str(pids) and
            not (path / "cgroup.procs").read_text().strip(), "Probe cgroup controls not established")
    return path


def _child_limits(group: Path, address: int, file_cap: int, cpu_soft: int, cpu_hard: int) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (address, address))
    resource.setrlimit(resource.RLIMIT_FSIZE, (file_cap, file_cap))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_soft, cpu_hard))
    (group / "cgroup.procs").write_text(str(os.getpid()))


def _cleanup(proc: subprocess.Popen | None, group: Path, approved_parent: Path, grace: float) -> float:
    started = time.monotonic()
    deadline = time.monotonic() + grace
    if proc is not None and proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=min(0.2, max(0.0, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    # The leaf was created by this attempt, was empty, and is a child of the
    # approved dedicated parent. Never issue cgroup.kill on a shared ancestor.
    require(group.parent == approved_parent and group.name in CASES and group.is_dir() and
            group.stat().st_uid == os.getuid() and not (group.stat().st_mode & 0o022) and
            (group / "cgroup.kill").is_file(), "Unsafe cleanup target")
    (group / "cgroup.kill").write_text("1")
    if proc is not None:
        proc.wait(timeout=max(0.0, deadline - time.monotonic()))
    while (group / "cgroup.procs").read_text().strip() and time.monotonic() < deadline:
        time.sleep(0.01)
    require(not (group / "cgroup.procs").read_text().strip() and
            "populated 0" in (group / "cgroup.events").read_text().splitlines(),
            "Descendant remained in probe cgroup")
    return time.monotonic() - started


def _case(name: str, group: Path, attempt: Path, policy: dict, attempt_deadline: float) -> dict:
    case_dir = attempt / name
    case_dir.mkdir(mode=0o700, exist_ok=False)
    group_events_before = {"memory": _events(group / "memory.events"),
                           "pids": _events(group / "pids.events"), "cpu": _events(group / "cpu.stat")}
    memory_probe_before = _memory_probe_snapshot(group, policy) if name == "memory" else None
    wall = policy["probe_wall_seconds"] if name in ("wall", "tree", "pids", "memory", "compiler_wall", "whole_deadline") else policy["per_call_wall_seconds"]
    if name == "cpu":
        wall = policy["probe_cpu_wall_seconds"]
    if name == "memory":
        wall = policy["memory_probe_wall_seconds"]
    if name == "compiler_wall":
        wall = policy["probe_compiler_wall_seconds"]
    if name == "whole_deadline":
        simulated_whole_deadline = time.monotonic() + policy["probe_whole_deadline_seconds"]
        wall = min(policy["per_call_wall_seconds"], simulated_whole_deadline - time.monotonic())
    wall = min(wall, attempt_deadline - time.monotonic())
    require(wall > 0, "Disposable whole-attempt deadline exhausted")
    address = policy["probe_address_space_bytes"] if name == "address_space" else policy["address_space_bytes"]
    file_cap = policy["probe_file_cap_bytes"] if name == "file" else min(policy["file_cap_bytes"], policy["output_stream_cap_bytes"])
    argv = [sys.executable, "-I", str(PACKAGE / "probe_child.py"), name]
    if name == "file":
        argv.append(str(case_dir / "synthetic-output.bin"))
    outpath, errpath = case_dir / "stdout.bin", case_dir / "stderr.bin"
    proc = None
    cleanup_elapsed = None
    started = time.monotonic()
    timed_out = False
    try:
        with outpath.open("xb") as out, errpath.open("xb") as err:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    cwd=case_dir, start_new_session=True, close_fds=True,
                                    preexec_fn=lambda: _child_limits(
                                        group, address, file_cap, policy["call_cpu_soft_seconds"],
                                        policy["call_cpu_hard_seconds"]),
                                    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"})
            try:
                code = proc.wait(timeout=wall)
            except subprocess.TimeoutExpired:
                code, timed_out = None, True
    finally:
        cleanup_elapsed = _cleanup(proc, group, Path(policy["cgroup_path"]), policy["cleanup_grace_seconds"])
    after = {"memory": _events(group / "memory.events"),
             "pids": _events(group / "pids.events"), "cpu": _events(group / "cpu.stat")}
    memory_probe_after = _memory_probe_snapshot(group, policy) if name == "memory" else None
    record = {"case": name, "argv": argv, "python_sha256": sha(Path(sys.executable).resolve()),
              "probe_source_sha256": sha(PACKAGE / "probe_child.py"), "pid": proc.pid if proc else None,
              "cgroup_path": str(group), "cgroup_memory_max": (group / "memory.max").read_text().strip(),
              "cgroup_pids_max": (group / "pids.max").read_text().strip(),
              "address_space_limit": address, "file_limit": file_cap,
              "cpu_soft_hard": [policy["call_cpu_soft_seconds"], policy["call_cpu_hard_seconds"]],
              "wall_limit_seconds": wall, "elapsed_seconds": time.monotonic() - started,
              "cleanup_elapsed_seconds": cleanup_elapsed,
              "deadline_kind": "SHORTENED_WHOLE_ATTEMPT" if name == "whole_deadline" else
                               "SHORTENED_COMPILER" if name == "compiler_wall" else "PER_CALL_OR_PROBE",
              "timed_out": timed_out, "returncode": code,
              "events_before": group_events_before, "events_after": after,
              "remaining_cgroup_procs": (group / "cgroup.procs").read_text().split(),
              "cgroup_events_after": (group / "cgroup.events").read_text(),
              "stdout_path": str(outpath), "stdout_sha256": sha(outpath), "stdout_bytes": outpath.stat().st_size,
              "stderr_path": str(errpath), "stderr_sha256": sha(errpath), "stderr_bytes": errpath.stat().st_size,
              "output_cap_hit": outpath.stat().st_size >= policy["output_stream_cap_bytes"] or
                                errpath.stat().st_size >= policy["output_stream_cap_bytes"]}
    if name == "memory":
        record["memory_probe_before"] = memory_probe_before
        record["memory_probe_after"] = memory_probe_after
    if name == "file":
        target = case_dir / "synthetic-output.bin"
        record["file_path"] = str(target) if target.exists() else None
        record["file_sha256"] = sha(target) if target.exists() else None
        record["file_bytes"] = target.stat().st_size if target.exists() else None
        record["file_cap_hit"] = target.exists() and target.stat().st_size >= policy["probe_file_cap_bytes"]
    return record


def _check_case(record: dict, policy: dict) -> None:
    name = record["case"]
    require(not record["remaining_cgroup_procs"], "Process-tree cleanup failed")
    if name in ("normal", "address_space"):
        require(record["returncode"] == (0 if name == "normal" else 1) and not record["timed_out"],
                f"Unexpected normal/address-space result: {name}")
    elif name in ("wall", "tree", "compiler_wall", "whole_deadline"):
        require(record["timed_out"], f"Wall deadline did not fire: {name}")
    elif name == "cpu":
        require(record["returncode"] is not None and record["returncode"] < 0 and not record["timed_out"],
                "CPU limit did not terminate synthetic loop")
    elif name == "memory":
        before, after = record["events_before"]["memory"], record["events_after"]["memory"]
        local_before = record["memory_probe_before"]["memory_events_local"]
        local_after = record["memory_probe_after"]["memory_events_local"]
        require(record["memory_probe_before"]["swap_max_bytes"] == 0 and
                record["memory_probe_after"]["swap_max_bytes"] == 0 and
                record["memory_probe_after"]["swap_peak_bytes"] == 0,
                "Memory probe swap isolation not demonstrated")
        require((after.get("oom", 0) > before.get("oom", 0) or
                 after.get("oom_kill", 0) > before.get("oom_kill", 0)) and
                (local_after.get("oom", 0) > local_before.get("oom", 0) or
                 local_after.get("oom_kill", 0) > local_before.get("oom_kill", 0)),
                "Leaf memory OOM event was not demonstrated")
    elif name == "pids":
        before, after = record["events_before"]["pids"], record["events_after"]["pids"]
        require(after.get("max", 0) > before.get("max", 0), "Aggregate pid limit event was not demonstrated")
    elif name == "output":
        require(record["stdout_bytes"] >= policy["output_stream_cap_bytes"] and record["returncode"] != 0,
                "Output cap not demonstrated")
    elif name == "file":
        require(record["file_bytes"] == policy["probe_file_cap_bytes"] and record["returncode"] != 0,
                "File cap not demonstrated")


def _inventory(attempt: Path) -> None:
    files = {str(p.relative_to(attempt)): sha(p) for p in sorted(attempt.rglob("*")) if p.is_file() and p.name != "file_inventory.json"}
    _write_new(attempt / "file_inventory.json", files)


def run(manifest_path: Path, authorization_path: Path) -> Path:
    manifest, approval, policy = authorize(manifest_path, authorization_path)
    negative_preflight = negative_checks.preflight(manifest_path, authorization_path, policy)
    OUTPUT.parent.mkdir(parents=True, exist_ok=False)
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    ledger_path = OUTPUT / "events.jsonl"
    started = time.monotonic()
    try:
        _write_new(OUTPUT / "binding_receipt.json", {
            "manifest_sha256": sha(manifest_path), "authorization_sha256": sha(authorization_path),
            "resource_policy_sha256": sha(Path(manifest["resource_policy_path"])),
            "implementation_sha256": manifest["implementation_sha256"],
            "cgroup_before": cgroup_snapshot(Path(policy["cgroup_path"]), policy, require_empty=True),
            "attempt_id": ATTEMPT})
        _write_new(OUTPUT / "negative_gates.json", negative_preflight +
                   [negative_checks.post_create(manifest_path, authorization_path)])
        for name in CASES:
            require(time.monotonic() - started < policy["probe_attempt_max_seconds"], "Disposable attempt deadline")
            group = _leaf(Path(policy["cgroup_path"]), name, policy)
            record = _case(name, group, OUTPUT, policy, started + policy["probe_attempt_max_seconds"])
            _ledger(ledger_path, record)
            _check_case(record, policy)
        _write_new(OUTPUT / "summary.json", {"status": "COMPLETE_PENDING_INDEPENDENT_VERIFICATION",
                                               "cases": len(CASES), "elapsed_seconds": time.monotonic() - started})
    except BaseException as exc:
        _write_new(OUTPUT / "terminal_failure.json", {"status": "INCOMPLETE", "error_type": type(exc).__name__,
                                                       "error": str(exc), "elapsed_seconds": time.monotonic() - started})
        raise
    finally:
        _inventory(OUTPUT)
    return OUTPUT


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "run"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        authorize(args.manifest, args.authorization)
        if args.action == "check":
            print(json.dumps({"status": "PRECHECK_PASS", "attempt": ATTEMPT}))
            return 0
        output = run(args.manifest, args.authorization)
        print(json.dumps({"status": "COMPLETE_PENDING_INDEPENDENT_VERIFICATION", "path": str(output)}))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "FAIL_CLOSED", "error_type": type(exc).__name__, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
