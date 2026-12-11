"""Approved stage0 only: synthetic OS primitives; no learner, dataset or subject."""
import json,os,signal,sys,tempfile,time
from pathlib import Path
from tools.expanded_v11.supervision import run
from tools.expanded_v9.common import create,environment_snapshot

def main(destination):
    rows=[]
    with tempfile.TemporaryDirectory(prefix='sison-kernel-qualification-') as tmp:
        root=Path(tmp)
        for name,code,timeout,expected in [
            ('normal_exit','raise SystemExit(0)',3,'COMPLETED'),
            ('nonzero_exit','raise SystemExit(7)',3,'PROCESS_FAILED'),
            ('wall_timeout','import time; time.sleep(10)',.2,'TIMEOUT'),
            ('resource_limits','import resource; resource.setrlimit(resource.RLIMIT_AS,(1610612736,1610612736)); resource.setrlimit(resource.RLIMIT_NPROC,(4096,4096)); resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864)); assert resource.getrlimit(resource.RLIMIT_AS)==(1610612736,1610612736); assert resource.getrlimit(resource.RLIMIT_NPROC)==(4096,4096); assert resource.getrlimit(resource.RLIMIT_FSIZE)==(67108864,67108864)',3,'COMPLETED')]:
            r=run([sys.executable,'-c',code],root/(name+'.log'),timeout)
            assert r['status']==expected and r['resources'] is not None,(name,r)
            rows.append(dict(test=name,passed=True,receipt=r,log_text=(root/(name+'.log')).read_text()))
        pidfile=root/'grandchild.pid'
        code="import subprocess,time,pathlib,sys; p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(20)']); pathlib.Path(sys.argv[1]).write_text(str(p.pid)); time.sleep(20)"
        r=run([sys.executable,'-c',code,str(pidfile)],root/'process_group.log',.5)
        assert r['status']=='TIMEOUT';pid=int(pidfile.read_text());alive=True
        for _ in range(30):
            status=Path(f'/proc/{pid}/stat')
            if not status.exists() or status.read_text().split()[2]=='Z':alive=False;break
            time.sleep(.02)
        assert not alive,'Grandchild still running after process-group cleanup'
        rows.append(dict(test='process_group_descendant_cleanup',passed=True,receipt=r,grandchild_not_running=True))
    create(Path(destination),dict(status='PASS',scope='SYNTHETIC_OS_ONLY',environment=environment_snapshot(),tests=rows,scientific_equivalence_proved=False,subjects_or_fits_executed=False))
if __name__=='__main__':main(sys.argv[1])
