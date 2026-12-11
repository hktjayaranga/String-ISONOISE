"""Explicit static, regression and separately authorized learning phases."""
import argparse,json
from . import controller

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inspect','static-check','workflow','session','host-only','verify','prepare-full','regression-inspect','regression-static-check','regression-workflow','regression-session','regression-child','regression-verify'])
    p.add_argument('--manifest');p.add_argument('--authorization');p.add_argument('--phase',choices=['PILOT','FULL']);p.add_argument('--resume-authorization');p.add_argument('--go-review')
    a=p.parse_args(argv)
    try:
        if a.command.startswith('regression-'):
            cmd=a.command.removeprefix('regression-')
            if cmd=='inspect':controller.regression_inspect();result={'status':'STATIC_REGRESSION_BINDINGS_PASS','tests':16,'execution_authorized':False}
            elif cmd=='static-check':controller.regression_authorize();result={'status':'STATIC_AUTHORIZATION_PASS','tests':16,'phase':'SEVEN_ADAPTER_REGRESSION'}
            elif cmd=='workflow':return controller.regression_workflow()
            elif cmd=='session':return controller.regression_session()
            elif cmd=='child':return controller.regression_pytest_child()
            else:
                result=controller.regression_verify();print(json.dumps(result,sort_keys=True));return 0 if result['all_passed'] else 2
        else:
            from tools.full_rq1_campaign_v3.common import require
            require(a.manifest,'Exact manifest required')
            if a.command=='inspect':result=controller.inspect(a.manifest)
            elif a.command=='verify':
                from .analysis import reconcile
                result=reconcile(a.manifest)
            elif a.command=='prepare-full':
                from .manifest import prepare_full
                result=prepare_full(a.manifest,a.go_review)
            else:
                require(a.authorization and a.phase,'Exact phase authority required')
                if a.command=='static-check':
                    from .admission import authorize
                    m,auth,_=authorize(a.manifest,a.authorization,a.phase);result={'status':'STATIC_AUTHORIZATION_PASS','phase':a.phase,'authorized_units':len(auth['permitted_job_ids']),'learning_jobs':16 if a.phase=='PILOT' else 816,'metadata_imports':7 if a.phase=='PILOT' else 0}
                elif a.command=='workflow':result=controller.workflow(a.manifest,a.authorization,a.phase,a.resume_authorization)
                else:result=controller.session(a.manifest,a.authorization,a.phase,a.resume_authorization,a.command=='host-only')
        print(json.dumps(result,sort_keys=True));return 2 if result.get('status')=='STOPPED_FATAL' else 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__}));return 2

if __name__=='__main__':raise SystemExit(main())
