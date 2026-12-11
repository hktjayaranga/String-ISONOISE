"""Contained worker/evaluator with bounded evidence, disk and wall monitoring."""
from __future__ import annotations
import os
import subprocess
import time
from pathlib import Path
import shutil
from tools.full_rq1_validation_v4.execution import _enter_limits, _stop_tree
from tools.full_rq1_validation_v4.contract import verify_cgroup
from .common import require, sha


def run_process(argv,cwd,output,resources,wall,soft,hard,evidence_root,policy,*,on_poll=None):
    verify_cgroup(resources); output=Path(output);output.mkdir(exist_ok=False)
    started=time.monotonic();proc=None;stop=None
    stdout,stderr=output/'stdout.bin',output/'stderr.bin'
    with stdout.open('xb') as out,stderr.open('xb') as err:
        try:
            proc=subprocess.Popen(argv,cwd=cwd,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                                  start_new_session=True,close_fds=True,
                                  preexec_fn=lambda:_enter_limits(resources,soft,hard),
                                  env={'PATH':'/usr/bin:/bin','PYTHONHASHSEED':'0','PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C',
                                       'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'})
            while proc.poll() is None:
                if time.monotonic()-started>=wall: stop='TIMEOUT';break
                if shutil.disk_usage(evidence_root).free<policy['minimum_free_disk_bytes']:stop='DISK_RESERVE';break
                size=sum(p.stat().st_size for p in Path(evidence_root).rglob('*') if p.is_file())
                if size>policy['maximum_run_evidence_bytes']:stop='EVIDENCE_CAP';break
                if on_poll is not None:
                    on_poll(max(0,wall-(time.monotonic()-started)))
                    if time.monotonic()-started>=wall:stop='TIMEOUT';break
                try:proc.wait(timeout=0.1)
                except subprocess.TimeoutExpired:pass
        finally:
            if proc is not None:_stop_tree(proc,resources)
    verify_cgroup(resources)
    return {'argv':argv,'returncode':proc.returncode,'timed_out':stop=='TIMEOUT','resource_stop':stop,
            'output_cap_hit':max(stdout.stat().st_size,stderr.stat().st_size)>=resources['output_cap_bytes'],
            'elapsed_seconds':time.monotonic()-started,'wall_limit_seconds':wall,
            'cgroup_path':resources['cgroup_path'],'stdout_path':str(stdout),'stdout_sha256':sha(stdout),
            'stderr_path':str(stderr),'stderr_sha256':sha(stderr)}
