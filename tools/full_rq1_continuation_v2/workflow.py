"""One guarded private Ubuntu launch; a consumed reservation is never retried."""
import argparse,subprocess,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from .profile import AUTH,MANIFEST,RELEASE,authorize


def command(m,a,p,auth_path,resume_path=None):
    cmd=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
         '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids',
         '--property=DelegateSubgroup=controller','--property=KillMode=control-group','--property=SendSIGKILL=yes',
         '--property=TimeoutStopSec=2s','--property=RuntimeMaxSec='+str(a['session_wall_seconds'])+'s',
         '--property=NoNewPrivileges=yes','--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():
        cmd+=['--setenv='+k+'='+v]
    cmd += [m['python_path'],'-B','-m','tools.full_rq1_continuation_v2.host_session',
            '--authorization',str(auth_path),'--mode','check-and-resume' if resume_path else 'check-and-run']
    if resume_path:cmd+=['--resume-authorization',str(resume_path)]
    return cmd


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--authorization',type=Path,default=AUTH);p.add_argument('--resume-authorization',type=Path)
    a=p.parse_args()
    try:
        m,auth,policy=authorize(a.authorization,resume_path=a.resume_authorization)
        receipt=ROOT/'data'/(auth['session_id']+'-launch.json')
        readiness=Path(m['host_readiness_root'])/(auth['session_id']+'.json')
        for target in (receipt,receipt.with_suffix('.reserved.json'),readiness,
                       receipt.with_suffix('.verification.json'),receipt.with_suffix('.analysis.json')):
            require(not target.exists() and not target.is_symlink(),'Create-only launch/readiness/evidence consumed')
        state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],
                              '--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
        require(state.returncode==0 and state.stdout.strip()=='not-found',
                'Dedicated service exists or availability unknown; do not stop/reuse it')
        hashes={'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(a.authorization),
                'release_sha256':sha(RELEASE),'resume_sha256':sha(a.resume_authorization) if a.resume_authorization else None}
        new_json(receipt.with_suffix('.reserved.json'),dict(hashes,no_retry=True))
        cmd=command(m,auth,policy,a.authorization,a.resume_authorization)
        proc=subprocess.run(cmd,cwd=ROOT)
        new_json(receipt,dict(hashes,command=cmd,exit_code=proc.returncode))
        from .verification import verify
        result=verify();new_json(receipt.with_suffix('.verification.json'),result)
        from .analysis import analyze
        new_json(receipt.with_suffix('.analysis.json'),analyze(result))
        print(json.dumps(result,sort_keys=True))
        return 0 if proc.returncode==0 and result['all_80_new_runs_verified'] else 2
    except Exception as exc:
        print(json.dumps({'status':'STOPPED_NO_RETRY','reason':str(exc),'type':type(exc).__name__},sort_keys=True));return 2

if __name__=='__main__':raise SystemExit(main())
