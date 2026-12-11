"""Exact additive FULL admission over the unchanged 120-job scientific manifest."""
import re
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.manifest import phase_authority
from tools.full_rq1_campaign_v3.ledger import audit_ledger,replay
from tools.full_rq1_ivp_case_study_v1 import profile as old

A=ROOT/'assessments/full-rq1-ivp256-full-release-v1-20261118'
MANIFEST=old.MANIFEST
AUTH=A/'FULL_AUTHORIZATION_PENDING.json'
RELEASE=A/'FULL_RELEASE_MANIFEST.json'
PACKAGE=Path(__file__).resolve().parent


def bindings():
    m,p=old.bindings();r=load(RELEASE)
    require(bound(r['campaign_manifest'])==MANIFEST,'FULL scientific manifest changed')
    require(r['extension_sha256']=={str(f):sha(f) for f in sorted(PACKAGE.glob('*.py'))},'FULL admission source changed')
    for key in ('pilot_review','session_policy','analysis_plan'):bound(r[key])
    for f,h in r['preserved_pilot_files'].items():require(sha(f)==h,'Preserved PILOT evidence changed: '+f)
    review=load(bound(r['pilot_review']))
    require(review['technical_GO_recommended'] is True and review['verified_learning_runs']==4 and
            review['complete_paired_comparisons']==3 and review['failed_learning_runs']==0,
            'Four-arm operational GO criteria not satisfied')
    jobs=m['plan']['learning'];pilot=[j['job_id'] for j in jobs if j['seed']==101]
    require(r['learning_jobs']==jobs and r['reuse_job_ids']==pilot and
            r['remaining_job_ids']==[j['job_id'] for j in jobs if j['seed']!=101] and
            len({j['job_id'] for j in jobs})==120 and len(r['remaining_job_ids'])==116,
            'Exact 120-grid/116 remaining jobs changed')
    from tools.full_rq1_campaign_v3.manifest import job_id
    pairs=[dict(seed=s,arm=arm,clean_job_id=job_id(old.SUBJECT,s,'CLEAN'),noisy_job_id=job_id(old.SUBJECT,s,arm))
           for s in SEEDS for arm in ('NOISY_05','NOISY_10','NOISY_20')]
    require(r['comparisons']==pairs and len(pairs)==90,'Exact pairing changed')
    q=load(bound(m['qualification']))
    old.personal(old.A/'DATASET_ACCEPTANCE_PENDING.json','APPROVED_IVP256_DATASET_ACCEPTANCE','required_confirmation','dataset',q['dataset'])
    old.personal(old.A/'COHORT_ADMISSION_PENDING.json','APPROVED_ONE_SUBJECT_IVP256_COHORT_ONLY','required_confirmation','qualification',m['qualification'])
    return m,p


def decision(path,status,expected):
    a=load(path)
    require(a.get('status')==status and a.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a.get('confirmation')==expected==a.get('required_confirmation'), 'Separate exact researcher decision pending: '+str(path))
    require(a.get('release_sha256')==sha(RELEASE),'Decision release binding changed')
    return a


def approved_records(a,m,p):
    r=load(RELEASE);sp=load(bound(r['session_policy']))
    phase_authority(m,a,sha(MANIFEST),'FULL',p)
    require(a.get('full_release_sha256')==sha(RELEASE),'Separate FULL release authorization absent')
    for name,status in (('GO','APPROVED_TECHNICAL_GO_ONLY'),('REUSE','APPROVED_EXACT_CORRECTIVE_PILOT_REUSE_ONLY'),('RESOURCES','APPROVED_FULL_RESOURCES_ONLY')):
        path=bound(a['decisions'][name]);require(path==A/(name+'_DECISION_PENDING.json'),'Decision path changed')
        require(load(path)['required_confirmation']==r['required_decisions'][name],'Decision wording changed')
        decision(path,status,r['required_decisions'][name])
    require(a.get('resource_confirmation')==f"I approve the exact resource policy {m['resource_policy']['sha256']} for FULL only." and
            a.get('host_setup_authorized') is True and a.get('FULL_authorized') is True and a.get('no_automatic_retry') is True and
            a.get('session_job_limit')<=sp['maximum_new_jobs_per_session'] and
            a.get('session_wall_seconds')<=sp['maximum_session_wall_seconds'], 'FULL resource/session approval missing')
    require(a.get('session_id','').startswith('session-ivp256-full-'),'Wrong create-only FULL session namespace')

def authorize(manifest_path=MANIFEST,auth_path=AUTH,phase='FULL',resume=False):
    require(Path(manifest_path)==MANIFEST and phase=='FULL','Only unchanged FULL scientific manifest supported')
    auth_path=Path(auth_path)
    require(auth_path.parent==A and not auth_path.is_symlink(),'Authorization must be a separate local release record')
    m,p=bindings();r=load(RELEASE);a=load(auth_path);sp=load(bound(r['session_policy']))
    approved_records(a,m,p)
    root=Path(m['output_root']);audit=audit_ledger(m,root)
    require(not (root/'sessions'/a['session_id']).exists(),'Session consumed; no retry')
    require(all(audit['terminal'].get(j,{}).get('status')=='VERIFIED' for j in r['reuse_job_ids']), 'Reused PILOT result missing')
    if not resume:
        rows=replay(root/'outcomes.jsonl')
        require(a['session_id']=='session-ivp256-full-001' and
                audit['checkpoint_sha256']==r['pilot_checkpoint_sha256']==a.get('previous_checkpoint_sha256') and
                set(audit['started'])==set(m['plan']['pilot_job_ids']) and
                rows[-1]['event']=='SESSION_STOP','Exact first FULL continuation checkpoint changed')
    return m,a,p


def verify_extension(m):
    actual,_=bindings()
    require(actual=={k:v for k,v in m.items() if not k.startswith('_')},'Scientific manifest changed')
