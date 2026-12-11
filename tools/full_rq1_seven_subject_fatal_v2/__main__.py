"""Explicit bounded continuation commands; no learning authority is implicit."""
import argparse
import json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command',choices=['inspect','static-check','workflow','session','verify'])
    parser.add_argument('--manifest'); parser.add_argument('--authorization'); parser.add_argument('--resume-authorization')
    args = parser.parse_args()
    try:
        from tools.full_rq1_campaign_v3.common import require,load,sha
        from . import controller as c
        if args.command == 'inspect':
            result = c.inspect()
        else:
            require(args.manifest, 'Original manifest required')
            if args.command == 'verify':
                from .verification import reconcile
                result = reconcile(args.manifest)
            else:
                require(args.authorization and args.resume_authorization, 'Fresh execution and resume authorizations required')
                if args.command == 'static-check':
                    from tools.full_rq1_campaign_v3.runner import validate_resume
                    m,a,p = c.authorize(args.manifest,args.authorization,'FULL')
                    require(a['classifier_resume']['sha256'] == sha(args.resume_authorization), 'Resume binding mismatch')
                    validate_resume(dict(m,_manifest_sha256=sha(args.manifest)),a,load(args.resume_authorization))
                    result = {'status':'STATIC_AUTHORIZATION_PASS','learning_jobs':114,'metadata_imports':0}
                elif args.command == 'workflow': result = c.workflow(args.manifest,args.authorization,'FULL',args.resume_authorization)
                else: result = c.session(args.manifest,args.authorization,'FULL',args.resume_authorization)
        print(json.dumps(result,sort_keys=True))
        return 2 if result.get('status') == 'STOPPED_FATAL' else 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','type':type(exc).__name__,'reason':str(exc)})); return 2


if __name__ == '__main__':
    raise SystemExit(main())
