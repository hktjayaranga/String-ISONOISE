"""Private systemd service checks and fixture setup; no workload probes."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from . import contract as c


def _mount_rw() -> bool:
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        if len(fields) > 9 and fields[4] == "/sys/fs/cgroup" and " - cgroup2 " in line:
            return "rw" in fields[5].split(",")
    return False


def _number(path: Path) -> int:
    value = path.read_text().strip()
    c.require(value.isdecimal(), f"Invalid or unbounded cgroup control: {path}")
    return int(value)


def _self_group() -> Path:
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    c.require(len(rows) == 1 and rows[0].startswith("0::/"), "Unexpected cgroup membership")
    return Path("/sys/fs/cgroup") / rows[0][4:].lstrip("/")


def _systemd_identity() -> dict[str, str]:
    result = subprocess.run(
        ["/usr/bin/systemctl", "show", c.SERVICE_UNIT,
         "--property=ControlGroup,Delegate,DelegateSubgroup,User,MainPID", "--no-pager"],
        capture_output=True, text=True, timeout=5, check=False)
    c.require(result.returncode == 0, "Cannot read exact systemd service identity")
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    c.require(fields.get("ControlGroup") == c.CONTROL_GROUP and
              fields.get("Delegate") == "yes" and
              fields.get("DelegateSubgroup") == "controller" and
              fields.get("User") == "thilina-jayaranga" and
              fields.get("MainPID") == str(os.getpid()),
              "Systemd service identity or delegation differs")
    return fields


def _service_preconditions(manifest: dict) -> None:
    uid = manifest["service_uid"]
    c.require(os.getuid() == uid and _mount_rw(), "Wrong UID or read-only cgroup mount")
    _systemd_identity()
    c.require(c.CGROUP_ROOT.is_dir() and not c.CGROUP_ROOT.is_symlink() and
              c.CGROUP_ROOT.stat().st_uid == uid and
              os.getxattr(c.CGROUP_ROOT, "user.delegate") == b"1",
              "Expected private delegated service absent")
    c.require(_self_group() == c.CONTROLLER and c.CONTROLLER.is_dir() and
              not c.CONTROLLER.is_symlink() and
              (c.CONTROLLER / "cgroup.procs").read_text().split() == [str(os.getpid())],
              "Controller is not alone in dedicated subgroup")
    c.require(not (c.CGROUP_ROOT / "cgroup.procs").read_text().strip() and
              {p.name for p in c.CGROUP_ROOT.iterdir() if p.is_dir()} == {"controller"} and
              not c.FIXTURE.exists(), "Service contains unrelated or old fixture processes")
    required = {"cpu", "memory", "pids"}
    c.require(required.issubset(set((c.CGROUP_ROOT / "cgroup.controllers").read_text().split())),
              "Required controllers are not delegated")


def prepare_fixture(manifest: dict, policy: dict) -> dict:
    """Only the dedicated service may create its own new, empty call leaf."""
    _service_preconditions(manifest)
    required = {"cpu", "memory", "pids"}
    enabled = set((c.CGROUP_ROOT / "cgroup.subtree_control").read_text().split())
    if not required.issubset(enabled):
        (c.CGROUP_ROOT / "cgroup.subtree_control").write_text("+cpu +memory +pids")
    c.require(required.issubset(set((c.CGROUP_ROOT / "cgroup.subtree_control").read_text().split())),
              "Required subtree controls not activated")
    c.FIXTURE.mkdir(mode=0o700, exist_ok=False)
    c.FIXTURE.chmod(0o700)
    c.require(c.FIXTURE.stat().st_uid == manifest["service_uid"] and
              not (c.FIXTURE.stat().st_mode & 0o077), "Fixture ownership or mode unsafe")
    (c.FIXTURE / "memory.max").write_text(str(policy["aggregate_memory_bytes"]))
    (c.FIXTURE / "pids.max").write_text(str(policy["max_pids"]))
    c.require(manifest.get("fixture_swap_max_bytes") == 0 and
              (c.FIXTURE / "memory.swap.max").is_file() and
              os.access(c.FIXTURE / "memory.swap.max", os.W_OK),
              "Private fixture swap control unavailable")
    (c.FIXTURE / "memory.swap.max").write_text("0")
    # The V4 child moves directly into fixture. Enabling domain controllers
    # inside that leaf would violate cgroup v2's no-internal-process rule.
    c.require(not (c.FIXTURE / "cgroup.subtree_control").read_text().strip(),
              "Direct-call fixture unexpectedly has nested controllers")
    return readback(manifest, policy, require_empty=True)


def readback(manifest: dict, policy: dict, *, require_empty: bool) -> dict:
    systemd = _systemd_identity()
    c.require(_mount_rw() and os.getuid() == manifest["service_uid"] and
              _self_group() == c.CONTROLLER and c.FIXTURE.is_dir() and
              not c.FIXTURE.is_symlink(), "Private service context changed")
    c.require((c.CONTROLLER / "cgroup.procs").read_text().split() == [str(os.getpid())] and
              not (c.CGROUP_ROOT / "cgroup.procs").read_text().strip() and
              {p.name for p in c.CGROUP_ROOT.iterdir() if p.is_dir()} == {"controller", "fixture"},
              "Unrelated process or cgroup entered dedicated service")
    procs = (c.FIXTURE / "cgroup.procs").read_text().split()
    c.require(not require_empty or not procs, "Fixture process cleanup incomplete")
    c.require(not any(p.is_dir() for p in c.FIXTURE.iterdir()), "Unexpected nested fixture cgroup")
    c.require(_number(c.FIXTURE / "memory.max") == policy["aggregate_memory_bytes"] and
              _number(c.FIXTURE / "pids.max") == policy["max_pids"] and
              _number(c.FIXTURE / "memory.swap.max") == manifest["fixture_swap_max_bytes"] and
              (c.FIXTURE / "cgroup.kill").is_file() and
              all(os.access(c.FIXTURE / name, os.W_OK) for name in
                  ("cgroup.procs", "cgroup.kill", "memory.max", "pids.max", "memory.swap.max")),
              "Fixture controls missing or readbacks changed")
    c.require({"cpu", "memory", "pids"}.issubset(
              set((c.CGROUP_ROOT / "cgroup.subtree_control").read_text().split())),
              "Private service controller activation changed")
    return {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "service_unit": c.SERVICE_UNIT, "control_group": c.CONTROL_GROUP,
        "controller_cgroup": str(c.CONTROLLER), "fixture_cgroup": str(c.FIXTURE),
        "controller_pid": os.getpid(), "uid": os.getuid(),
        "systemd_identity": systemd,
        "delegated_controllers": (c.CGROUP_ROOT / "cgroup.controllers").read_text().split(),
        "enabled_controllers": (c.CGROUP_ROOT / "cgroup.subtree_control").read_text().split(),
        "fixture_procs": procs, "fixture_memory_max": _number(c.FIXTURE / "memory.max"),
        "fixture_pids_max": _number(c.FIXTURE / "pids.max"),
        "fixture_memory_swap_max": (c.FIXTURE / "memory.swap.max").read_text().strip(),
        "fixture_memory_current": (c.FIXTURE / "memory.current").read_text().strip(),
        "fixture_pids_current": (c.FIXTURE / "pids.current").read_text().strip(),
        "fixture_memory_events": (c.FIXTURE / "memory.events").read_text(),
        "fixture_pids_events": (c.FIXTURE / "pids.events").read_text(),
        "fixture_cpu_stat": (c.FIXTURE / "cpu.stat").read_text(),
        "fixture_cpu_max": (c.FIXTURE / "cpu.max").read_text().strip(),
        "fixture_kill_writable": os.access(c.FIXTURE / "cgroup.kill", os.W_OK),
        "unrelated_service_processes": 0,
    }
