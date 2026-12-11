"""Only synthetic child behaviors; never imports or executes benchmark sources."""

from __future__ import annotations

import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    mode = sys.argv[1]
    if mode == "normal":
        print(json.dumps({"pid": os.getpid(), "mode": mode, "status": "SYNTHETIC_OK",
                          "as": resource.getrlimit(resource.RLIMIT_AS),
                          "cpu": resource.getrlimit(resource.RLIMIT_CPU),
                          "file": resource.getrlimit(resource.RLIMIT_FSIZE)}))
    elif mode in ("wall", "compiler_wall", "whole_deadline"):
        time.sleep(60)
    elif mode == "cpu":
        while True:
            pass
    elif mode == "address_space":
        print(json.dumps({"as": resource.getrlimit(resource.RLIMIT_AS), "cpu": resource.getrlimit(resource.RLIMIT_CPU)}))
        bytearray(256 * 1024 * 1024)
    elif mode == "memory":
        blocks = []
        while True:
            blocks.append(bytearray(8 * 1024 * 1024))
    elif mode == "pids":
        children = []
        try:
            while True:
                children.append(subprocess.Popen([sys.executable, "-c", "import time;time.sleep(60)"],
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        except OSError as exc:
            print(json.dumps({"pid_limit_error": str(exc), "children_started": len(children)}), flush=True)
        time.sleep(60)
    elif mode == "tree":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        child = subprocess.Popen([sys.executable, "-c", "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(60)"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(json.dumps({"parent_pid": os.getpid(), "child_pid": child.pid}), flush=True)
        time.sleep(60)
    elif mode == "output":
        chunk = b"x" * (1 << 20)
        for _ in range(5):
            os.write(1, chunk)
    elif mode == "file":
        target = Path(sys.argv[2])
        with target.open("xb") as out:
            for _ in range(3):
                out.write(b"x" * (1 << 20))
    else:
        raise ValueError(f"Unrecognized synthetic probe: {mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
