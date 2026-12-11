"""Bounded disposable host qualification. No campaign or final unit is accepted."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import time
from tools.final_grid_v2.common import ROOT, read, sha, identity, require, utc
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_v2.resources import CgroupStudy
from tools.final_grid_v2.supervision import run

from .probe import restrict_probe, prove_oom
from tools.final_grid_v2.resources import host_snapshot

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('controls');ap.add_argument('implementation');ap.add_argument('environment_sha256');ap.add_argument('output')
    a=ap.parse_args();out=Path(a.output).resolve()
    require(out.is_relative_to(ROOT/'assessments') or out.is_relative_to(Path('/tmp')), 'Qualification output must be disposable, never a scientific namespace')
    out.mkdir(parents=True,exist_ok=False)
    controls=read(a.controls);tests=[];status='FAIL';error=None
    try:
        study=CgroupStudy(controls,qualification=True)
        create(out/'study_limits.json',study.snapshot())
        # Qualification uses small disposable allocations and does not enforce the proposed final start-memory gate.
        # The exact production controls are inspected; final start/runtime gates remain mandatory on final launch.
        for name,code,seconds,expect,mem in [
            ('normal','pass',2,'COMPLETED',None),
            ('timeout','import time;time.sleep(8)',.2,'TIMEOUT',None),
            ('local_oom','x=bytearray(128*1024**2)',2,'PROCESS_FAILED',64*1024**2),
        ]:
            group=study.unit('probe-'+name,fixture_memory=mem)
            host_before=host_snapshot(out) if name=='local_oom' else None
            if name=='local_oom':group=restrict_probe(group,study)
            r=run([sys.executable,'-c',code],out/(name+'.log'),seconds,group=group)
            passed=r['status']==expect and r['cleanup_confirmed']
            if name=='normal':passed=passed and r['resource_before']['memory.max']==str(controls['unit_memory_bytes'])
            if name=='local_oom':
                r['host_before']=host_before;r['host_after']=host_snapshot(out)
                r['oom_proof']=prove_oom(r)
                passed=passed and r['oom_proof']['passed']
            create(out/(name+'.json'),r);tests.append(dict(test=name,passed=passed,receipt_path=str(out/(name+'.json')),receipt_sha256=sha(out/(name+'.json'))))
        pidfile=out/'nested.pid'
        child=f'import os,time;open({str(pidfile)!r},"w").write(str(os.getpid()));time.sleep(8)'
        code=f'import subprocess,sys,time;subprocess.Popen([sys.executable,"-c",{child!r}],start_new_session=True);time.sleep(8)'
        r=run([sys.executable,'-c',code],out/'nested.log',.5,group=study.unit('probe-nested'))
        create(out/'nested.json',r);tests.append(dict(test='nested_setsid_cleanup',passed=r['status']=='TIMEOUT' and r['cleanup_confirmed'],receipt_path=str(out/'nested.json'),receipt_sha256=sha(out/'nested.json')))
        # A separate 64-MiB service proves systemd cleanup after its main process dies.
        service='string-isonoise-grid-death-probe-'+uuid.uuid4().hex+'.service'
        pidfile=out/'service-child.pid'
        descendant=f'import os,time;open({str(pidfile)!r},"w").write(str(os.getpid()));time.sleep(8)'
        code=f'import subprocess,sys,time,os,signal;subprocess.Popen([sys.executable,"-c",{descendant!r}],start_new_session=True);time.sleep(.3);os.kill(os.getpid(),signal.SIGKILL)'
        command=['systemd-run','--user','--wait','--collect','--unit='+service,'--property=MemoryMax=64M',
                 '--property=TasksMax=32','--property=KillMode=control-group','--property=TimeoutStopSec=2s',
                 '--property=RuntimeMaxSec=5s','--property=Restart=no',sys.executable,'-c',code]
        result=subprocess.run(command,capture_output=True,text=True,timeout=10)
        dead=False
        if pidfile.exists():
            path=Path('/proc')/pidfile.read_text()/'stat'
            dead=not path.exists() or path.read_text().rsplit(')',1)[1].split()[0]=='Z'
        create(out/'controller_death.json',dict(argv=command,returncode=result.returncode,stdout=result.stdout,stderr=result.stderr,child_dead=dead))
        tests.append(dict(test='systemd_main_death_cleanup',passed=result.returncode!=0 and dead,receipt_path=str(out/'controller_death.json'),receipt_sha256=sha(out/'controller_death.json')))
        marker=out/'detached.done'
        service='string-isonoise-grid-detached-probe-'+uuid.uuid4().hex+'.service'
        code=f'import time;from pathlib import Path;time.sleep(.2);Path({str(marker)!r}).write_text("SYNTHETIC_COMPLETE")'
        command=['systemd-run','--user','--collect','--unit='+service,'--property=Type=exec','--property=MemoryMax=64M','--property=TasksMax=32','--property=Restart=no','--property=RuntimeMaxSec=3s',sys.executable,'-c',code]
        detached=subprocess.run(command,capture_output=True,text=True,timeout=5)
        end=time.monotonic()+2
        while not marker.exists() and time.monotonic()<end:time.sleep(.02)
        create(out/'detached.json',dict(argv=command,returncode=detached.returncode,stdout=detached.stdout,stderr=detached.stderr,marker=marker.read_text() if marker.exists() else None))
        tests.append(dict(test='detached_service_completion',passed=detached.returncode==0 and marker.exists(),receipt_path=str(out/'detached.json'),receipt_sha256=sha(out/'detached.json')))
        shown=subprocess.run(['systemctl','--user','show',os.environ['FINAL_GRID_SERVICE'],'-p','Restart','-p','KillMode','-p','Delegate','-p','MemoryMax','-p','TasksMax'],capture_output=True,text=True,timeout=5)
        create(out/'service_properties.json',dict(returncode=shown.returncode,stdout=shown.stdout,stderr=shown.stderr))
        tests.append(dict(test='service_policy',passed=shown.returncode==0 and 'Restart=no' in shown.stdout and 'KillMode=control-group' in shown.stdout and 'Delegate=yes' in shown.stdout,receipt_path=str(out/'service_properties.json'),receipt_sha256=sha(out/'service_properties.json')))
        status='PASS' if tests and all(t['passed'] for t in tests) else 'FAIL'
    except BaseException as exc:
        error=type(exc).__name__+': '+str(exc)
    receipt=dict(status=status,scope='DISPOSABLE_HOST_QUALIFICATION',utc=utc(),boot_id=identity()['boot_id'],
                 implementation_sha256=sha(a.implementation),controls_sha256=sha(a.controls),environment_sha256=a.environment_sha256,
                 tests=tests,error=error,qualifier_version='qualification-only-noswap-1.0.0',final_units_executed=0,learner_fits=0)
    create(out/'qualification.json',receipt);print(json.dumps(receipt,indent=2));raise SystemExit(0 if status=='PASS' else 1)

if __name__=='__main__':main()
