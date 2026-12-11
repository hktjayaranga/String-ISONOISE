"""Real parser shared by CLI dispatch and side-effect-free child-argv preflight."""
import argparse
import json


def build_parser():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('command',choices=['inspect','static-check','workflow','session','verify'])
    parser.add_argument('--manifest')
    parser.add_argument('--authorization')
    parser.add_argument('--resume-authorization')
    parser.add_argument('--phase',choices=['FULL'],default='FULL')
    return parser


def parse_only(argv):
    """Never imports a controller or dispatches; rejects duplicate/ambiguous flags."""
    parser=build_parser()
    if not isinstance(argv,list) or not all(type(x) is str for x in argv):parser.error('Expected a string argv list')
    seen=set()
    for token in argv:
        if token.startswith('--'):
            if '=' in token:parser.error('Noncanonical equal-sign option forbidden')
            if token in seen:parser.error('Duplicate option: '+token)
            seen.add(token)
    args=parser.parse_args(argv)
    if args.command!='inspect' and not args.manifest:parser.error('Exact manifest required')
    if args.command in ('static-check','workflow','session') and (not args.authorization or not args.resume_authorization):
        parser.error('Exact authorization and resume paths required')
    if args.command=='inspect' and any((args.manifest,args.authorization,args.resume_authorization)):
        parser.error('Inspect takes no binding paths')
    if args.command=='verify' and any((args.authorization,args.resume_authorization)):
        parser.error('Verify takes only manifest and optional FULL phase')
    return args


def main(argv=None):
    import sys
    args=parse_only(list(sys.argv[1:]) if argv is None else argv)
    try:
        from tools.full_rq1_campaign_v3.common import require,load,sha
        from . import controller as c
        if args.command=='inspect':result=c.inspect()
        elif args.command=='verify':
            from .verification import reconcile
            result=reconcile(args.manifest)
        elif args.command=='static-check':
            # This is the same builder and actual parser used by workflow before reservation.
            child=c.build_session_argv(load(args.manifest)['python_path'],args.manifest,args.authorization,args.resume_authorization)
            c.validate_session_argv(child,load(args.manifest)['python_path'],args.manifest,args.authorization,args.resume_authorization)
            from tools.full_rq1_campaign_v3.runner import validate_resume
            m,a,p=c.authorize(args.manifest,args.authorization,args.phase)
            require(a['classifier_resume']['sha256']==sha(args.resume_authorization),'Resume binding mismatch')
            validate_resume(dict(m,_manifest_sha256=sha(args.manifest)),a,load(args.resume_authorization))
            result={'status':'STATIC_AUTHORIZATION_PASS','learning_jobs':114,'metadata_imports':0,'child_argv_compatible':True}
        elif args.command=='workflow':result=c.workflow(args.manifest,args.authorization,args.phase,args.resume_authorization)
        else:result=c.session(args.manifest,args.authorization,args.phase,args.resume_authorization)
        print(json.dumps(result,sort_keys=True));return 2 if result.get('status')=='STOPPED_FATAL' else 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','type':type(exc).__name__,'reason':str(exc)}));return 2


if __name__=='__main__':
    raise SystemExit(main())
