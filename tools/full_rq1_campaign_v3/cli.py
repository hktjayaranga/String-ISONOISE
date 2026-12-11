"""One campaign interface; no executable default, synthetic bypass or implicit approval."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from .common import *
from .manifest import create, authorize


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    audit=sub.add_parser('audit');audit.add_argument('--output',required=True,type=Path)
    deps=sub.add_parser('dependencies');deps.add_argument('--output',required=True,type=Path)
    train=sub.add_parser('prepare-training');train.add_argument('--subjects',required=True,type=Path);train.add_argument('--output-dir',required=True,type=Path)
    gen=sub.add_parser('generate');gen.add_argument('--cohort',required=True,type=Path)
    gen.add_argument('--policy',required=True,type=Path);gen.add_argument('--dependencies',required=True,type=Path)
    gen.add_argument('--upstream-root',required=True,type=Path);gen.add_argument('--output-root',required=True,type=Path)
    gen.add_argument('--output',required=True,type=Path)
    for name in ('check','host-check','run','resume'):
        p=sub.add_parser(name);p.add_argument('--manifest',required=True,type=Path)
        p.add_argument('--authorization',required=True,type=Path);p.add_argument('--phase',required=True,choices=['PREFLIGHT','PILOT','FULL'])
        if name in ('run','resume'):p.add_argument('--readiness',required=True,type=Path)
        if name=='resume':p.add_argument('--resume-authorization',required=True,type=Path)
        if name=='host-check':p.add_argument('--resume-authorization',type=Path)
    for name in ('report','verify'):
        p=sub.add_parser(name);p.add_argument('--manifest',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    args=parser.parse_args(argv)
    try:
        if args.command=='prepare-training':
            from .training import prepare
            result={'result':'STATIC_TRAINING_SNAPSHOTS_PREPARED','subjects':len(prepare(load(args.subjects)['canonical_identities'],args.output_dir))}
        elif args.command=='dependencies':
            from .dependencies import pinned_dependencies
            values=pinned_dependencies();new_json(args.output,values)
            result={'result':'DEPENDENCIES_PINNED_NOT_AUTHORIZED','files':len(values),'sha256':sha(args.output)}
        elif args.command=='audit':
            from .compatibility import build_matrix
            value=build_matrix();new_json(args.output,value);result={'result':'STATIC_SOURCE_AUDIT_COMPLETE','candidates':len(value['rows'])}
        elif args.command=='generate':
            value=create(load(args.cohort)['subjects'],str(args.output_root),{'path':str(args.policy.resolve()),'sha256':sha(args.policy)},load(args.dependencies),str(args.upstream_root))
            new_json(args.output,value);result={'result':'MANIFEST_PREPARED_NOT_AUTHORIZED','sha256':sha(args.output)}
        elif args.command in ('check','host-check','run','resume'):
            if args.command=='check':
                m,a,p=authorize(args.manifest,args.authorization,args.phase)
                result={'result':'STATIC_AUTHORIZATION_PASS','phase':args.phase,'authorized_jobs':len(a['permitted_job_ids']),
                        'manifest_sha256':sha(args.manifest),'execution_performed':False}
            elif args.command=='host-check':
                from .host import host_check
                result=host_check(args.manifest,args.authorization,args.phase,args.resume_authorization)
            else:
                from .runner import execute
                result=execute(args.manifest,args.authorization,args.phase,args.readiness,
                               args.resume_authorization if args.command=='resume' else None)
        else:
            m=load(args.manifest)
            require(m['implementation_sha256']==implementation(), 'Implementation mismatch during review')
            require(load(Path(m['output_root'])/'campaign.json')['manifest_sha256']==sha(args.manifest),
                    'Report manifest is not the executed campaign')
            if args.command=='report':
                from .report import summarize
                result=summarize(m,m['output_root'])
            else:
                from .verification import verify_campaign
                result=verify_campaign(m,m['output_root'],load(bound(m['resource_policy'])))
            new_json(args.output,result)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'result':'FAIL_CLOSED','error_type':type(exc).__name__,'reason':str(exc)},sort_keys=True));return 2

if __name__=='__main__':raise SystemExit(main())
