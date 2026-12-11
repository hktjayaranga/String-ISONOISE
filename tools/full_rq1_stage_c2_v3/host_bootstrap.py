"""Proposed V3 service-only bootstrap. Importing this module changes nothing.

The future administrator must launch it as the sole main process of the exact
delegated systemd service. It rejects a missing Stage C2 execution approval
before creating any fixture cgroup. This file has not been executed.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import controller
from .contract import (CONTROLLER, FIXTURE, OUTPUT, ROOT, SERVICE_ROOT, _mount_is_rw,
                       authorize_static, require)


def prepare_fixture(policy: dict) -> None:
    require(os.getuid() == 1000 and _mount_is_rw(), "Wrong UID or read-only cgroup mount")
    require(SERVICE_ROOT.is_dir() and not SERVICE_ROOT.is_symlink() and
            SERVICE_ROOT.stat().st_uid == os.getuid() and
            os.getxattr(SERVICE_ROOT, "user.delegate") == b"1", "Private delegated service absent")
    current = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1].lstrip("/")
    require(current == CONTROLLER and CONTROLLER.is_dir() and
            (CONTROLLER / "cgroup.procs").read_text().split() == [str(os.getpid())],
            "Controller is not alone in approved subgroup")
    require(not (SERVICE_ROOT / "cgroup.procs").read_text().strip() and
            {p.name for p in SERVICE_ROOT.iterdir() if p.is_dir()} == {"controller"} and
            not FIXTURE.exists(), "Service contains unexpected or pre-existing cgroups")
    required = {"cpu", "memory", "pids"}
    require(required.issubset(set((SERVICE_ROOT / "cgroup.controllers").read_text().split())),
            "Required delegated controllers unavailable")
    enabled = set((SERVICE_ROOT / "cgroup.subtree_control").read_text().split())
    if not required.issubset(enabled):
        (SERVICE_ROOT / "cgroup.subtree_control").write_text("+cpu +memory +pids")
    require(required.issubset(set((SERVICE_ROOT / "cgroup.subtree_control").read_text().split())),
            "Required delegated controllers not activated")
    FIXTURE.mkdir(mode=0o700, exist_ok=False)
    FIXTURE.chmod(0o700)
    require(FIXTURE.stat().st_uid == os.getuid() and not (FIXTURE.stat().st_mode & 0o077),
            "Fixture ownership or mode is unsafe")
    (FIXTURE / "memory.max").write_text(str(policy["aggregate_memory_bytes"]))
    (FIXTURE / "pids.max").write_text(str(policy["aggregate_max_pids"]))
    require({"memory", "pids"}.issubset(set((FIXTURE / "cgroup.controllers").read_text().split())),
            "Nested memory or pids control unavailable")
    (FIXTURE / "cgroup.subtree_control").write_text("+memory +pids")
    require((FIXTURE / "memory.max").read_text().strip() == str(policy["aggregate_memory_bytes"]) and
            (FIXTURE / "pids.max").read_text().strip() == str(policy["aggregate_max_pids"]) and
            {"memory", "pids"}.issubset(set((FIXTURE / "cgroup.subtree_control").read_text().split())) and
            (FIXTURE / "cgroup.kill").is_file() and os.access(FIXTURE / "cgroup.kill", os.W_OK) and
            not (FIXTURE / "cgroup.procs").read_text().strip(), "Fixture controls or readbacks failed")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "run"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        _, _, policy = authorize_static(args.manifest, args.authorization)
        prepare_fixture(policy)
        common = ["--manifest", str(args.manifest), "--authorization", str(args.authorization)]
        precheck = controller.main(["check", *common])
        if precheck != 0 or args.action == "check":
            return precheck
        result = controller.main(["run", *common])
        if OUTPUT.is_dir():
            independent = subprocess.run(
                [sys.executable, "-m", "tools.full_rq1_stage_c2_v3.verifier",
                 "--attempt", str(OUTPUT), *common], cwd=ROOT, check=False,
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"})
            print(json.dumps({"status": "INDEPENDENT_VERIFIER_FINISHED",
                              "exit_code": independent.returncode,
                              "stdout": independent.stdout, "stderr": independent.stderr}))
            return 0 if result == 0 and independent.returncode == 0 else 2
        return 2
    except Exception as exc:
        print(json.dumps({"status": "HOST_BOOTSTRAP_FAIL_CLOSED", "error_type": type(exc).__name__,
                          "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
