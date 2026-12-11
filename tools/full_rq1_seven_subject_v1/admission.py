"""Separate approvals for the exact accepted subset; no old phase authority transfers."""
import re
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load,bound,sha,digest,require,implementation
from tools.full_rq1_campaign_v3.manifest import validate_policy
from .scope import MODE,extension,inputs,decisions,grid,check_dependencies,B

def execution_confirmation(phase,h):
    require(phase in {'PILOT','FULL'},'Subset has learning phases only')
    return f'I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {h}; no automatic retry or scientific changes.'

def resource_confirmation(phase,h):
    return f'I approve the exact resource policy {h} for {phase} only.'

def verify_replay_manifest(m,*,require_gates=True):
    from .manifest import validate
    validate(m);check_dependencies(m)
    from tools.full_rq1_nine_subject_v3.admission import verify_replay_manifest as verify_parent
    verify_parent(load(bound(m['qualification_manifest'])))
    from .verification import accepted_subject
    cert=load(bound(m['certificate']))
    for s in m['subjects']:accepted_subject(s,cert['subjects'][s['canonical_identity']])
    if require_gates:
        from .controller import regression_verify
        receipt=load(m['focused_regression']['receipt_path'])
        require(receipt==regression_verify() and receipt['all_passed'] is True and receipt['extension_sha256']==extension(),
                'New focused adapter regressions not independently reconciled')
    return True

def permitted(m,phase):
    require(phase in {'PILOT','FULL'},'Subset phase not supported')
    pilot=set(m['plan']['pilot_job_ids'])
    return ([j['job_id'] for j in m['plan']['preflight']]+list(m['plan']['pilot_job_ids']) if phase=='PILOT' else
            [j['job_id'] for j in m['plan']['learning'] if j['job_id'] not in pilot])

def authorize(manifest_path,auth_path,phase):
    m=load(manifest_path);a=load(auth_path);verify_replay_manifest(m);p=load(bound(m['resource_policy']));validate_policy(p)
    require(phase in {'PILOT','FULL'} and a.get('status')=='APPROVED_CAMPAIGN_PHASE' and a.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and a.get('phase')==phase and
            a.get('manifest_sha256')==sha(manifest_path) and a.get('resource_policy_sha256')==m['resource_policy']['sha256'] and
            a.get('confirmation')==execution_confirmation(phase,sha(manifest_path)) and
            a.get('resource_confirmation')==resource_confirmation(phase,m['resource_policy']['sha256']) and a.get('host_setup_authorized') is True,
            'Separate exact PILOT/FULL execution and resource approvals pending')
    require(a.get('extension_sha256')==extension() and a.get('implementation_list_sha256')==digest(implementation()) and
            a.get('output_root')==m['output_root'] and a.get('permitted_job_ids')==permitted(m,phase) and
            a.get('no_automatic_retry') is True and a.get('concurrency')==1 and a.get('metadata_import_only_approved') is True and
            a.get('worker_contracts_sha256')=={k:digest(v) for k,v in m['worker_contracts'].items()},'Subset schedule/worker bindings changed')
    require(re.fullmatch(r'session-seven-[a-z0-9-]+',a.get('session_id','')) and type(a.get('session_job_limit')) is int and
            a['session_job_limit']==len(a['permitted_job_ids']) and type(a.get('session_wall_seconds')) is int and
            a['session_wall_seconds']==(72000 if phase=='PILOT' else 4500*816),'Finite phase session limits changed')
    if phase=='FULL':
        from .verification import pilot_go
        pilot_go(m,load(bound(a['pilot_go'])),sha(manifest_path))
        require(a.get('previous_checkpoint_sha256')==load(bound(a['pilot_go']))['checkpoint_sha256'],'FULL checkpoint binding absent')
    return m,a,p

def verify_execution_authority(m,job):
    raw,a,p=authorize(m['_manifest_path'],m['_authorization_path'],load(m['_authorization_path'])['phase'])
    require(job in raw['plan']['learning'] and job['job_id'] in a['permitted_job_ids'],'Consumed, substituted or unauthorized learning job')
    from tools.full_rq1_campaign_v3.ledger import replay
    rows=replay(Path(m['output_root'])/'outcomes.jsonl')
    require(sum(r['event']=='START' and r['job_id']==job['job_id'] for r in rows)==1 and
            not any(r['event']=='TERMINAL' and r['job_id']==job['job_id'] for r in rows),'Consumed or missing unique START')

def verify_replay_worker(settings):
    c=settings['authorization_context']['contract'];a=load(settings['authorization_context']['authorization_path'])
    require(c.get('oracle_replay_mode')==MODE and c.get('replay_extension')==extension() and a.get('extension_sha256')==extension() and
            a.get('worker_contracts_sha256',{}).get(settings['source']['canonical_identity'])==digest(c),'Subset worker replay contract not approved')
    require(not {'validation','validation_path','validation_labels'}.intersection(c),'Held-out path/labels in worker contract')
    return True
