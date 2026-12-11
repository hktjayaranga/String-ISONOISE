"""Read-only independent reconstruction in a bounded post-learning process."""
import argparse
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.manifest import job_id
from .run_verification import verify_completed


def verify(manifest_path,jid):
    m=load(manifest_path)
    from .admission import verify_replay_manifest
    verify_replay_manifest(m)
    require(m['implementation_sha256']==implementation(),'Verifier implementation changed')
    require(load(Path(m['output_root'])/'campaign.json')['manifest_sha256']==sha(manifest_path),'Wrong campaign manifest')
    job=next(j for j in m['plan']['learning'] if j['job_id']==jid)
    s=next(s for s in m['subjects'] if s['canonical_identity']==job['subject'])
    run=Path(m['output_root'])/'runs'/jid
    pref=Path(m['output_root'])/'runs'/job_id(job['subject'],0,'PREFLIGHT')
    require(load(pref/'file_inventory.json')==inventory(pref),'Preflight changed')
    f=load(pref/'preflight_truth.json')['protected_by_seed'][str(job['seed'])]
    result=verify_completed(run,job,s,load(bound(s['validation'])),load(bound(s['training'])),f,check_inventory=False)
    from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
    certificate=load(bound(m['qualification_bindings'][job['subject']]['certificate']))
    require(all(contains(load(p)['input'],certificate['language'])
                for p in (run/'source/calls').glob('*/pair_result.json')),
            'Observed source query contradicts reviewed native-support certificate')
    return result


def main():
    import json
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,required=True);p.add_argument('--job-id',required=True)
    a=p.parse_args();m=load(a.manifest);out=Path(m['output_root'])/'runs'/a.job_id/'independent_verification.json'
    require(a.job_id in {j['job_id'] for j in m['plan']['learning']},'Verifier job outside manifest')
    try:new_json(out,verify(a.manifest,a.job_id))
    except Exception as exc:
        print(json.dumps({'result':'VERIFICATION_FAILED','error_type':type(exc).__name__,'reason':str(exc)}));return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
