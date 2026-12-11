"""Fail-closed admission for the exact 80 untouched scientific identities only."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,implementation,ARMS

PACKAGE=Path(__file__).resolve().parent
REVIEW=ROOT/'assessments/full-rq1-ivp256-full-failure-review-v1-20261118'
INTENT=REVIEW/'CONTINUATION_80_INTENT_PENDING.json'
INTENT_SHA='207dacfabbb3579dab529343a33de9fda1c1f98abe231e7dfd40f9abeae67a0f'
APPROVAL=REVIEW/'CORRECTION_RESEARCHER_DECISION_PENDING.json'
MODE='NATIVE_ORDER_AND_CAPTURED_POST_LEARNING_RNG_V2'


def extension():return {str(f):sha(f) for f in sorted(PACKAGE.glob('*.py'))}


def approved_correction():
    a=load(APPROVAL);bound(a['proposal'])
    require(a['proposal']['sha256']=='a0d836338f49660b671996d761139ddac247b006cdf8688f2d8a11c3557988fb' and
            a['status']=='APPROVED_ADDITIVE_ORACLE_REPLAY_CORRECTION_ONLY' and
            a['researcher_name']=='Thilina Jayaranga' and a['review_date']=='2026-11-18' and
            a['confirmation']==a['required_confirmation'] and a['execution_authorized'] is False,
            'Exact implementation-only correction approval missing')
    return {'path':str(APPROVAL),'sha256':sha(APPROVAL)}


def intent():
    require(sha(INTENT)==INTENT_SHA,'Untouched job intent changed')
    result=load(INTENT)
    require(len(result['jobs'])==80 and not result['executable'] and not result['authorization_recorded'],
            'Intent cannot itself authorize execution')
    return result


def replay_contract():
    i=intent()
    return {'mode':MODE,'files':extension(),'approval':approved_correction(),
            'original_scientific_manifest_sha256':i['source_campaign_manifest']['sha256'],
            'original_checkpoint_sha256':i['checkpoint_sha256'],
            'original_jobs_sha256':digest(i['jobs']),'no_new_evaluation_seed':True,'no_historical_retry':True}


def verify_replay_worker(settings):
    i=intent();contract=settings['authorization_context']['contract']
    require(contract.get('oracle_replay')==replay_contract(),'Worker replay implementation binding mismatch')
    arm=next((a for a,r in ARMS if r==settings['rate']),None)
    j=next((j for j in i['jobs'] if j['seed']==settings['seed'] and j['arm']==arm),None)
    require(j is not None and settings['run_id']==j['job_id'] and settings['noise_seed']==j['noise_seed'] and
            settings['source']['canonical_identity']==j['subject'],'Consumed/altered job cannot use replay correction')
    for file,fingerprint in extension().items():
        require(contract['dependencies'].get(file)==fingerprint,'Replay executable not pinned at worker boundary')
    a=load(settings['authorization_context']['authorization_path'])
    require(a.get('oracle_replay_approved') is True and a.get('oracle_replay_sha256')==digest(contract['oracle_replay']) and
            a.get('correction_approval')==contract['oracle_replay']['approval'],
            'Separate worker-level replay execution decision absent')
    return True


def verify_replay_manifest(m):
    i=intent();old=load(bound(i['source_campaign_manifest']));c=replay_contract()
    require(sha(Path(i['source_output_root'])/'outcomes.jsonl')==i['checkpoint_sha256'],
            'Original consumed campaign checkpoint changed')
    require(m.get('oracle_replay')==c and m['implementation_sha256']==old['implementation_sha256']==implementation(),
            'Unchanged kernel/replay manifest binding mismatch')
    require(m['plan']['learning']==i['jobs'] and m['planned_learning_runs']==80 and
            m['intended_study_learning_runs']==120 and m['intended_study_paired_comparisons']==90 and
            m['subjects']==old['subjects'] and
            m['qualification']==old['qualification'] and m['resource_policy']==old['resource_policy'] and
            m['python_path']==old['python_path'] and m['upstream_root']==old['upstream_root'],
            'Scientific identities/source/data/parameters changed')
    require(m['output_root']==i['proposed_new_output_root'] and Path(m['output_root']).resolve()==Path(m['output_root']),
            'Fresh continuation namespace required')
    unit=i['proposed_service_unit'];cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    expected={'service_unit':unit,'control_group':cg,'service_cgroup':base,
              'controller_cgroup':base+'/controller','fixture_cgroup':base+'/fixture','service_uid':1000,
              'leaf_cgroups':{k:base+'/fixture/'+k for k in ('worker','call','evaluation')}}
    require(m['host_binding']==expected,'Dedicated continuation host binding changed')
    require(m['dependencies']==dict(old['dependencies'],**extension()),'Continuation dependency set changed')
    for f,h in m['dependencies'].items():require(sha(f)==h,'Pinned continuation dependency changed: '+f)
    for subject,original in old['worker_contracts'].items():
        expected=dict(original,dependencies=m['dependencies'],host_binding=m['host_binding'],oracle_replay=c)
        require(m['worker_contracts'][subject]==expected,'Worker source/training/isolation contract changed')
    require(set(m['worker_contracts'])==set(old['worker_contracts']),'Extra subject route forbidden')
    pref=m['plan']['preflight']
    require(pref==old['plan']['preflight'],'Only existing zero-call qualification metadata may be imported')
    return True


def verify_execution_authority(m,job):
    """Before host preparation: no manifest draft or implementation approval runs sources."""
    from tools.full_rq1_campaign_v3.manifest import phase_authority
    from tools.full_rq1_campaign_v3.ledger import replay
    require(m.get('_manifest_path') and m.get('_authorization_path') and m.get('_manifest_sha256'),
            'Executable continuation needs separately bound phase authorization')
    path=Path(m['_manifest_path']);raw=load(path)
    require(raw=={k:v for k,v in m.items() if not k.startswith('_')} and sha(path)==m['_manifest_sha256'],
            'Executable manifest differs from admitted continuation')
    authority=load(m['_authorization_path']);p=load(bound(m['resource_policy']))
    phase_authority(m,authority,sha(path),'FULL',p)
    require(authority.get('oracle_replay_approved') is True and authority.get('no_automatic_retry') is True and
            authority.get('oracle_replay_sha256')==digest(m['oracle_replay']) and
            authority.get('correction_approval')==m['oracle_replay']['approval'] and
            job in m['plan']['learning'],'Separate continuation/replay execution approval absent')
    rows=replay(Path(m['output_root'])/'outcomes.jsonl')
    require(sum(r['event']=='START' and r['job_id']==job['job_id'] for r in rows)==1 and
            not any(r['event']=='TERMINAL' and r['job_id']==job['job_id'] for r in rows),
            'New continuation job lacks unique live START or was already consumed')
    return True
