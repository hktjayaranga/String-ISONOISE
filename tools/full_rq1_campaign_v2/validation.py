"""Independent generator, raw semantic, envelope, adequacy and batch reconciliation.

This verifier never executes a source, compiler, generator child or learner.
"""
from pathlib import Path
from collections import Counter
from .common import *
from .domain import valid_input
from tools.full_rq1_stage_c3_v1.contract import input_identity


def reconstruct_plan(subject):
    from tools.full_rq1_validation_v4.verifier import _replay
    from tools.full_rq1_collision_v2.envelope import derive_exclusions
    domain=subject.get('validation_domain',subject['domain']);cfg=load(bound(subject['envelope_config']))
    pool=[_replay(subject['canonical_identity'],i,domain) for i in range(500)]
    unique=list({input_identity(v):v for v in pool}.values())
    excluded={r['input_sha256'] for r in derive_exclusions(cfg,unique)['excluded']};seen=set();rows=[];planned=[]
    for i,value in enumerate(pool):
        key=input_identity(value)
        reason='DUPLICATE' if key in seen else 'EXCLUDED_ENVELOPE' if key in excluded else 'INVALID_DOMAIN' if not valid_input(value,domain,subject.get('source_guards',{})) else 'PLANNED' if len(planned)<64 else 'CAP_REACHED'
        seen.add(key);row={'proposal_index':i,'input':value,'input_sha256':key,'disposition':reason};rows.append(row)
        if reason=='PLANNED':planned.append(row)
    return {'proposals':rows,'planned':planned,'proposal_bound':500,'execution_bound':64,'retention':'FIRST_64_DISTINCT_ELIGIBLE_NO_CLASS_REFILL'}


def reconstruct_collection(subject,raw,policy,binding):
    from .verification import raw_pairs
    from .executor import resources
    raw=Path(raw);source=raw/'source';domain=subject.get('validation_domain',subject['domain'])
    for role in ('buggy','golden'):
        require(sha(source/(role+('.py' if subject['benchmark_family']=='QuixBugs' else '.c')))==subject[role+'_sha256'],'Collection source snapshot changed')
    plan=reconstruct_plan(subject);require(load(raw/'proposal_plan.json')==plan,'Class-blind proposal plan differs from independent replay')
    truth,_=raw_pairs(source,dict(subject,domain=domain),resources(policy,binding,'call'))
    pairs=sorted((source/'calls').glob('*/pair_result.json'))
    require(len(pairs)==len(plan['planned']) and len(truth)==len(plan['planned']),'Missing, repeated or extra validation execution')
    expected=[]
    for i,(path,row) in enumerate(zip(pairs,plan['planned'],strict=True)):
        pair=load(path);event=load(raw/f'event-{i:03d}.json')
        require(pair['input']==row['input'] and event['proposal']==row and
                event['execution']==dict(pair,evidence_sha256=sha(path)),'Proposal/event/raw call mismatch')
        expected.append({'input':row['input'],'input_sha256':row['input_sha256'],
                         'proposal_index':row['proposal_index'],'label':truth[row['input_sha256']].removeprefix('DEFINED_')})
    require(len(list(raw.glob('event-*.json')))==len(expected) and load(raw/'retained.json')==expected,'Retained labels/order/refill mismatch')
    counts=Counter(r['label'] for r in expected)
    require(len(expected)>=20 and counts.get('PASS',0)>=5 and counts.get('FAIL',0)>=5,'Validation adequacy 20/5/5 not met')
    return {'result':'RAW_VALIDATION_RECONCILED','retained':len(expected),'label_counts':dict(counts),
            'proposal_plan_sha256':sha(raw/'proposal_plan.json'),'retained_sha256':sha(raw/'retained.json')}


def verify_raw_bundle(subject,data):
    from .preparation import verify_authority,verify_batch
    refs=data['raw_provenance'];m=load(bound(refs['manifest']));a=load(bound(refs['authorization']));p=load(bound(m['resource_policy']))
    verify_authority(m,a,refs['manifest']['sha256'],'VALIDATION',p)
    original=next((s for s in m['subjects'] if s['canonical_identity']==subject['canonical_identity']),None)
    require(original is not None,'Accepted subject absent from collection batch')
    for key in ('buggy_sha256','golden_sha256','domain','validation_domain','output_contract','training','envelope_config','source_guards'):
        require(original.get(key)==subject.get(key),'Collection / learning source contract differs: '+key)
    folder=Path(data['attempt_path']);job=next(j for j in m['plan']['preparation'] if j['subject']==subject['canonical_identity'])
    require(folder==Path(m['output_root'])/'runs'/job['job_id'] and sha(folder/'file_inventory.json')==refs['file_inventory_sha256'], 'Collection attempt changed')
    verified=verify_batch(refs['manifest']['path'],refs['authorization']['path'])
    require(job['job_id'] in verified['verified_job_ids'],'Collection not independently verified')
    require(data['validation']==load(folder/'collection/retained.json') and data['source_sha256']=={r:subject[r+'_sha256'] for r in ('buggy','golden')} and
            data['output_contract']==subject['output_contract'],'Accepted validation differs from independently reconstructed evidence')
    return reconstruct_collection(subject,folder/'collection',p,m['host_binding'])
