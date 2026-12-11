"""The authorized dedicated Python MainPID checks the host, then runs one session."""
import argparse,os,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.host_session import controller_limit
from .profile import AUTH,authorize


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--authorization',type=Path,default=AUTH)
    p.add_argument('--mode',choices=['host-only','check-and-run','check-and-resume'],required=True)
    p.add_argument('--resume-authorization',type=Path)
    a=p.parse_args()
    try:
        require((a.mode=='check-and-resume')==(a.resume_authorization is not None),
                'Explicit checkpoint-bound resume mode required')
        m,auth,policy=authorize(a.authorization,resume_path=a.resume_authorization)
        expected=dict(policy['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C')
        require(all(os.environ.get(k)==v for k,v in expected.items()),'Controlled host environment changed')
        controller_limit(policy)
        from .control import host_check,execute
        result=host_check(a.authorization,a.resume_authorization)
        if a.mode=='host-only':print(json.dumps(result,sort_keys=True));return 0
        receipt=Path(m['host_readiness_root'])/(auth['session_id']+'.json')
        result=execute(a.authorization,receipt,a.resume_authorization)
        print(json.dumps(result,sort_keys=True))
        return 0 if result['status']=='SESSION_FINISHED' and result['failure'] is None else 2
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__},sort_keys=True));return 2

if __name__=='__main__':raise SystemExit(main())
