"""Private, nested fixture for a full GE worker and strict source calls."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from tools.full_rq1_stage_c3_v1.contract import require


def _number(path: Path) -> int:
    raw = path.read_text().strip()
    require(raw.isdecimal(), f"Missing finite cgroup control: {path}")
    return int(raw)


def _mount_rw() -> bool:
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        if len(fields) > 9 and fields[4] == "/sys/fs/cgroup" and " - cgroup2 " in line:
            return "rw" in fields[5].split(",")
    return False


def _self_group() -> Path:
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    require(len(rows) == 1 and rows[0].startswith("0::/"), "Unexpected cgroup membership")
    return Path("/sys/fs/cgroup") / rows[0][4:].lstrip("/")


def _paths(manifest: dict) -> tuple[Path, Path, Path, dict[str, Path]]:
    service = Path("/sys/fs/cgroup") / manifest["control_group"].lstrip("/")
    controller, fixture = service / "controller", service / "fixture"
    leaves = {name: fixture / name for name in ("worker", "call", "evaluation")}
    require(str(service) == manifest["service_cgroup"] and
            manifest["controller_cgroup"] == str(controller) and
            manifest["fixture_cgroup"] == str(fixture) and
            manifest["leaf_cgroups"] == {name: str(path) for name, path in leaves.items()},
            "Private cgroup paths changed")
    return service, controller, fixture, leaves


def _identity(manifest: dict) -> dict:
    result = subprocess.run(["/usr/bin/systemctl", "show", manifest["service_unit"],
                             "--property=ControlGroup,Delegate,DelegateSubgroup,User,MainPID",
                             "--no-pager"], capture_output=True, text=True, timeout=5)
    require(result.returncode == 0, "Cannot read service identity")
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    require(fields.get("ControlGroup") == manifest["control_group"] and
            fields.get("Delegate") == "yes" and fields.get("DelegateSubgroup") == "controller" and
            fields.get("User") == "thilina-jayaranga" and fields.get("MainPID") == str(os.getpid()),
            "Wrong systemd service, delegation or controller PID")
    return fields


def _service_only(manifest: dict) -> tuple[Path, Path, Path, dict[str, Path], dict]:
    service, controller, fixture, leaves = _paths(manifest)
    require(os.getuid() == manifest["service_uid"] and _mount_rw() and
            service.is_dir() and not service.is_symlink() and
            service.stat().st_uid == os.getuid() and os.getxattr(service, "user.delegate") == b"1",
            "No private writable delegated service")
    systemd = _identity(manifest)
    require(_self_group() == controller and controller.is_dir() and
            (controller / "cgroup.procs").read_text().split() == [str(os.getpid())] and
            not (service / "cgroup.procs").read_text().strip(),
            "Controller is not isolated")
    require({"cpu", "memory", "pids"}.issubset(set((service / "cgroup.controllers").read_text().split())),
            "Required controllers not delegated")
    return service, controller, fixture, leaves, systemd


def prepare(manifest: dict, policy: dict) -> dict:
    service, _, fixture, leaves, _ = _service_only(manifest)
    require({p.name for p in service.iterdir() if p.is_dir()} == {"controller"} and
            not fixture.exists(), "Service has an existing or unrelated fixture")
    required = {"cpu", "memory", "pids"}
    if not required.issubset(set((service / "cgroup.subtree_control").read_text().split())):
        (service / "cgroup.subtree_control").write_text("+cpu +memory +pids")
    require(required.issubset(set((service / "cgroup.subtree_control").read_text().split())),
            "Service controllers not activated")
    fixture.mkdir(mode=0o700, exist_ok=False)
    fixture.chmod(0o700)
    require(fixture.stat().st_uid == os.getuid() and not fixture.stat().st_mode & 0o077,
            "Fixture ownership/mode unsafe")
    for name, value in (("memory.max", policy["aggregate_fixture_memory_bytes"]),
                        ("memory.swap.max", policy["aggregate_fixture_swap_bytes"]),
                        ("pids.max", policy["aggregate_fixture_max_pids"])):
        control = fixture / name
        require(control.is_file() and os.access(control, os.W_OK), f"Unavailable fixture control: {name}")
        control.write_text(str(value))
        require(_number(control) == value, f"Fixture {name} readback mismatch")
    require(required.issubset(set((fixture / "cgroup.controllers").read_text().split())),
            "Nested controllers unavailable")
    (fixture / "cgroup.subtree_control").write_text("+cpu +memory +pids")
    require(required.issubset(set((fixture / "cgroup.subtree_control").read_text().split())),
            "Nested controllers not activated")
    for leaf in leaves.values():
        leaf.mkdir(mode=0o700, exist_ok=False)
        leaf.chmod(0o700)
        for name, value in (("memory.max", policy["aggregate_fixture_memory_bytes"]),
                            ("memory.swap.max", policy["aggregate_fixture_swap_bytes"]),
                            ("pids.max", policy["aggregate_fixture_max_pids"])):
            control = leaf / name
            require(control.is_file() and os.access(control, os.W_OK), f"Unavailable leaf control: {name}")
            control.write_text(str(value))
            require(_number(control) == value, f"Leaf {name} readback mismatch")
    return readback(manifest, policy, require_empty=True)


def readback(manifest: dict, policy: dict, *, require_empty: bool) -> dict:
    service, _, fixture, leaves, systemd = _service_only(manifest)
    require({p.name for p in service.iterdir() if p.is_dir()} == {"controller", "fixture"} and
            {p.name for p in fixture.iterdir() if p.is_dir()} == set(leaves) and
            not (fixture / "cgroup.procs").read_text().strip(),
            "Private fixture hierarchy changed")
    require(_number(fixture / "memory.max") == policy["aggregate_fixture_memory_bytes"] and
            _number(fixture / "memory.swap.max") == policy["aggregate_fixture_swap_bytes"] and
            _number(fixture / "pids.max") == policy["aggregate_fixture_max_pids"],
            "Aggregate fixture limit changed")
    result = {"systemd_identity": systemd, "service_unit": manifest["service_unit"],
              "controller_pid": os.getpid(), "fixture_memory_max": _number(fixture / "memory.max"),
              "fixture_memory_swap_max": _number(fixture / "memory.swap.max"),
              "fixture_pids_max": _number(fixture / "pids.max"),
              "fixture_memory_events": (fixture / "memory.events").read_text(),
              "fixture_pids_events": (fixture / "pids.events").read_text(), "leaves": {}}
    for name, leaf in leaves.items():
        require(leaf.is_dir() and not leaf.is_symlink() and leaf.stat().st_uid == os.getuid() and
                not leaf.stat().st_mode & 0o077 and
                _number(leaf / "memory.max") == policy["aggregate_fixture_memory_bytes"] and
                _number(leaf / "memory.swap.max") == policy["aggregate_fixture_swap_bytes"] and
                _number(leaf / "pids.max") == policy["aggregate_fixture_max_pids"] and
                (leaf / "cgroup.kill").is_file() and os.access(leaf / "cgroup.kill", os.W_OK),
                f"Private {name} leaf control changed")
        procs = (leaf / "cgroup.procs").read_text().split()
        require(not require_empty or not procs, f"Private {name} leaf not empty")
        result["leaves"][name] = {"procs": procs,
                                  "memory_max": _number(leaf / "memory.max"),
                                  "memory_swap_max": _number(leaf / "memory.swap.max"),
                                  "pids_max": _number(leaf / "pids.max")}
    return result
