"""Read-only gates for precisely the eighty never-started scientific jobs."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.manifest import phase_authority,validate_policy
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_oracle_replay_v2.admission import intent,verify_replay_manifest

A=ROOT/'assessments/full-rq1-continuation-80-release-v2-20261119'
MANIFEST=A/'CONTINUATION_MANIFEST.json'
RELEASE=A/'CONTINUATION_RELEASE.json'
AUTH=A/'CONTINUATION_AUTHORIZATION_PENDING.json'
PACKAGE=Path(__file__).resolve().parent


def extension():return {str(f):sha(f) for f in sorted(PACKAGE.glob('*.py'))}


def historical(m):
    i=intent();old=load(bound(i['source_campaign_manifest']))
    audit=audit_ledger(old,Path(i['source_output_root']))
    require(audit['checkpoint_sha256']==i['checkpoint_sha256'],'Consumed checkpoint changed')
    remaining=[j for j in old['plan']['learning'] if j['job_id'] not in audit['started']]
    require(remaining==m['plan']['learning']==i['jobs'] and len(remaining)==80 and
            set(audit['started'])==set(i['never_retry']),'Untouched/consumed partition changed')
    learning_ids={j['job_id'] for j in old['plan']['learning']}
    previous={k:v for k,v in audit['terminal'].items() if k in learning_ids}
    require(len(previous)==40 and sum(v['status']=='VERIFIED' for v in previous.values())==38 and
            {k:v['status'] for k,v in previous.items() if v['status']!='VERIFIED'}=={
                'rq1-3f4181cbcc0b558b32810ea5':'FAILED_EVALUATION',
                'rq1-069ee370ce099a2755fd6e29':'CAMPAIGN_FATAL'},'Historical outcomes changed')
    return old,audit


def bindings():
    m=load(MANIFEST);r=load(RELEASE);i=intent()
    require(bound(r['manifest'])==MANIFEST and r['gateway_files']==extension() and
            m['continuation']['gateway_files']==extension(),'Continuation release/controller changed')
    verify_replay_manifest(m);old,audit=historical(m)
    for key in ('regression_receipt','regression_manifest','regression_authorization','regression_inventory','regression_launch',
                'history_bindings','session_policy','analysis_contract'):
        bound(r[key])
    from tools.full_rq1_oracle_replay_v2.regression import verify
    result=verify()
    require(result==load(bound(r['regression_receipt'])) and result['status']=='NINE_REPLAY_REGRESSIONS_RECONCILED' and
            result['passed']==9 and result['failed']==result['errored']==result['skipped']==0 and
            result['authorization_sha256']=='16919eb9153f7bcd457023baf15650f1d8d58312388cc3045f6e38903942de26' and
            result['inventory_sha256']=='4e33cec7db3e7d2725428d71c79911f4650cfe13e72ad33582f49e44288ce64a',
            'Exact successful regression receipt missing')
    launch=load(bound(r['regression_launch']))
    require(launch['exit_code']==0 and launch['manifest_sha256']==r['regression_manifest']['sha256'] and
            launch['authorization_sha256']==r['regression_authorization']['sha256'],
            'Successful regression service exit/authority not reconciled')
    require(m['continuation']=={k:r[k] for k in ('gateway_files','regression_receipt','history_bindings','session_policy','analysis_contract')},
            'Manifest/release continuation bindings differ')
    h=load(bound(r['history_bindings']))
    require(h['checkpoint_sha256']==i['checkpoint_sha256'] and h['jobs']==i['jobs'] and
            h['never_retry_job_ids']==sorted(audit['started']),'Historical freeze differs')
    for ref in h['consumed_terminal_and_inventory_files']:bound(ref)
    for ref in h['prior_validity_review']:bound(ref)
    p=load(bound(m['resource_policy']));validate_policy(p)
    sp=load(bound(r['session_policy']))
    require(m['session_wall_seconds']==360000 and sp=={'maximum_new_learning_jobs':80,'metadata_only_import_jobs':1,
                 'maximum_session_wall_seconds':360000,'concurrency':1,'no_automatic_retry':True,
                 'resource_policy':m['resource_policy']},'Finite eighty-job session policy changed')
    require(m['plan']['preflight']==old['plan']['preflight'] and len(m['plan']['preflight'])==1 and
            m['plan']['preflight'][0]['phase']=='QUALIFICATION_IMPORT_ONLY' and
            m['host_readiness_root']==str(ROOT/'data/full-rq1-campaign-ivp256-continuation-v2-002-readiness'),
            'Only the existing zero-source-call qualification import is permitted')
    from tools.full_rq1_ivp_case_study_v1.profile import qualification,personal,A as prior
    q,_,_,_=qualification()
    personal(prior/'DATASET_ACCEPTANCE_PENDING.json','APPROVED_IVP256_DATASET_ACCEPTANCE','required_confirmation','dataset',q['dataset'])
    personal(prior/'COHORT_ADMISSION_PENDING.json','APPROVED_ONE_SUBJECT_IVP256_COHORT_ONLY','required_confirmation','qualification',m['qualification'])
    return m,p,r


def approved(a,m,p,r):
    phase_authority(m,a,sha(MANIFEST),'FULL',p)
    require(a.get('continuation_release_sha256')==sha(RELEASE) and a.get('oracle_replay_approved') is True and
            a.get('oracle_replay_sha256')==digest(m['oracle_replay']) and
            a.get('correction_approval')==m['oracle_replay']['approval'] and
            a.get('historical_checkpoint_sha256')==intent()['checkpoint_sha256'] and
            a.get('regression_receipt')==r['regression_receipt'] and
            a.get('metadata_only_qualification_import_authorized') is True and
            a.get('metadata_import_job')==m['plan']['preflight'][0] and
            a.get('FULL_authorized') is True and a.get('no_automatic_retry') is True and
            a.get('host_setup_authorized') is True,'Separate continuation/replay/import authority absent')
    for key in ('replay_confirmation','session_confirmation'):
        require(a.get(key)==r['required_decisions'][key],'Separate exact continuation decision absent: '+key)
    require(a.get('resource_confirmation')==r['required_decisions']['resource_confirmation'],
            'Separate FULL resource approval absent')
    require(a.get('session_policy')==r['session_policy'],'Session policy approval binding differs')
    require(a['session_job_limit']<=80 and a['session_wall_seconds']<=360000,
            'Continuation exceeds finite session limit')


def authorize(auth_path=AUTH,*,resume_path=None,existing=False):
    path=Path(auth_path)
    require(path.parent==A and not path.is_symlink(),'Separate local authorization required')
    m,p,r=bindings();a=load(path);approved(a,m,p,r)
    root=Path(m['output_root']);session=root/'sessions'/a['session_id']
    require(a['session_id'].startswith('session-ivp256-full-002') and
            root.resolve()==root and not root.is_symlink(),'Fresh continuation identity invalid')
    if resume_path is not None:
        from tools.full_rq1_campaign_v3.runner import validate_resume
        validate_resume(dict(m,_manifest_sha256=sha(MANIFEST)),a,load(resume_path))
    elif not existing:
        require(a['session_id']=='session-ivp256-full-002' and not root.exists() and not root.is_symlink(),
                'Continuation attempt consumed; interruption needs new checkpoint-bound approval')
    if not existing:require(not session.exists() and not session.is_symlink(),'Session already consumed')
    return m,a,p
