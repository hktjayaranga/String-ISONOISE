"""Static approval, guarded host/run and independent read-only verification only."""
import argparse,json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import require
from .profile import authorize,MANIFEST,AUTH,bindings


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['check','inspect','host-check','run','verify'])
    p.add_argument('--manifest',type=Path,default=MANIFEST);p.add_argument('--authorization',type=Path,default=AUTH)
    p.add_argument('--phase',choices=['PILOT'],default='PILOT');p.add_argument('--readiness',type=Path)
    a=p.parse_args(argv)
    try:
        require(a.manifest==MANIFEST and a.authorization==AUTH,'Only exact fresh pilot manifest/authorization')
        if a.command=='inspect':
            bindings();result={'status':'STATIC_BINDINGS_PASS_ACCEPTANCES_AND_EXECUTION_PENDING'}
        elif a.command=='verify':
            from .verification import verify
            result=verify()
        elif a.command=='check':
            m,auth,policy=authorize(a.manifest,a.authorization,a.phase)
            result={'status':'STATIC_AUTHORIZATION_PASS','phase':'PILOT','learning_jobs':4,'metadata_only_import_jobs':1}
        elif a.command=='host-check':
            from .control import host_check
            result=host_check(a.manifest,a.authorization,a.phase)
        else:
            require(a.readiness is not None,'Same-service readiness required')
            from .control import execute
            result=execute(a.manifest,a.authorization,a.phase,a.readiness)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__}));return 2

if __name__=='__main__':raise SystemExit(main())
