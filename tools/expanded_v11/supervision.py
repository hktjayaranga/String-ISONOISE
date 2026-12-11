"""Finite process-group execution with wait4 resource receipts, including timeout.

Resource figures are OS per-child/descendant maxima, NOT an aggregate cgroup cap.
"""
import math
import os
from pathlib import Path
import signal
import subprocess
import time
from tools.expanded_v9.common import env,ROOT


def run(command,log,timeout):
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<=0:
        raise ValueError('Finite positive wall-time limit required')
    start=time.monotonic();child=None;usage=None;status='PROCESS_FAILED';reaped=False
    with Path(log).open('xb') as stream:
        try:
            environment=env();environment['STRING_ISONOISE_V9_PARENT_PID']=str(os.getpid())
            child=subprocess.Popen(command,stdout=stream,stderr=stream,start_new_session=True,env=environment,cwd=ROOT)
            while True:
                pid,code,receipt=os.wait4(child.pid,os.WNOHANG)
                if pid:
                    child.returncode=os.waitstatus_to_exitcode(code);usage=receipt;reaped=True
                    status='COMPLETED' if child.returncode==0 else 'PROCESS_FAILED';break
                remaining=timeout-(time.monotonic()-start)
                if remaining<=0:status='TIMEOUT';break
                time.sleep(min(.02,remaining))
        except KeyboardInterrupt:status='INTERRUPTED'
        except OSError as exc:stream.write(str(exc).encode())
        finally:
            if child:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                if not reaped:
                    _,code,usage=os.wait4(child.pid,0)
                    child.returncode=os.waitstatus_to_exitcode(code)
    return dict(status=status,returncode=child.returncode if child else None,
        runtime_seconds=time.monotonic()-start,timeout_seconds=timeout,argv=command,log=str(log),
        resources=dict(peak_rss_kib=usage.ru_maxrss,user_cpu_seconds=usage.ru_utime,
                       system_cpu_seconds=usage.ru_stime,kind='WAIT4_PER_CHILD_DESCENDANT_MAX_NOT_AGGREGATE_CAP') if usage else None)
