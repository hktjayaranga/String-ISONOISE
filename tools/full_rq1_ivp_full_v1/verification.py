"""Independent existing-evidence and full grammar/DFA/query/prediction reconciliation."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.ledger import audit_ledger,replay
from tools.full_rq1_campaign_v3.manifest import job_id
from tools.full_rq1_campaign_v3.verification import verify_completed
from tools.full_rq1_campaign_v3.host import verify_snapshot
from tools.full_rq1_ivp_case_study_v1.profile import bindings,qualification,A,SUBJECT


def verify():
    m,p=bindings();q,data,train,_=qualification();root=Path(m['output_root'])
    require(load(root/'campaign.json')['manifest_sha256']==sha(A/'PILOT_MANIFEST_PENDING.json'),'Campaign binding changed')
    audit=audit_ledger(m,root);rows=replay(root/'outcomes.jsonl')
    from .profile import approved_records
    for session_row in (row for row in rows if row['event']=='SESSION_START' and row.get('phase')=='FULL'):
        session=root/'sessions'/session_row['session_id']
        saved_auth=load(session/'authorization.json')
        require(sha(session/'manifest.json')==sha(A/'PILOT_MANIFEST_PENDING.json') and
                sha(session/'authorization.json')==session_row['authorization_sha256'] and
                saved_auth['session_id']==session_row['session_id'], 'FULL session authority/provenance changed')
        approved_records(saved_auth,m,p)
    metadata_id=job_id(SUBJECT,0,'PREFLIGHT');meta=root/'runs'/metadata_id
    terminals=audit['terminal'];verified=0;failures=0
    if metadata_id in terminals:
        terminal=load(meta/'terminal.json')
        if terminal['status']!='VERIFIED_PREFLIGHT':
            require(terminal.get('metrics') is None,'Failed qualification import has metrics')
            return {'status':'INCOMPLETE_PILOT_RECONCILED','attempted_learning_runs':0,
                    'verified_learning_runs':0,'failed_learning_runs':0,'unattempted_learning_runs':4,
                    'reason':'QUALIFICATION_IMPORT_FAILED','technical_GO_candidate':False,
                    'GO_approved':False,'FULL_authorized':False,'checkpoint_sha256':sha(root/'outcomes.jsonl')}
        from tools.full_rq1_ivp_case_study_v1.profile import personal
        personal(meta/'DATASET_ACCEPTANCE_PENDING.json','APPROVED_IVP256_DATASET_ACCEPTANCE',
                 'required_confirmation','dataset',q['dataset'])
        personal(meta/'COHORT_ADMISSION_PENDING.json','APPROVED_ONE_SUBJECT_IVP256_COHORT_ONLY',
                 'required_confirmation','qualification',m['qualification'])
        require(terminal['metadata_import_only'] is True and terminal['new_source_calls']==0 and
                load(meta/'preflight_truth.json')==q['preflight_truth'] and
                load(meta/'COHORT_QUALIFICATION_MANIFEST.json')==q,
                'Metadata import cannot claim a new source execution')
        imported=load(meta/'qualification_import.json')
        require(imported['historical_truth']==q['historical_source_preflight_truth'] and
                imported['historical_inventory']==q['historical_source_preflight_inventory'] and
                imported['new_source_calls']==0 and imported['historical_learning_reuse'] is False,
                'Imported qualification provenance differs')
    allowed={j['job_id'] for j in m['plan']['learning']}|{metadata_id}
    require(set(audit['started'])<=allowed,'Out-of-grid execution')
    for job in m['plan']['learning']:
        if job['job_id'] not in terminals:continue
        folder=root/'runs'/job['job_id']
        if terminals[job['job_id']]['status']=='INTERRUPTED_UNVERIFIED':
            failures+=1;continue
        terminal=load(folder/'terminal.json')
        if terminal['status'] in {'CAMPAIGN_FATAL','INTERRUPTED_INCOMPLETE'}:
            require(terminal.get('metrics') is None,'Incomplete metrics must be null');failures+=1;continue
        host=load(folder/'host_receipt.json')
        for snap in (host['before'],host['after']):verify_snapshot(snap,m['host_binding'],p)
        if terminal['status']!='VERIFIED':
            require(terminal.get('metrics') is None,'Incomplete metrics must be null');failures+=1;continue
        for role in ('buggy','golden'):
            require(sha(folder/'source'/(role+'.py'))==q['subject'][role+'_sha256'],'Private program changed')
        for kind,wall in (('worker',900),('evaluation',120),('verification',120)):
            proc=load(folder/(kind+'_process_receipt.json'))
            require(proc['returncode']==0 and not proc['timed_out'] and not proc['output_cap_hit'] and
                    proc['resource_stop'] is None and proc['wall_limit_seconds']==wall and
                    proc['cgroup_path']==m['host_binding']['leaf_cgroups']['worker' if kind=='worker' else 'evaluation'] and
                    proc['argv'][0]==m['python_path'],'Learning/evaluation/verifier process not reconciled')
            for stream in ('stdout','stderr'):require(sha(proc[stream+'_path'])==proc[stream+'_sha256'],'Process stream changed')
        from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
        certificate=load(q['certificate']['path'])
        pair_rows=[load(path) for path in sorted((folder/'source/calls').glob('*/pair_result.json'))]
        require(all(contains(row['input'],certificate['language']) for row in pair_rows), 'Runtime support proof violated')
        proof=load(folder/'native_support_runtime_reconciliation.json')
        require(proof=={'pairs':len(pair_rows),'all_within_certificate':True,
                'maximum_query_length':max((len(row['input'][0]) for row in pair_rows),default=0)},
                'Per-run source-support reconciliation differs')
        check=verify_completed(folder,job,q['subject'],data,train,['(('])
        require(all(terminal[k]==v for k,v in check.items()),'Independent completed scientific result differs')
        verified+=1
    stranded={r['job_id'] for r in rows if r['event']=='START' and r['job_id'] not in terminals and r['job_id']!=metadata_id}
    failures+=len(stranded)
    learning={j['job_id'] for j in m['plan']['learning']}
    attempted=learning.intersection(audit['started'])
    complete_pairs=sum(terminals.get(c['clean_job_id'],{}).get('status')=='VERIFIED' and
                       terminals.get(c['noisy_job_id'],{}).get('status')=='VERIFIED'
                       for c in load(__import__('tools.full_rq1_ivp_full_v1.profile',fromlist=['RELEASE']).RELEASE)['comparisons'])
    return {'status':'IVP256_FULL_EVIDENCE_RECONCILED','intended_learning_runs':120,
            'attempted_learning_runs':len(attempted),'verified_learning_runs':verified,
            'failed_learning_runs':failures,'unattempted_learning_runs':120-len(attempted),
            'complete_paired_comparisons':complete_pairs,'intended_paired_comparisons':90,
            'checkpoint_sha256':sha(root/'outcomes.jsonl'),
            'stranded_job_ids':sorted(stranded),'complete':verified==120 and failures==0 and complete_pairs==90}
