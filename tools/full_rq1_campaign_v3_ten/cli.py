"""Exact ten-profile admission to the existing V3 controller; no implicit execution."""
import argparse
import json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from .admission import authorize,verify_manifest
from . import control


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['check','host-check','run','resume','verify','report'])
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--authorization',type=Path)
    p.add_argument('--phase',choices=['PREFLIGHT','PILOT','FULL']);p.add_argument('--readiness',type=Path)
    p.add_argument('--resume-authorization',type=Path);p.add_argument('--output',type=Path)
    a=p.parse_args(argv)
    try:
        if a.command in ('verify','report'):
            m=load(a.manifest);verify_manifest(m)
            require(m['implementation_sha256']==implementation(),'Core verifier changed')
            require(load(Path(m['output_root'])/'campaign.json')['manifest_sha256']==sha(a.manifest),'Wrong campaign manifest')
            from tools.full_rq1_campaign_v3.verification import verify_campaign
            verified=verify_campaign(m,m['output_root'],load(bound(m['resource_policy'])))
            from .report import summarize
            result={'result':'TEN_PROFILE_CAMPAIGN_EVIDENCE_RECONCILED','core_verification':verified,
                    'summary':summarize(m,m['output_root'])}
            require(a.output is not None,'Create-only verification output required');new_json(a.output,result)
        else:
            require(a.authorization is not None and a.phase is not None,'Exact phase authorization required')
            require((a.command=='resume')==(a.resume_authorization is not None) or a.command=='host-check',
                    'Resume permission only for resume or its host check')
            if a.command=='check':
                m,auth,policy=authorize(a.manifest,a.authorization,a.phase)
                result={'result':'STATIC_AUTHORIZATION_PASS','phase':a.phase,'authorized_jobs':len(auth['permitted_job_ids'])}
            elif a.command=='host-check':result=control.host_check(a.manifest,a.authorization,a.phase,a.resume_authorization)
            else:
                require(a.readiness is not None,'Readiness required')
                result=control.execute(a.manifest,a.authorization,a.phase,a.readiness,a.resume_authorization)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'result':'FAIL_CLOSED','error_type':type(exc).__name__,'reason':str(exc)},sort_keys=True));return 2

if __name__=='__main__':raise SystemExit(main())
