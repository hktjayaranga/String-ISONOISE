"""Independent phase approvals; worker never loads held-out data or certificate."""
import re
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load,bound,sha,digest,require,implementation
from tools.full_rq1_campaign_v3.manifest import validate_policy
from .scope import MODE,extension,original,check_dependencies
from . import certificates


def execution_confirmation(phase,h):
    if phase in {'PILOT','FULL'}:
        return f'I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {h}; no automatic retry or scientific changes.'
    return f'I authorize only the original-nine failure-aware QUALIFICATION batch bound to manifest {h}, including prospective input generation, at most576 selected inputs,2048 source-role executions and28 builds, with private containment, no automatic retry and no learning.'


def resource_confirmation(phase,h):
    return f'I approve the exact resource policy {h} for {phase} only.'


def verify_replay_manifest(m,*,require_gates=True):
    from .manifest import validate
    validate(m);check_dependencies(m)
    cert=load(bound(m['certificate']));certificates.verify(cert)
    if require_gates:
        require(m['certificate_review']['path']==str(__import__('tools.full_rq1_nine_subject_v3.scope',fromlist=['B']).B/'CERTIFICATE_REVIEW_PENDING.json') and
                m['certificate_review']['certificate_sha256']==digest(cert),'Certificate-review contract changed')
        certificates.verify(cert,load(m['certificate_review']['path']))
        from . import regression
        require(m['regression_receipt']['path']==str(regression.B/'REGRESSION_VERIFICATION.json') and
                m['regression_receipt']['manifest_sha256']==sha(regression.MANIFEST),'Regression prerequisite contract changed')
        r=load(m['regression_receipt']['path'])
        require(r==regression.verify(),'Regression receipt does not independently reconstruct')
        require(r.get('all_passed') is True and r.get('extension_sha256')==extension() and r.get('source_calls')==0 and r.get('learning_runs')==0,'New regression gate not reconciled')
    if m['kind']=='LEARNING':
        from .verification import accepted_subject
        for s in m['subjects']:accepted_subject(s,cert['subjects'][s['canonical_identity']])
        require(m['cohort_review']['subject_bindings_sha256']==digest(m['subjects']),'Cohort subject bindings changed')
        c=load(m['cohort_review']['path'])
        require(c.get('status')=='APPROVED_EXACT_NINE_FAILURE_AWARE_COHORT_ONLY' and c.get('researcher_name') and c.get('review_date') and
                c.get('subject_bindings_sha256')==digest(m['subjects']) and c.get('execution_authorized') is False and
                c.get('confirmation')==f"I freeze only the exact original-nine failure-aware cohort and prospective datasets bound to {digest(m['subjects'])}; no learning or historical reuse is authorized.", 'Exact revised cohort approval pending')
    return True


def permitted(m,phase):
    if phase=='QUALIFICATION':return [j['job_id'] for j in m['plan']['preparation']]
    pilot=set(m['plan']['pilot_job_ids'])
    return ([j['job_id'] for j in m['plan']['preflight']]+list(m['plan']['pilot_job_ids']) if phase=='PILOT' else
            [j['job_id'] for j in m['plan']['learning'] if j['job_id'] not in pilot])


def authorize(manifest_path,auth_path,phase):
    m=load(manifest_path);a=load(auth_path);verify_replay_manifest(m)
    require((phase=='QUALIFICATION')==(m['kind']=='QUALIFICATION') and phase in {'QUALIFICATION','PILOT','FULL'},'Phase/manifest mismatch')
    p=load(bound(m['resource_policy']));validate_policy(p)
    require(a.get('status')==('APPROVED_NINE_QUALIFICATION_ONLY' if phase=='QUALIFICATION' else 'APPROVED_CAMPAIGN_PHASE') and
            a.get('researcher_name') and re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a.get('confirmation')==execution_confirmation(phase,sha(manifest_path)) and
            a.get('resource_confirmation')==resource_confirmation(phase,m['resource_policy']['sha256']) and
            a.get('manifest_sha256')==sha(manifest_path) and a.get('phase')==phase and
            a.get('resource_policy_sha256')==m['resource_policy']['sha256'] and a.get('host_setup_authorized') is True,
            'Separate exact execution/resource authorization pending')
    require(a.get('extension_sha256')==extension() and a.get('implementation_list_sha256')==digest(implementation()) and
            a.get('output_root')==m['output_root'] and a.get('permitted_job_ids')==permitted(m,phase) and
            a.get('no_automatic_retry') is True and a.get('concurrency')==1 and
            a.get('metadata_import_only_approved') is True and a.get('worker_contracts_sha256',{})=={k:digest(v) for k,v in m['worker_contracts'].items()},'Authorization scheduling/worker/profile binding mismatch')
    require(re.fullmatch(r'session-nine-[a-z0-9-]+',a.get('session_id','')) and
            type(a.get('session_job_limit')) is int and a['session_job_limit']==len(a['permitted_job_ids']) and
            type(a.get('session_wall_seconds')) is int and p['run_wall_seconds']<=a['session_wall_seconds']<=4500*len(a['permitted_job_ids']), 'Finite session contract absent')
    if phase=='FULL':
        from .verification import pilot_go
        pilot_go(m,load(bound(a['pilot_go'])),sha(manifest_path))
    return m,a,p


def verify_execution_authority(m,job):
    raw,a,p=authorize(m['_manifest_path'],m['_authorization_path'],load(m['_authorization_path'])['phase'])
    require(job in raw['plan']['learning'] and job['job_id'] in a['permitted_job_ids'],'Learning job not authorized')
    from tools.full_rq1_campaign_v3.ledger import replay
    rows=replay(Path(m['output_root'])/'outcomes.jsonl')
    require(sum(r['event']=='START' and r['job_id']==job['job_id'] for r in rows)==1 and
            not any(r['event']=='TERMINAL' and r['job_id']==job['job_id'] for r in rows),'Consumed or absent unique START')


def verify_replay_worker(settings):
    c=settings['authorization_context']['contract'];a=load(settings['authorization_context']['authorization_path'])
    require(c.get('oracle_replay_mode')==MODE and c.get('replay_extension')==extension() and a.get('extension_sha256')==extension() and
            a.get('worker_contracts_sha256',{}).get(settings['source']['canonical_identity'])==digest(c), 'Worker profile contract not approved')
    require(not {'validation','validation_path','validation_labels'}.intersection(c),'Held-out contents in worker contract')
    return True
