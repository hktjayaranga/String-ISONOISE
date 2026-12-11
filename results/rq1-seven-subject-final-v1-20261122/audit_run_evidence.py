"""Independent audit with shared immutable manifest checks once, raw gates per run.

Uses unchanged scientific verifier functions. No patches/mocks, source calls,
learning or historical writes. Rehashes shared inputs at the end. This avoids
revalidating the entire nine-subject qualification corpus for every oracle.
"""
import hashlib
import json
import time
import traceback
from pathlib import Path
from collections import Counter

from tools.full_rq1_campaign_v3.common import load, bound, sha, inventory
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_campaign_v3.manifest import job_id
from tools.full_rq1_seven_subject_v1.admission import verify_replay_manifest
from tools.full_rq1_seven_subject_v1.verification import verify_completed, verify_local_failure
from tools.full_rq1_seven_subject_fatal_v3.admission import future_jobs, worker_gate, SEAL
from tools.full_rq1_seven_subject_fatal_v3.verification import finalized_proof
from tools.full_rq1_nine_subject_v3.certificates import contains
from tools.full_rq1_stage_c3_v1.verification import verify_event_log
from tools.full_rq1_nine_subject_v1.analysis import analyse
from tools.full_rq1_seven_subject_v1.analysis import completion

ROOT=Path.cwd()
O=Path(__file__).resolve().parent
MF=ROOT/'assessments/full-rq1-seven-subject-implementation-v1-20261120/LEARNING_MANIFEST_PENDING.json'


def main():
    before=time.monotonic()
    m=load(MF);verify_replay_manifest(m)
    print('Shared immutable campaign/source/qualification admission PASS',flush=True)
    root=Path(m['output_root']);ledger=audit_ledger(m,root)
    assert ledger['checkpoint_sha256']=='4366f9e7c43b988edcfcab02e92dfcd7a553f6111807935d91ef1b42f0cba4f4'
    print('All raw run inventories and hash-chained terminal bindings PASS',flush=True)
    subjects={s['canonical_identity']:s for s in m['subjects']}
    cert=load(bound(m['certificate']))['subjects']
    caches={}
    for sid,s in subjects.items():
        pref=root/'runs'/job_id(sid,0,'PREFLIGHT')
        assert load(pref/'file_inventory.json')==inventory(pref)
        caches[sid]=(load(bound(s['validation'])),load(bound(s['training'])),load(pref/'preflight_truth.json'))
    future={j['job_id'] for j in future_jobs()};terms={};proofs=[]
    for n,j in enumerate(m['plan']['learning'],1):
        jid=j['job_id'];s=subjects[j['subject']];run=root/'runs'/jid;t=load(run/'terminal.json')
        assert jid in ledger['terminal'] and t['job']==j
        if jid in future:worker_gate(run/'worker_settings.json',SEAL,inflight=False)
        if t['status']=='VERIFIED':
            val,train,truth=caches[j['subject']]
            f=truth['protected_by_seed'][str(j['seed'])]
            v=verify_completed(run,j,s,val,train,f,check_inventory=False)
            assert all(v[k]==t[k] for k in ['metrics','noise','queries'])
            # Exact remaining per-run support assertions in the frozen verify_job wrapper.
            assert all(contains(load(p)['input'],cert[j['subject']]) for p in (run/'source/calls').glob('*/pair_result.json'))
            events=verify_event_log(run/'worker_output/query_events.jsonl',set(load(run/'worker_settings.json')['split']['validation_input_sha256']))['rows']
            assert all(contains(r['input'],cert[j['subject']]) for r in events if r['event']=='QUERY_INPUT')
            gate='COMPLETE_ORACLE_RAW_SOURCE_NOISE_QUERY_GRAPH_NATIVE_RNG_AND_PREDICTION_REPLAY'
        elif t.get('failure_category')=='NATIVE_CHARACTERFUZZ_ZERO_ITERATION':
            assert jid in future
            v=finalized_proof(run,j,s,m)
            assert t['metrics'] is None and t['failure_verification']==v and t['noise']==v['noise'] and t['queries']==v['queries']
            gate='PROSPECTIVE_EXACT_NATIVE_FINGERPRINT_RAW_PROOF'
        elif t['status']=='CAMPAIGN_FATAL':
            old=load(O/'ADDITIONAL_PROVENANCE_AUDIT.json')['historical_fatal']
            assert old['job_id']==jid and old['status_unchanged']=='CAMPAIGN_FATAL' and t['metrics'] is None
            gate='SEPARATE_HISTORICAL_IMMUTABLE_FATAL_TRACE_AUDIT_NO_RECLASSIFICATION'
        else:
            v=verify_local_failure(run,j,s,m)
            assert t['metrics'] is None
            gate='LOCAL_RAW_UNDEFINED_QUERY_OR_TIMEOUT_PROOF'
        terms[jid]=t
        proofs.append({'job_id':jid,'status':t['status'],'gate':gate,'terminal_sha256':sha(run/'terminal.json'),'inventory_sha256':sha(run/'file_inventory.json')})
        if n%25==0:print('Independent raw run gates:',n,'/832',flush=True)
    counts={sid:{k:sum(r['label']==k for r in caches[sid][0]['validation']) for k in ['PASS','FAIL']} for sid in subjects}
    result=analyse(m['plan']['learning'],terms,counts,{sid:s['validation']['sha256'] for sid,s in subjects.items()})
    result['completion']=completion(m['plan']['learning'],terms)
    saved=load(O/'recomputed_analysis.json')
    assert result['subjects']==saved['frozen_analysis']['subjects'] and result['completion']==saved['completion']
    for name in ['PROTECTED_INPUT_SHA256.json','EVIDENCE_INPUT_SHA256.json']:
        for p,h in load(O/name).items():assert sha(p)==h,p
    receipt={'status':'ALL_832_RAW_RUN_GATES_INDEPENDENTLY_RECONSTRUCTED','checkpoint_sha256':ledger['checkpoint_sha256'],
             'terminal_counts':dict(Counter(t['status'] for t in terms.values())),
             'gates':dict(Counter(p['gate'] for p in proofs)), 'per_run_proofs':proofs,
             'scientific_verifier_code_changed':False,'shared_global_checks':'Executed once against immutable manifest; all shared bindings rehashed at end.',
             'equivalence':'Same verify_completed/finalized_proof/verify_local_failure and per-job support assertions as frozen reconcile; no monkeypatch or disabled assertions.',
             'seconds':time.monotonic()-before,'learning_or_source_calls':0}
    with (O/'INDEPENDENT_RUN_LEVEL_AUDIT.json').open('x') as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({k:v for k,v in receipt.items() if k!='per_run_proofs'}),flush=True)


if __name__=='__main__':
    try:main()
    except Exception as exc:
        with (O/'RUN_LEVEL_AUDIT_FAILURE.json').open('x') as f:json.dump({'type':type(exc).__name__,'reason':str(exc),'traceback':traceback.format_exc()},f,indent=2)
        raise
