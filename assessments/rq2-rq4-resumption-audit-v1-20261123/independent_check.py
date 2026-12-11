"""Saved-record inventory/arithmetic only. Never invokes learners, sources or controllers' CLI."""
import csv, hashlib, json, os, statistics
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
A=ROOT/'assessments/final-experiment-95-v1-20261106'
OLD=ROOT/'assessments/post-12-scientific-decision-v1-20261106'
OUT=ROOT/'results/expanded-fixed-v9/v11/final-selection-95-v1-20261106'
R1=ROOT/'results/rq1-seven-subject-final-v1-20261122'
def read(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(n,v): (HERE/n).write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
def digest(v): return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def table(rows): return {tuple(x['input']):x['label'] for x in rows}
# Enumerate before applying any historical count assertion.
grid=read(A/'unit_manifest_8550_PENDING.json')['units']; ids={u['unit_id'] for u in grid}
assert len(ids)==len(grid)==8550
coords={(u['family'],u['subject_id'],u['rate'],u['seed']) for u in grid}
pkgs=read(A/'accepted_production_dataset_95_PENDING.json')['subjects']
assert coords=={(s['family'],s['subject_id'],r,101*i) for s in pkgs for r in [.05,.1,.2] for i in range(1,31)}
all_dirs=[]; approval_paths=[]; journals=[]
for base,dirs,files in os.walk(ROOT):
    dirs[:]=[d for d in dirs if d not in {'.git','.venv','external','__pycache__','.pytest_cache','.mypy_cache','.ruff_cache'} and Path(base)/d!=HERE]
    for d in dirs:
        if d in ids: all_dirs.append(str(Path(base)/d))
    for f in files:
        if f.endswith('.json') and ('APPROVAL' in f.upper() or 'AUTHORIZATION' in f.upper()): approval_paths.append(Path(base)/f)
        if f=='campaign_checkpoints.jsonl': journals.append(Path(base)/f)
dirs=sorted(p for p in OUT.iterdir() if p.is_dir())
assert set(all_dirs)=={str(p) for p in dirs}, 'Grid identity directory found elsewhere; review separately'
journal=[json.loads(s) for s in (OUT/'campaign_checkpoints.jsonl').read_text().splitlines()]
assert len(journal)==len({u['unit_id'] for u in journal})
assert {r['unit_id'] for r in journal}=={p.name for p in dirs}
for row in journal: assert read(OUT/row['unit_id']/'completion.json')==row
approved=set(); approvals=[]
for p in approval_paths:
    v=read(p)
    if not isinstance(v,dict) or v.get('scope')!='EXPANDED_ARCHIVE_FIXED_EVIDENCE_V11' or not v.get('final_execution_authorized'): continue
    if v.get('bindings',{}).get('unit_manifest',{}).get('sha256')!=sha(A/'unit_manifest_8550_PENDING.json'): continue
    for b in v['bindings'].values(): assert sha(b['path'])==b['sha256']
    for d in v['decisions']:
        assert d['researcher_approval_status']=='APPROVED'
        b=d['human_authorization_evidence']; assert sha(b['path'])==b['sha256']
    bs=[]
    for b in v['batches']:
        assert b['approval_status']=='APPROVED' and sha(b['path'])==b['sha256']
        batch=read(b['path']); bs+=batch['unit_ids']; approved.update(batch['unit_ids'])
    approvals.append(dict(path=str(p),sha256=sha(p),unit_ids=bs,decisions=v['decisions']))
assert approved=={p.name for p in dirs}
rows=[]
first=read(A/'first_batch_95_PENDING.json')['unit_ids'][0]
order=[first]+read(A/'next_finite_batch_12_v1_PENDING.json')['unit_ids']
for uid in order:
    p=OUT/uid; raw=read(p/'raw_evidence_bundle.json'); r=read(p/'result.json'); c=read(p/'completion.json')
    clean=table(raw['clean_training']); flip={tuple(x['input']) for x in raw['corruption_manifest']['selected']}; suspicious={tuple(x) for x in raw['predicted_noisy']}
    assert flip=={x for x,y in table(raw['conditions']['NC']).items() if y!=clean[x]}
    tp,fp,fn=len(flip&suspicious),len(suspicious-flip),len(flip-suspicious)
    precision=tp/(tp+fp) if tp+fp else None; recall=tp/(tp+fn) if tp+fn else None; f1=2*tp/(2*tp+fp+fn) if tp+fn else None
    assert [tp,fp,fn,precision,recall,f1]==[r['conditions']['SISON']['detection'][k] for k in ['tp','fp','fn','precision','recall','f1']]
    q={}; corrected={}; runtime={}; conf={}; recovery={}; truth=table(raw['validation'])
    for method in ['SISON','RND']:
        calls=[json.loads(s) for s in (p/(method+'_trusted_calls.jsonl')).read_text().splitlines()]
        starts=[x for x in calls if x['event']=='STARTED']; returns=[x for x in calls if x['event']=='RETURNED']
        assert len(calls)==2*len(returns) and [x['input'] for x in starts]==[x['input'] for x in returns]==raw['queries'][method]
        qs=[tuple(x['input']) for x in returns]; assert len(qs)==len(set(qs)); q[method]=len(qs)
        assert all(x['label']==clean[tuple(x['input'])] for x in returns)
        after=table(raw['conditions'][method]); corrected[method]=sum(after[x]==clean[x] for x in flip)
        assert corrected[method]==len(set(qs)&flip)==r['conditions'][method]['corrected_noisy']
    assert q['SISON']==q['RND']
    accuracy={}
    for method in ['NC','RND','SISON','FULL']:
        pred=table(raw['validation_predictions'][method]); assert pred.keys()==truth.keys()
        cnt=Counter((truth[x],pred[x]) for x in truth)
        conf[method]={a[0]+b[0]:cnt[a,b] for a in ['Pass','Fail'] for b in ['Pass','Fail']}
        accuracy[method]=sum(truth[x]==pred[x] for x in truth)/len(truth)
        recovery[method]={}
        for label in ['Pass','Fail']:
            t=sum(truth[x]==label==pred[x] for x in truth); f=sum(truth[x]!=label==pred[x] for x in truth); n=sum(pred[x]!=label==truth[x] for x in truth)
            v=dict(tp=t,fp=f,fn=n,precision=t/(t+f) if t+f else None,recall=t/(t+n) if t+n else None,f1=2*t/(2*t+f+n) if t+n else None)
            for k,value in v.items(): assert value==r['conditions'][method]['recovery'][label.upper()][k]
            recovery[method][label]=v
        runtime[method]=r['conditions'][method]['runtime_seconds']
    profile=read(p/'profile_summary.json')
    rows.append(dict(unit_id=uid,phase='FIRST' if uid==first else 'FINITE_12',family=r['family'],subject_id=r['subject_id'],configuration=r['configuration'],rate=r['requested_rate'],seed=r['seed'],tp=tp,fp=fp,fn=fn,precision=precision,recall=recall,f1=f1,queries=q,corrected=corrected,correction_per_query={k:corrected[k]/q[k] if q[k] else None for k in q},detected_tp_per_query=tp/q['SISON'] if q['SISON'] else None,validation_n=len(truth),accuracy=accuracy,recovery=recovery,confusion=conf,runtime=runtime,phase_seconds=profile['phase_seconds'],worker_wall=c['execution']['runtime_seconds'],completion_sha256=sha(p/'completion.json')))
proposal=read(OLD/'MATCHED_36_PROPOSAL_v1.json')
assert read(HERE/'RECONSTRUCTED_MATCHED_36_PROPOSAL.json')==proposal
assert not ({u['unit_id'] for u in proposal['units']}&{p.name for p in dirs})
assert proposal['execution_authorized'] is False
impl=read(A/'controller_implementation_95_PENDING.json'); assert all(sha(x['path'])==x['sha256'] for x in impl)
from tools.final_95.authorization import static_check
try:
    static=static_check(read(A/'final_95_campaign_PENDING.json'))
except ValueError as exc:
    from tools.expanded_v9.common import environment_snapshot
    expected=read(A/'controller_environment_PENDING.json'); actual=environment_snapshot()
    static=dict(status='BLOCKED',reason=str(exc),environment_differences={k:dict(expected=expected[k],actual=actual[k]) for k in expected if expected[k]!=actual[k]},expected_environment=expected,actual_environment=actual)
# RQ1: rehash sealed report and its indexed evidence; tally tables and terminal journal without replaying learning.
rq1_hashes={}
for name in ['ARTIFACT_SHA256.json','EVIDENCE_INPUT_SHA256.json','PROTECTED_INPUT_SHA256.json']:
    index=read(R1/name); mismatches=[]
    for path,expected in index.items():
        target=Path(path) if Path(path).is_absolute() else R1/path
        if sha(target)!=expected: mismatches.append(str(target))
    rq1_hashes[name]=dict(entries=len(index),mismatches=mismatches)
    assert not mismatches,(name,mismatches)
rr=list(csv.DictReader((R1/'tables/completion.csv').open()))
counts={k:sum(int(x[k]) for x in rr) for k in ['planned','attempted','verified','FAILED_LEARNING','FAILED_TIMEOUT','FAILED_VERIFICATION','CAMPAIGN_FATAL','unattempted','separate_historical']}
r1out=ROOT/'data/full-rq1-seven-subject-failure-aware-campaign-v1-001/outcomes.jsonl'
r1journal=[json.loads(s) for s in r1out.read_text().splitlines()]
print('RQ1 journal schema',len(r1journal),list(r1journal[0]))
bs=rows[1:]
summary=dict(counts=dict(planned=len(grid),executed=len(dirs),verified=len(rows),failed=sum(x['status']!='COMPLETED' for x in journal),pending=len(grid)-len(dirs),authorized_historical=len(approved),authorized_unexecuted=len(approved-{p.name for p in dirs})),grid_identity_directories=all_dirs,journal_paths=[str(p) for p in journals],authorization_records_scanned=len(approval_paths),authorizations=approvals,implementation_files_verified=len(impl),static_check=static,matched_proposal_sha256=sha(OLD/'MATCHED_36_PROPOSAL_v1.json'),matched_proposal_reproduced=True,units=rows,batch_totals=dict(tp=sum(x['tp'] for x in bs),fp=sum(x['fp'] for x in bs),fn=sum(x['fn'] for x in bs),queries=sum(x['queries']['SISON'] for x in bs),SISON_corrected=sum(x['corrected']['SISON'] for x in bs),RND_corrected=sum(x['corrected']['RND'] for x in bs),worker_wall=sum(x['worker_wall'] for x in bs),worker_median=statistics.median(x['worker_wall'] for x in bs),worker_max=max(x['worker_wall'] for x in bs),phase_totals={k:sum(x['phase_seconds'].get(k,0) for x in bs) for k in ['SISON','RND','EVALUATION_OD_BUILD']}),rq1=dict(counts=counts,index_checks=rq1_hashes,outcomes_journal_rows=len(r1journal),outcomes_sha256=sha(r1out),audit_receipt=read(R1/'FINAL_AUDIT_RECEIPT.json')))
save('INDEPENDENT_STATUS_AND_ARITHMETIC.json',summary)
print(json.dumps({k:summary[k] for k in ['counts','implementation_files_verified','static_check','batch_totals']},indent=2))
