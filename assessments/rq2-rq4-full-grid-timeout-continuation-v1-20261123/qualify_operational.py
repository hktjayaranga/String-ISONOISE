"""Future approval-gated synthetic-only qualification of added cleanup barrier.
No subject, data, learner or scientific controller is invoked.
"""
import json,os,signal,subprocess,sys
from pathlib import Path
from operational_safety import enable_subreaper,cleanup_barrier

def run():
    enable_subreaper();tests=[]
    for duration,expected,barrier in [(.1,True,3),(10,False,.05)]:
        # Only a synthetic sleeping grandchild; no source/evidence inputs.
        code='import subprocess,sys; p=subprocess.Popen([sys.executable,"-c","import time; time.sleep('+str(duration)+')"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); print(p.pid,flush=True)'
        p=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,timeout=15)
        assert p.returncode==0;pid=int(p.stdout);r=cleanup_barrier(barrier)
        assert r['clear'] is expected
        if not expected:
            assert r['remaining_child_pids']==[pid]
            os.kill(pid,signal.SIGKILL);assert cleanup_barrier(3)['clear']
        tests.append({'synthetic_sleep_seconds':duration,'expected_clear':expected,'receipt':r,'passed':True})
    return {'status':'PASS','scope':'SYNTHETIC_ORPHAN_ADOPTION_AND_FAIL_CLOSED_BARRIER_ONLY','tests':tests,'scientific_subjects_or_fits':False}
if __name__=='__main__':
    r=run()
    with Path(sys.argv[1]).open('x') as f:json.dump(r,f,indent=2)
