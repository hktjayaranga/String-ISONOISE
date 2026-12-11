"""Independent continuation reconstruction without source or learning execution."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.ledger import audit_ledger,replay
from tools.full_rq1_campaign_v3.host import verify_snapshot
from tools.full_rq1_oracle_replay_v2.verification import verify_completed
from .profile import MANIFEST,bindings,historical,approved


def verify():
    m,p,r=bindings();old,previous=historical(m);root=Path(m['output_root'])
    require(load(root/'campaign.json')['manifest_sha256']==sha(MANIFEST),'Wrong continuation namespace')
    audit=audit_ledger(m,root);rows=replay(root/'outcomes.jsonl')
    pref=m['plan']['preflight'][0];allowed={j['job_id'] for j in m['plan']['learning']}|{pref['job_id']}
    require(set(audit['started'])<=allowed,'Consumed/out-of-scope learning job executed')
    sessions={}
    for row in (x for x in rows if x['event']=='SESSION_START'):
        folder=root/'sessions'/row['session_id'];a=load(folder/'authorization.json')
        require(row['session_id'] not in sessions and sha(folder/'manifest.json')==sha(MANIFEST) and
                sha(folder/'authorization.json')==row['authorization_sha256'] and a['session_id']==row['session_id'],
                'Continuation session authority/provenance changed')
        approved(a,m,p,r);sessions[row['session_id']]=a
        ready=load(Path(m['host_readiness_root'])/(a['session_id']+'.json'))
        require(ready['status']=='HOST_READY_ONLY' and ready['workloads_executed']==0 and
                ready['manifest_sha256']==sha(MANIFEST) and ready['authorization_sha256']==sha(folder/'authorization.json'),
                'Fresh session readiness not bound to executed authority')
        verify_snapshot(ready['snapshot'],m['host_binding'],p)
        if ready.get('resume_authorization_sha256') is not None:
            record=load(folder/'resume_authorization.json')
            require(sha(folder/'resume_authorization.json')==ready['resume_authorization_sha256'] and
                    record['manifest_sha256']==sha(MANIFEST) and record['session_id']==a['session_id'] and
                    record['status']=='APPROVED_CAMPAIGN_RESUME' and record['researcher_name']==a['researcher_name'] and
                    record['review_date']==a['review_date'] and
                    record['confirmation']==f"I authorize resume session {a['session_id']} from exact checkpoint {record['checkpoint_sha256']}, without retrying any started or terminal job." and
                    row['resume_sha256']==digest(record),'Resume evidence differs')
        else:require(row.get('resume_sha256') is None,'Unexpected resume')
    q=load(bound(m['qualification']));data=load(bound(q['dataset']));train=load(bound(q['training']))
    if pref['job_id'] in audit['terminal']:
        folder=root/'runs'/pref['job_id'];saved=load(folder/'terminal.json')
        require(saved['status']=='VERIFIED_PREFLIGHT' and saved['metadata_import_only'] is True and
                saved['new_source_calls']==0 and saved['qualification_sha256']==m['qualification']['sha256'] and
                load(folder/'preflight_truth.json')==q['preflight_truth'] and
                load(folder/'COHORT_QUALIFICATION_MANIFEST.json')==q and not (folder/'source').exists(),
                'Metadata import attempted to replace source truth')
        imported=load(folder/'qualification_import.json')
        require(imported=={'kind':'IMPORTED_EXISTING_VERIFIED_SOURCE_TRUTH_NO_NEW_SOURCE_EXECUTION',
                'historical_truth':q['historical_source_preflight_truth'],
                'historical_inventory':q['historical_source_preflight_inventory'],
                'new_source_calls':0,'historical_learning_reuse':False},'Metadata import provenance mismatch')
        from tools.full_rq1_ivp_case_study_v1.profile import personal
        personal(folder/'DATASET_ACCEPTANCE_PENDING.json','APPROVED_IVP256_DATASET_ACCEPTANCE','required_confirmation','dataset',q['dataset'])
        personal(folder/'COHORT_ADMISSION_PENDING.json','APPROVED_ONE_SUBJECT_IVP256_COHORT_ONLY','required_confirmation','qualification',m['qualification'])
    good=0;failed=0;cleanup_unverified=[]
    for job in m['plan']['learning']:
        jid=job['job_id'];terminal=audit['terminal'].get(jid)
        if not terminal:continue
        if terminal['status']=='INTERRUPTED_UNVERIFIED':
            require(terminal.get('metrics') is None,'Interrupted run contains metrics')
            failed+=1;cleanup_unverified.append(jid);continue
        folder=root/'runs'/jid;saved=load(folder/'terminal.json')
        require(saved['session_id'] in sessions,'Job lacks separately approved session')
        host_path=folder/'host_receipt.json'
        if host_path.exists():
            h=load(host_path)
            for snapshot in (h['before'],h['after']):verify_snapshot(snapshot,m['host_binding'],p)
        else:cleanup_unverified.append(jid)
        if terminal['status']!='VERIFIED':
            require(saved.get('metrics') is None,'Failed run has scientific metrics');failed+=1;continue
        require(host_path.exists(),'Verified run has no cleanup evidence')
        for role in ('buggy','golden'):
            require(sha(folder/'source'/(role+'.py'))==q['subject'][role+'_sha256'],'Private source hash changed')
        expected={
            'worker':[m['python_path'],'-m','tools.full_rq1_oracle_replay_v2.worker',str(folder/'worker_settings.json')],
            'evaluation':[m['python_path'],'-m','tools.full_rq1_oracle_replay_v2.evaluation','--dataset',q['dataset']['path'],
                          '--graph',str(folder/'worker_output/complete_oracle.json'),'--output',str(folder/'held_out_evaluation'),
                          '--arity','1','--allowed',q['subject']['allowed_characters']],
            'verification':[m['python_path'],'-m','tools.full_rq1_oracle_replay_v2.verify_run','--manifest',str(MANIFEST),'--job-id',jid]}
        for kind,wall in (('worker',900),('evaluation',120),('verification',120)):
            proc=load(folder/(kind+'_process_receipt.json'))
            require(proc['argv']==expected[kind] and proc['returncode']==0 and not proc['timed_out'] and
                    not proc['output_cap_hit'] and proc['resource_stop'] is None and proc['wall_limit_seconds']==wall and
                    proc['cgroup_path']==m['host_binding']['leaf_cgroups']['worker' if kind=='worker' else 'evaluation'],
                    'Native replay process command/resource outcome differs')
            for stream in ('stdout','stderr'):require(sha(proc[stream+'_path'])==proc[stream+'_sha256'],'Raw process stream changed')
        from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
        certificate=load(bound(q['certificate']))
        pairs=[load(path) for path in sorted((folder/'source/calls').glob('*/pair_result.json'))]
        require(all(contains(row['input'],certificate['language']) for row in pairs),'Native support certificate violated')
        require(load(folder/'native_support_runtime_reconciliation.json')=={'pairs':len(pairs),'all_within_certificate':True,
                'maximum_query_length':max((len(row['input'][0]) for row in pairs),default=0)},'Runtime support reconciliation differs')
        f=q['preflight_truth']['protected_by_seed'][str(job['seed'])]
        check=verify_completed(folder,job,q['subject'],data,train,f)
        require(load(folder/'independent_verification.json')==check and all(saved[k]==v for k,v in check.items()),
                'Independent scientific reconstruction differs from worker terminal')
        good+=1
    learning_ids={j['job_id'] for j in m['plan']['learning']}
    stranded=learning_ids.intersection(audit['started'])-set(audit['terminal'])
    attempted=len(learning_ids.intersection(audit['started']))
    terminals=dict(previous['terminal'],**audit['terminal'])
    from tools.full_rq1_oracle_replay_v2.admission import intent
    release=load(bound(intent()['source_full_release']))
    pairs=sum(terminals.get(c['clean_job_id'],{}).get('status')=='VERIFIED' and
              terminals.get(c['noisy_job_id'],{}).get('status')=='VERIFIED' for c in release['comparisons'])
    return {'status':'IVP256_CONTINUATION_EVIDENCE_RECONCILED','intended_learning_runs':120,
            'new_attempted_learning_runs':attempted,'new_verified_learning_runs':good,
            'new_failed_learning_runs':failed+len(stranded),'new_unattempted_learning_runs':80-attempted,
            'attempted_learning_runs':40+attempted,'verified_learning_runs':38+good,
            'failed_learning_runs':2+failed+len(stranded),'unattempted_learning_runs':80-attempted,
            'complete_paired_comparisons':pairs,'intended_paired_comparisons':90,
            'stranded_job_ids':sorted(stranded),'cleanup_unverified_job_ids':cleanup_unverified,
            'all_80_new_runs_verified':good==80 and failed==0 and not stranded and not cleanup_unverified,
            'all_120_runs_successful':False,'checkpoint_sha256':sha(root/'outcomes.jsonl')}
