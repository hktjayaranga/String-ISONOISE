"""One Ubuntu launch: static gates, private MainPID session, independent verification."""
import subprocess,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from .profile import authorize,MANIFEST,AUTH,A


def main():
    try:
        m,a,p=authorize();receipt=ROOT/'data/full-rq1-ivp256-pilot-launch-001.json'
        require(not receipt.exists() and not receipt.is_symlink() and
                not receipt.with_suffix('.reserved.json').exists(),'Launch already consumed; no retry')
        state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
        require(state.stdout.strip()=='not-found','Service exists or availability unknown; do not reuse/stop it')
        new_json(receipt.with_suffix('.reserved.json'),{'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH),'no_retry':True})
        cmd=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
             '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids',
             '--property=DelegateSubgroup=controller','--property=KillMode=control-group','--property=SendSIGKILL=yes',
             '--property=TimeoutStopSec=2s','--property=RuntimeMaxSec=18000s','--property=NoNewPrivileges=yes',
             '--working-directory='+str(ROOT)]
        for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():cmd+=['--setenv='+k+'='+v]
        cmd += [m['python_path'],'-B','-m','tools.full_rq1_ivp_case_study_v1.host_session','--kind','campaign',
                '--mode','check-and-run','--manifest',str(MANIFEST),'--authorization',str(AUTH),'--phase','PILOT']
        proc=subprocess.run(cmd,cwd=ROOT)
        new_json(receipt,{'command':cmd,'exit_code':proc.returncode,'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH)})
        require(proc.returncode==0,'Host execution failed; preserve evidence, no retry')
        from .verification import verify
        result=verify();new_json(A/'PILOT_VERIFICATION_RECEIPT.json',result)
        print(json.dumps(result,sort_keys=True))
        return 0 if result['technical_GO_candidate'] else 2
    except Exception as exc:
        print(json.dumps({'status':'STOPPED_NO_RETRY','reason':str(exc)}));return 2

if __name__=='__main__':raise SystemExit(main())
