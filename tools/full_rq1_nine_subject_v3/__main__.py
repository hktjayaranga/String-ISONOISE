"""Explicit, separately authorized phases; no automatic learning transition."""
import argparse,json
from . import controller

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inspect','static-check','workflow','session','host-only','verify','prepare-admission','prepare-learning','prepare-full'])
    p.add_argument('--manifest',required=True);p.add_argument('--authorization');p.add_argument('--phase',choices=['QUALIFICATION','PILOT','FULL']);p.add_argument('--resume-authorization');p.add_argument('--go-review')
    a=p.parse_args(argv)
    try:
        if a.command in {'prepare-admission','prepare-learning','prepare-full'}:
            from .manifest import prepare_admission,prepare_learning,prepare_full
            result=prepare_admission(a.manifest) if a.command=='prepare-admission' else prepare_learning(a.manifest) if a.command=='prepare-learning' else prepare_full(a.manifest,a.go_review)
        elif a.command=='inspect':result=controller.inspect(a.manifest)
        elif a.command=='verify':
            from .analysis import reconcile
            result=reconcile(a.manifest)
        else:
            from .admission import authorize
            from tools.full_rq1_campaign_v3.common import require
            require(a.authorization and a.phase,'Exact authorization and phase required')
            if a.command=='static-check':
                m,auth,_=authorize(a.manifest,a.authorization,a.phase);result={'status':'STATIC_AUTHORIZATION_PASS','phase':a.phase,'jobs':len(auth['permitted_job_ids'])}
            elif a.command=='workflow':result=controller.workflow(a.manifest,a.authorization,a.phase,a.resume_authorization)
            else:result=controller.session(a.manifest,a.authorization,a.phase,a.resume_authorization,a.command=='host-only')
        print(json.dumps(result,sort_keys=True));return 2 if result.get('status')=='STOPPED_FATAL' else 0
    except Exception as exc:print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__}));return 2

if __name__=='__main__':raise SystemExit(main())
