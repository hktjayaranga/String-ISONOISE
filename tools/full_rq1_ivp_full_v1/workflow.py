"""One guarded FULL launch; interrupted work needs a new exact authorization."""
import argparse,subprocess,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from .profile import authorize,MANIFEST,AUTH,A,RELEASE


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization',type=Path,default=AUTH)
    parser.add_argument('--resume-authorization',type=Path)
    a=parser.parse_args()
    try:
        m,auth,p=authorize(MANIFEST,a.authorization,'FULL',resume=a.resume_authorization is not None)
        if a.resume_authorization:
            from tools.full_rq1_campaign_v3.runner import validate_resume
            validate_resume(dict(m,_manifest_sha256=sha(MANIFEST)),auth,load(a.resume_authorization))
        receipt=ROOT/'data'/(auth['session_id']+'-launch.json')
        readiness=Path(m['host_readiness_root'])/(auth['session_id']+'.json')
        require(not receipt.exists() and not receipt.is_symlink() and
                not receipt.with_suffix('.reserved.json').exists() and not receipt.with_suffix('.reserved.json').is_symlink() and
                not readiness.exists() and not readiness.is_symlink(),'Launch or readiness consumed; no retry')
        state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
        require(state.returncode==0 and state.stdout.strip()=='not-found','Service exists or availability unknown; do not stop/reuse it')
        new_json(receipt.with_suffix('.reserved.json'),{'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(a.authorization),'full_release_sha256':sha(RELEASE),'no_retry':True})
        cmd=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
             '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids',
             '--property=DelegateSubgroup=controller','--property=KillMode=control-group','--property=SendSIGKILL=yes',
             '--property=TimeoutStopSec=2s','--property=RuntimeMaxSec='+str(auth['session_wall_seconds'])+'s','--property=NoNewPrivileges=yes',
             '--working-directory='+str(ROOT)]
        for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():cmd+=['--setenv='+k+'='+v]
        cmd += [m['python_path'],'-B','-m','tools.full_rq1_ivp_full_v1.host_session','--kind','campaign',
                '--mode','check-and-resume' if a.resume_authorization else 'check-and-run',
                '--manifest',str(MANIFEST),'--authorization',str(a.authorization),'--phase','FULL']
        if a.resume_authorization:cmd+=['--resume-authorization',str(a.resume_authorization)]
        proc=subprocess.run(cmd,cwd=ROOT)
        new_json(receipt,{'command':cmd,'exit_code':proc.returncode,'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(a.authorization)})
        from .verification import verify
        result=verify();new_json(receipt.with_suffix('.verification.json'),result)
        from .analysis import analyze
        new_json(receipt.with_suffix('.analysis.json'),analyze(result))
        print(json.dumps(result,sort_keys=True))
        return 0 if proc.returncode==0 and result['complete'] else 2
    except Exception as exc:
        print(json.dumps({'status':'STOPPED_NO_RETRY','reason':str(exc)}));return 2

if __name__=='__main__':raise SystemExit(main())
