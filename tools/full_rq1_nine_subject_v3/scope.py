"""Immutable original scope, method authority and additive implementation identity."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, bound, sha, digest, require

B = ROOT/'assessments/full-rq1-nine-subject-implementation-v3-20261119'
S = ROOT/'assessments/full-rq1-nine-subject-implementation-scope-v1-20261119'
INPUT_SHA = '1c7ca62ef5f41e03aa3aed440e5a7c5995d277c1a005b73a6ce4f317cc106480'
APPROVAL_SHA = '840812de40cc69d944fcdc10c6d658901b2b9921e148034304dcf24026372928'
METHOD_SHA = '001f5f676c33d9faade403d8e0d2cfd4870c06e13de1ad7047a0eda2f5131ee8'
MODE = 'NATIVE_ORDER_AND_CAPTURED_POST_LEARNING_RNG_V2'


def extension():
    return {str(p):sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}


def inputs():
    p=S/'IMPLEMENTATION_INPUT_BINDINGS.json'
    require(sha(p)==INPUT_SHA, 'Implementation input scope changed')
    return load(p)


def verify_implementation_permission():
    a=load(bound({'path':str(S/'IMPLEMENTATION_AUTHORIZATION_PENDING.json'),'sha256':APPROVAL_SHA}))
    require(a['status']=='APPROVED_ADDITIVE_IMPLEMENTATION_ONLY' and a['implementation_authorized'] is True and
            a['static_inspection_authorized'] is True and a['confirmation']==a['required_confirmation'], 'Implementation authority absent')
    bound(a['scope']);bound(a['inputs'])
    b=inputs();method=load(bound(b['approved_methodology_decision']))
    require(b['approved_methodology_decision']['sha256']==METHOD_SHA and
            method['status']=='APPROVED_RESEARCHER_SCIENTIFIC_AMENDMENT_ONLY' and
            method['confirmation']==method['required_confirmation'], 'Scientific decision changed')
    bound(method['amendment']);bound(method['evidence'])
    return b


def original():
    b=verify_implementation_permission();old=load(bound(b['original_manifest']))
    ids=[s['canonical_identity'] for s in b['subjects']]
    rows={s['canonical_identity']:s for s in old['subjects'] if s['canonical_identity'] in ids}
    require(len(rows)==9 and set(rows)==set(ids),'Original-nine roster changed')
    return old,rows


def consumed():
    rows=inputs()['original_consumed_outcomes']
    require(len(rows)==12 and len({r['job']['job_id'] for r in rows})==12,'Consumed historical identities changed')
    for r in rows:bound(r['evidence'])
    return {r['job']['job_id'] for r in rows}


def jobs():
    old,roster=original();deny=consumed()
    return [j for j in old['plan']['learning'] if j['subject'] in roster and j['job_id'] not in deny]


def dependencies():
    old,_=original()
    reuse=load(bound(inputs()['reuse_and_environment_inventory']))
    require(all(reuse.get(p)==h for p,h in old['dependencies'].items()),'Runtime/reuse binding mismatch')
    return dict(reuse,**extension())


def host_binding(phase):
    tag='qualification' if phase=='QUALIFICATION' else 'learning'
    unit='string-isonoise-nine-failure-aware-'+tag+'-v3-001.service'
    cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    return {'service_unit':unit,'control_group':cg,'service_cgroup':base,'controller_cgroup':base+'/controller',
            'fixture_cgroup':base+'/fixture','service_uid':1000,
            'leaf_cgroups':{k:base+'/fixture/'+k for k in ('worker','call','evaluation')}}


def check_dependencies(m):
    require(m['extension_sha256']==extension(),'New profile implementation changed')
    for p,h in m['dependencies'].items():require(sha(p)==h,'Frozen dependency changed: '+p)
