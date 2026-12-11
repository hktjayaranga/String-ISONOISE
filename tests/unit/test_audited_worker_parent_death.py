"""Linux-only synthetic checks of the audited C worker's supervisor guard."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment import audited_unit, runner


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux parent-death signal")

WORKER = """
import os, pathlib, sys, time
root, phase = pathlib.Path(sys.argv[1]), sys.argv[2]
if phase == 'before':
    (root / 'before_guard').write_text('ready')
    while not (root / 'release').exists():
        time.sleep(.01)
from string_isonoise.experiment.audited_unit import worker_supervisor
worker_supervisor()
(root / 'guarded').write_text('ready')
if phase == 'normal_failure':
    sys.exit(7)
if phase != 'normal':
    time.sleep(20)
"""

SUPERVISOR = """
import os, pathlib, subprocess, sys, time
root, phase, worker = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
env = dict(os.environ, STRING_ISONOISE_UNIT_SUPERVISOR_PID=str(os.getpid()))
child = subprocess.Popen([sys.executable, '-c', worker, str(root), phase],
                         env=env, start_new_session=True)
(root / 'worker.pid').write_text(str(child.pid))
if phase in ('normal', 'normal_failure'):
    sys.exit(child.wait())
if phase == 'exit_after_guard':
    while not (root / 'guarded').exists():
        time.sleep(.01)
    sys.exit(0)
time.sleep(20)
"""


def wait_until(predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.01)
    pytest.fail("synthetic process did not reach its expected state")


def running(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().split()[2] not in {"Z", "X"}
    except FileNotFoundError:
        return False


def start(tmp_path, phase):
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[2] / "src"))
    supervisor = subprocess.Popen(
        [sys.executable, "-c", SUPERVISOR, str(tmp_path), phase, WORKER], env=env,
        start_new_session=True,
    )
    wait_until(lambda: (tmp_path / "worker.pid").exists())
    return supervisor, int((tmp_path / "worker.pid").read_text())


def cleanup(supervisor, worker_pid):
    if supervisor.poll() is None:
        os.kill(supervisor.pid, signal.SIGKILL)
    supervisor.wait(timeout=5)
    if running(worker_pid):
        os.killpg(worker_pid, signal.SIGKILL)


def test_c_worker_guard_allows_normal_supervisor(tmp_path):
    supervisor, worker_pid = start(tmp_path, "normal")
    try:
        assert supervisor.wait(timeout=5) == 0
        assert (tmp_path / "guarded").is_file()
        wait_until(lambda: not running(worker_pid))
    finally:
        cleanup(supervisor, worker_pid)


def test_c_worker_guard_preserves_unsuccessful_exit(tmp_path):
    supervisor, worker_pid = start(tmp_path, "normal_failure")
    try:
        assert supervisor.wait(timeout=5) == 7
        assert (tmp_path / "guarded").is_file()
        wait_until(lambda: not running(worker_pid))
    finally:
        cleanup(supervisor, worker_pid)


def test_c_worker_dies_when_supervisor_exits_normally(tmp_path):
    supervisor, worker_pid = start(tmp_path, "exit_after_guard")
    try:
        assert supervisor.wait(timeout=5) == 0
        wait_until(lambda: not running(worker_pid))
    finally:
        cleanup(supervisor, worker_pid)


@pytest.mark.parametrize("termination", [signal.SIGTERM, signal.SIGKILL])
def test_c_worker_dies_with_supervisor_after_guard(tmp_path, termination):
    supervisor, worker_pid = start(tmp_path, "after")
    try:
        wait_until(lambda: (tmp_path / "guarded").exists())
        os.kill(supervisor.pid, termination)
        supervisor.wait(timeout=5)
        wait_until(lambda: not running(worker_pid))
    finally:
        cleanup(supervisor, worker_pid)


def test_c_worker_rejects_parent_lost_before_guard(tmp_path):
    supervisor, worker_pid = start(tmp_path, "before")
    try:
        wait_until(lambda: (tmp_path / "before_guard").exists())
        os.kill(supervisor.pid, signal.SIGKILL)
        supervisor.wait(timeout=5)
        (tmp_path / "release").write_text("go")
        wait_until(lambda: not running(worker_pid))
        assert not (tmp_path / "guarded").exists()
    finally:
        cleanup(supervisor, worker_pid)


def test_audited_c_unit_checks_supervisor_before_loading_evidence(monkeypatch):
    monkeypatch.setattr(runner, "unit_oracle_timeout", lambda _: 2)
    monkeypatch.setattr(audited_unit, "worker_supervisor", lambda: (_ for _ in ()).throw(
        ConfigurationError("synthetic supervisor missing")))
    monkeypatch.setattr(runner, "load_unit", lambda *_args, **_kwargs: pytest.fail(
        "evidence loaded before supervisor guard"))
    with pytest.raises(ConfigurationError, match="synthetic supervisor missing"):
        runner.execute_unit({"audited_unit": True})
