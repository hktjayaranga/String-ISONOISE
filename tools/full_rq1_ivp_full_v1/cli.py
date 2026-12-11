"""Read-only release inspection, approval, same-service execution and verification."""
import argparse,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from .profile import MANIFEST,AUTH,bindings,authorize


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['inspect','check','host-check','run','resume','verify','analyze'])
    p.add_argument('--manifest',type=Path,default=MANIFEST);p.add_argument('--authorization',type=Path,default=AUTH)
    p.add_argument('--phase',choices=['FULL'],default='FULL');p.add_argument('--readiness',type=Path)
    p.add_argument('--resume-authorization',type=Path)
    a=p.parse_args(argv)
    try:
        if a.command=='inspect':
            bindings();result={'status':'STATIC_FULL_RELEASE_BINDINGS_PASS','intended_learning_jobs':120,'proposed_reuse':4,'new_learning_jobs':116,'execution_authorized':False}
        elif a.command=='check':
            m,auth,policy=authorize(a.manifest,a.authorization,'FULL',resume=a.resume_authorization is not None)
            if a.resume_authorization:
                from tools.full_rq1_campaign_v3.runner import validate_resume
                validate_resume(dict(m,_manifest_sha256=sha(a.manifest)),auth,load(a.resume_authorization))
            result={'status':'STATIC_AUTHORIZATION_PASS','phase':'FULL','permitted_grid_jobs':120,'session_job_limit':auth['session_job_limit']}
        elif a.command in ('verify','analyze'):
            from .verification import verify
            result=verify()
            if a.command=='analyze':
                from .analysis import analyze
                result=analyze(result)
        elif a.command=='host-check':
            from .control import host_check
            result=host_check(a.manifest,a.authorization,a.phase,a.resume_authorization)
        else:
            require(a.readiness is not None,'Fresh same-service readiness required')
            require((a.command=='resume')==(a.resume_authorization is not None),'Explicit resume mode required')
            from .control import execute
            result=execute(a.manifest,a.authorization,a.phase,a.readiness,a.resume_authorization)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__}));return 2

if __name__=='__main__':raise SystemExit(main())
