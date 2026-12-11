"""Exact accepted subset; all historical authority remains immutable."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require
from tools.full_rq1_nine_subject_v3 import scope as parent
B=ROOT/'assessments/full-rq1-seven-subject-implementation-v1-20261120'
S=ROOT/'assessments/full-rq1-seven-subject-adapter-scope-v1-20261120'
APPROVAL_SHA='d9277b1aebbd6c4e79e672eb065303a7f757cc26c62ff0af41739e4c7ed3ca1b'
INPUT_SHA='2348225a1e34fee151d7d04d8989dc8fff8bf2002e2e105eb27633b9a194b9e0'
MODE=parent.MODE

def extension():
    return {str(p):sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}

def inputs():
    path=S/'IMPLEMENTATION_INPUT_BINDINGS.json'
    require(sha(path)==INPUT_SHA,'Subset implementation input bindings changed')
    a=load(bound({'path':str(S/'IMPLEMENTATION_AUTHORIZATION_PENDING.json'),'sha256':APPROVAL_SHA}))
    require(a['status']=='APPROVED_MINIMAL_ADDITIVE_IMPLEMENTATION_ONLY' and a['implementation_authorized'] is True and
            a['static_inspection_authorized'] is True and a['confirmation']==a['required_confirmation'],'Subset implementation not approved')
    bound(a['scope']);require(a['inputs']['sha256']==INPUT_SHA,'Subset input approval mismatch')
    return load(path)

def decisions():
    i=inputs();d=load(bound(i['dataset_acceptance']));c=load(bound(i['cohort_freeze']))
    for a,status in ((d,'APPROVED_PROSPECTIVE_SEVEN_DATASETS_ONLY'),(c,'APPROVED_EXACT_SEVEN_FAILURE_AWARE_COHORT_ONLY')):
        require(a['status']==status and a['confirmation']==a['required_confirmation'] and a['researcher_name'] and a['review_date'] and a['execution_authorized'] is False,'Exact subset researcher decision absent')
        bound(a['manifest'])
    require(len(d['datasets'])==7 and digest(d['datasets'])==d['dataset_inventory_sha256'],'Seven accepted datasets changed')
    return d,c

def original():
    old,nine=parent.original();d,c=decisions();cohort=load(bound(c['manifest']))
    rows={r['original_contract']['canonical_identity']:r['original_contract'] for r in cohort['subjects']}
    require(len(rows)==7 and set(rows)==set(d['datasets']) and all(s==nine[sid] for sid,s in rows.items()),'Frozen subset/source contracts changed')
    require(cohort['family_counts']=={'Codeflaws':2,'IntroClass Syllables':1,'IntroClass Checksum':3,'QuixBugs':1},'Subset family counts changed')
    return old,rows

def grid():
    i=inputs();g=load(bound(i['original_identity_reconciliation']));old,rows=original();denied=parent.consumed()
    original_jobs=[j for j in old['plan']['learning'] if j['subject'] in rows]
    remaining=[j for j in parent.jobs() if j['subject'] in rows]
    require(len(original_jobs)==840 and len(remaining)==832 and remaining==g['untouched_jobs'] and original_jobs==g['original_selected_grid'],'Original grid/untouched IDs changed')
    require(len(denied)==12 and len([j for j in original_jobs if j['job_id'] in denied])==8,'Historical consumed identities changed')
    pilot=g['pilot_jobs'];pids={j['job_id'] for j in pilot};full=g['post_pilot_full_jobs']
    plan=load(bound(i['pilot_plan']));require(plan['jobs']==pilot and len(pilot)==len(pids)==16 and all(j in remaining and j['seed']==202 for j in pilot),'Exact untouched seed202 pilot changed')
    reps=load(bound(i['cohort_manifest']))['pilot_representatives']
    require(set(reps)=={j['subject'] for j in pilot} and len(reps)==4 and len({j['family'] for j in pilot})==4 and
            all({j['arm'] for j in pilot if j['subject']==sid}=={'CLEAN','NOISY_05','NOISY_10','NOISY_20'} for sid in reps),'Four-family/four-arm pilot changed')
    require(full==[j for j in remaining if j['job_id'] not in pids] and len(full)==816 and
            not ({j['job_id'] for j in remaining}&denied),'Pilot/FULL overlaps consumed IDs')
    keys={(j['subject'],j['seed'],j['arm']) for j in remaining}
    pairs=sum((sid,seed,'CLEAN') in keys and (sid,seed,arm) in keys for sid in rows for seed in {j['seed'] for j in original_jobs} for arm in ('NOISY_05','NOISY_10','NOISY_20'))
    require(pairs==624,'Prospective pair denominator changed')
    return g

def dependencies():
    i=inputs();return dict(i['frozen_reuse_and_runtime_dependencies'],**extension(),
                          **{i[k]['path']:i[k]['sha256'] for k in ('dataset_acceptance','cohort_freeze','acceptance_manifest','cohort_manifest','original_identity_reconciliation','pilot_plan','qualification_manifest','qualification_audit','accepted_certificate_review','certificates','completed_regression_receipt','historical_ivp_audit')})

def check_dependencies(m):
    require(m['extension_sha256']==extension(),'Subset source changed')
    for p,h in m['dependencies'].items():require(sha(p)==h,'Pinned subset dependency changed: '+p)

def host_binding():
    unit='string-isonoise-seven-failure-aware-learning-v1-001.service';cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    return {'service_unit':unit,'control_group':cg,'service_cgroup':base,'controller_cgroup':base+'/controller','fixture_cgroup':base+'/fixture','service_uid':1000,
            'leaf_cgroups':{k:base+'/fixture/'+k for k in ('worker','call','evaluation')}}
