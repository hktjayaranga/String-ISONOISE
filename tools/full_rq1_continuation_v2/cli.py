"""Static release/approval checks and read-only independent evidence tools."""
import argparse,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from .profile import AUTH,MANIFEST,bindings,authorize


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['inspect','check','host-check','run','resume','verify','analyze'])
    p.add_argument('--authorization',type=Path,default=AUTH)
    p.add_argument('--readiness',type=Path);p.add_argument('--resume-authorization',type=Path)
    a=p.parse_args(argv)
    try:
        if a.command=='inspect':
            m,_,_=bindings()
            result={'status':'CONTINUATION_READY_FOR_RESEARCHER_APPROVAL','new_learning_jobs':80,
                    'metadata_only_import_jobs':1,'consumed_learning_jobs_preserved':40,'execution_authorized':False}
        elif a.command=='check':
            m,authority,_=authorize(a.authorization,resume_path=a.resume_authorization)
            result={'status':'STATIC_AUTHORIZATION_PASS','phase':'FULL','authorized_learning_jobs':80,
                    'session_job_limit':authority['session_job_limit'],'binding_failures':[]}
        elif a.command in ('verify','analyze'):
            from .verification import verify
            result=verify()
            if a.command=='analyze':
                from .analysis import analyze
                result=analyze(result)
        elif a.command=='host-check':
            from .control import host_check
            result=host_check(a.authorization,a.resume_authorization)
        else:
            require(a.readiness is not None and (a.command=='resume')==(a.resume_authorization is not None),
                    'Fresh readiness and exact continuation/resume mode required')
            from .control import execute
            result=execute(a.authorization,a.readiness,a.resume_authorization)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__},sort_keys=True));return 2

if __name__=='__main__':raise SystemExit(main())
