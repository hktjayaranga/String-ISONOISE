"""Cross-family accepted-validation evidence contract, independent of legacy tranche gates.

No collection entry point: this module only reads already authorized raw records.
It cannot approve or generate data. Existing IVP evidence retains its own verifier.
"""
from pathlib import Path
from .common import *
from .adapters import valid_input
from .host import verify_snapshot
from tools.full_rq1_stage_c3_v1.contract import input_identity


def verify_raw_bundle(subject,data):
    from .verification import raw_pairs
    from tools.full_rq1_collision_v2.envelope import derive_exclusions
    from tools.full_rq1_validation_v4.verifier import _replay
    raw=Path(data['attempt_path']);refs=data['raw_provenance']
    m=load(bound(refs['manifest']));a=load(bound(refs['authorization']));p=load(bound(m['resource_policy']))
    require(m.get('schema')=='full-rq1-campaign-validation-source-v1' and m['subject']==subject['canonical_identity'] and
            m['source_sha256']=={'buggy':subject['buggy_sha256'],'golden':subject['golden_sha256']} and
            m['domain']==subject['domain'] and m['output_contract']==subject['output_contract'] and
            m['proposal_bound']==500 and m['execution_bound']==64 and
            raw==Path(m['output_root'])/m['attempt_id'], 'Prospective raw validation source/attempt contract changed')
    require(a.get('status')=='APPROVED_EXECUTABLE_COLLECTION' and a['manifest_sha256']==refs['manifest']['sha256'] and
            a['resource_policy_sha256']==m['resource_policy']['sha256'] and
            a.get('researcher_name') and a.get('review_date') and
            a.get('confirmation')==m['required_confirmation'], 'Prospective validation execution was not authorized')
    require(sha(raw/'file_inventory.json')==refs['file_inventory_sha256'] and load(raw/'file_inventory.json')==inventory(raw), 'Raw validation evidence changed')
    for role in ('buggy','golden'):
        require(sha(raw/'source'/(role+('.py' if subject['benchmark_family']=='QuixBugs' else '.c')))==subject[role+'_sha256'],'Validation source snapshot changed')
    config=load(bound(subject['envelope_config']))
    require(m['envelope_config_sha256']==subject['envelope_config']['sha256'], 'Prospective envelope not bound')
    # Independent generator replay plus class-blind first-64 retention; no source calls.
    pool=[_replay(subject['canonical_identity'],i,subject['domain']) for i in range(500)]
    unique=list({input_identity(v):v for v in pool}.values())
    excluded={r['input_sha256'] for r in derive_exclusions(config,unique)['excluded']}
    seen=set();planned=[]
    for index,value in enumerate(pool):
        key=input_identity(value)
        if key in seen:continue
        seen.add(key)
        if key in excluded:continue
        require(valid_input(value,subject['domain'],subject.get('source_guards',{})), 'Proposal violates approved execution contract')
        if len(planned)<64:planned.append((index,value))
    truth,_=raw_pairs(raw/'source',subject)
    pairs=sorted((raw/'source/calls').glob('*/pair_result.json'))
    require(len(pairs)==len(planned) and [load(path)['input'] for path in pairs]==[v for _,v in planned], 'Validation execution order/refill changed')
    expected=[{'input':v,'input_sha256':input_identity(v),'label':truth[input_identity(v)].removeprefix('DEFINED_'),
               'proposal_index':i} for i,v in planned]
    require(data['validation']==expected,'Validation labels/identities do not reconstruct from raw records')
    host=load(bound(refs['host_run']))
    require(host['manifest_sha256']==refs['manifest']['sha256'] and
            host['authorization_sha256']==refs['authorization']['sha256'] and
            host['attempt_inventory_sha256']==refs['file_inventory_sha256'], 'Validation host provenance not bound')
    for snapshot in (host['before'],host['after']):verify_snapshot(snapshot,m['host_binding'],p)
    return {'result':'RAW_VALIDATION_RECONCILED','retained':len(planned)}
