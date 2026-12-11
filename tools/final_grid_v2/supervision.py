"""Bounded owned execution. Production requires a real delegated cgroup."""
import math
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from tools.expanded_v9.common import env, ROOT
from .common import identity, utc, SafetyError, require
from .evidence_store import create
from .resources import CgroupUnit, host_snapshot, check_health, compare_health

def run(command, log, timeout, *, group=None, controls=None, fixture=False, handshake=None, new_bytes_before=0, extra_output_roots=()):
    require(type(timeout) in (int, float) and math.isfinite(timeout) and timeout > 0, 'Invalid finite timeout')
    require(fixture or isinstance(group, CgroupUnit), 'Production execution requires owned cgroup')
    require(not fixture or (timeout <= 2 and not Path(log).resolve().is_relative_to(ROOT/'results')), 'Unsafe disposable scope/bound')
    start = time.monotonic()
    before = group.snapshot() if group else None
    host_before = host_snapshot(Path(log).parent) if controls else None
    last_health = start
    child = None
    usage = None
    reaped = False
    status = 'PROCESS_FAILED'
    error = None
    cleaned = False
    with Path(log).open('xb') as stream:
        gate_r, gate_w = os.pipe()
        try:
            environment = env()
            environment.update(FINAL_GRID_PARENT=str(os.getpid()), FINAL_GRID_START_FD=str(gate_r),
                               STRING_ISONOISE_V9_PARENT_PID=str(os.getpid()))
            child = subprocess.Popen([sys.executable, '-m', 'tools.final_grid_v2.gate', *command],
                                     stdout=stream, stderr=stream, start_new_session=True,
                                     pass_fds=(gate_r,), preexec_fn=group.join if group else None,
                                     cwd=ROOT, env=environment)
            os.close(gate_r)
            gate_r = None
            owner = dict(supervisor=identity(), worker=identity(child.pid), command=command,
                         cgroup=str(group.root) if group else None, started_utc=utc())
            if handshake is not None:
                create(handshake, owner)
            os.write(gate_w, b'1')
            os.close(gate_w)
            gate_w = None
            while True:
                pid, code, receipt = os.wait4(child.pid, os.WNOHANG)
                if pid:
                    child.returncode = os.waitstatus_to_exitcode(code)
                    usage = receipt
                    reaped = True
                    status = 'COMPLETED' if child.returncode == 0 else 'PROCESS_FAILED'
                    break
                now = time.monotonic()
                if now-start >= timeout:
                    status = 'TIMEOUT'
                    break
                if controls and now-last_health >= controls['health_interval_seconds']:
                    current = host_snapshot(Path(log).parent)
                    check_health(current, controls)
                    roots = {Path(log).parent.resolve(), *[Path(p).resolve() for p in extra_output_roots]}
                    size = new_bytes_before + sum(p.stat().st_size for root in roots for p in root.rglob('*') if p.is_file())
                    if size >= controls['max_new_output_bytes']:
                        raise SafetyError('New output bound exhausted')
                    local = group.snapshot()['events']['oom_kill'] - before['events']['oom_kill']
                    compare_health(host_before, current, local)
                    last_health = now
                time.sleep(min(.02, max(.001, timeout-(now-start))))
        except (KeyboardInterrupt, SystemExit) as exc:
            status = 'INTERRUPTED'
            error = type(exc).__name__
        except SafetyError as exc:
            status = 'UNSAFE_SYSTEM'
            error = str(exc)
        except BaseException as exc:
            status = 'SUPERVISOR_ERROR'
            error = type(exc).__name__ + ': ' + str(exc)
        finally:
            for fd in (gate_r, gate_w):
                if fd is not None:
                    os.close(fd)
            if child:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                end = time.monotonic() + (controls['cleanup_seconds'] if controls else 2)
                try:
                    cleaned = group.kill_and_wait(max(0, end-time.monotonic())) if group else True
                except BaseException as exc:
                    cleaned = False
                    error = 'Cleanup failed: '+type(exc).__name__+': '+str(exc)
                # Cleanup and reap share one bound, not two consecutive grace periods.
                while not reaped and time.monotonic() < end:
                    pid, code, receipt = os.wait4(child.pid, os.WNOHANG)
                    if pid:
                        child.returncode = os.waitstatus_to_exitcode(code)
                        usage = receipt
                        reaped = True
                    else:
                        time.sleep(.02)
                cleaned = cleaned and reaped
    after = group.snapshot() if group else None
    host_after = host_snapshot(Path(log).parent) if controls else None
    if controls:
        try:
            check_health(host_after, controls)
            compare_health(host_before, host_after, after['events']['oom_kill']-before['events']['oom_kill'])
        except SafetyError as exc:
            status, error = 'UNSAFE_SYSTEM', str(exc)
    if not cleaned:
        status = 'UNCLEAN_PROCESS_TREE'
    return dict(status=status, returncode=child.returncode if child else None,
                runtime_seconds=time.monotonic()-start, timeout_seconds=timeout, argv=command,
                log=str(log), cleanup_confirmed=cleaned, reap_confirmed=reaped,
                containment='DELEGATED_CGROUP_V2' if group else 'FIXTURE_PROCESS_GROUP_ONLY',
                resource_before=before, resource_after=after, host_before=host_before,
                host_after=host_after, error=error,
                resources=dict(peak_rss_kib=usage.ru_maxrss, user_cpu_seconds=usage.ru_utime,
                               system_cpu_seconds=usage.ru_stime,
                               kind='WAIT4_NOT_AGGREGATE_RAM') if usage else None)
