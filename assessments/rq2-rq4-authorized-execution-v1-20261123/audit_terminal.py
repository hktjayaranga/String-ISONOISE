"""Final saved-evidence audit. Never launches learning, subjects, fits or retries."""
import hashlib,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[2];H=Path(__file__).resolve().parent
P=R/'assessments/rq2-rq4-finite-continuation-preparation-v1-20261123'
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(n,v):
 with (H/n).open('x') as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
m=read(P/'ORDERED_CAMPAIGN_MANIFEST.json');c=read(P/'OFFICIAL_CAMPAIGN_PENDING.json');admin=Path(m['administrative_output'])
terminal=read(admin/'campaign_terminal.json');qualification=read(admin/'runtime_qualification.json')
assert qualification['status']=='PASS' and all(t['passed'] for t in qualification['tests'])
for p in [P/'ORDERED_CAMPAIGN_MANIFEST.json',P/'OFFICIAL_CAMPAIGN_PENDING.json',P/'ENVIRONMENT_AMENDMENT_PENDING.json',P/'RESEARCHER_AUTHORIZATION_REQUEST.md']:
 assert sha(p)==read(P/'AUTHORIZATION_RECORDING_RECEIPT.json')['approved_hashes'][p.name]
from tools.final_95.authorization import static_check
static_check(c)
index=read(P/'HISTORICAL_INPUT_FINGERPRINTS.json');prefix=read(P/'READINESS_RECEIPT.json')['historical_checkpoint_prefix'];changed=[]
for p,d in index.items():
 if p==prefix['path']:
  data=Path(p).read_bytes();assert hashlib.sha256(data[:prefix['bytes']]).hexdigest()==prefix['sha256']
 elif sha(p)!=d:changed.append(p)
assert not changed,changed
rows=[];details=[];counts=collections.Counter();unstarted=[];unterminal=[]
for u in m['units']:
 folder=Path(u['output']);cp=folder/'completion.json'
 if not folder.exists():unstarted.append(u['unit_id']);continue
 if not cp.exists():unterminal.append(u['unit_id']);continue
 completion=read(cp);counts[completion['status']]+=1
 for f in completion['artifacts']:assert sha(f['path'])==f['sha256']
 result=dict(unit_id=u['unit_id'],order=u['order'],stage=u['stage'],family=u['family'],subject_id=u['subject_id'],rate=u['rate'],seed=u['seed'],status=completion['status'],completion_sha256=sha(cp),worker_wall=completion['execution']['runtime_seconds'],worker_exit_code=completion['execution']['returncode'])
 vr=admin/(u['unit_id']+'.verification.json');process=admin/(u['unit_id']+'.verifier_process.json')
 if completion['status']=='COMPLETED':
  verified=vr.exists() and process.exists() and read(vr)['status']=='PASS' and read(process)['status']=='COMPLETED'
  result['independently_verified']=verified
  if verified:assert read(vr)['completion_sha256']==sha(cp)
  raw=read(folder/'raw_evidence_bundle.json');r=read(folder/'result.json')
  truth={tuple(v['input']):v['label'] for v in raw['clean_training']};flips={tuple(v['input']) for v in raw['corruption_manifest']['selected']};suspicious={tuple(v) for v in raw['predicted_noisy']}
  tp,fp,fn=len(flips&suspicious),len(suspicious-flips),len(flips-suspicious)
  assert (tp,fp,fn)==tuple(r['conditions']['SISON']['detection'][k] for k in ['tp','fp','fn'])
  qc={};corrected={}
  for name in ['SISON','RND']:
   events=[json.loads(l) for l in (folder/(name+'_trusted_calls.jsonl')).read_text().splitlines()]
   started=[v['input'] for v in events if v['event']=='STARTED'];returned=[v['input'] for v in events if v['event']=='RETURNED']
   assert started==returned==raw['queries'][name] and len(events)==2*len(returned)
   assert len({tuple(v) for v in returned})==len(returned)
   qc[name]=len(returned);table={tuple(v['input']):v['label'] for v in raw['conditions'][name]}
   corrected[name]=sum(table[k]==truth[k] for k in flips)
   assert corrected[name]==r['conditions'][name]['corrected_noisy']==len({tuple(v) for v in returned}&flips)
  assert qc['SISON']==qc['RND']
  result.update(tp=tp,fp=fp,fn=fn,queries=qc,corrected=corrected,metrics=r['conditions'],raw_sha256=sha(folder/'raw_evidence_bundle.json'))
 else:
  failure=read(folder/'failed_result.json');assert failure['metrics'] is None
  result['failure']=failure;result['independently_verified']=False
 rows.append(result)
assert not unterminal,unterminal
journal=[json.loads(l) for l in Path(prefix['path']).read_text().splitlines()]
old=read(R/'assessments/rq2-rq4-resumption-audit-v1-20261123/INDEPENDENT_STATUS_AND_ARITHMETIC.json')['units'];oldids={u['unit_id'] for u in old}
assert len(journal)==len({v['unit_id'] for v in journal})==13+len(rows)
assert {v['unit_id'] for v in journal}==oldids|{v['unit_id'] for v in rows}
assert [r['unit_id'] for r in rows]==[u['unit_id'] for u in m['units'][:len(rows)]]
assert {p.name for p in Path(c['output']).iterdir() if p.is_dir()}==oldids|{r['unit_id'] for r in rows}
qualified=read(admin/'runtime_qualification_process.json');assert qualified['status']=='COMPLETED' and qualified['returncode']==0
valid=[r for r in rows if r['independently_verified']]
summary=dict(status='TERMINAL_EVIDENCE_RECONCILED',campaign_terminal=terminal,stage0_status=qualification['status'],stage0_tests=len(qualification['tests']),authorized_units=797,attempted_units=len(rows),terminal_counts=dict(counts),independently_verified_complete_units=len(valid),unstarted_units=len(unstarted),unterminal_units=unterminal,historical_fixed_units_preserved=13,total_fixed_units_executed=13+len(rows),total_fixed_units_verified=13+len(valid),historical_fingerprint_files_unchanged=len(index)-1,checkpoint_prefix_preserved=True,checkpoint_final_sha256=sha(prefix['path']),rq1_repeated=False,independent_validation_executed=False,OG_recovery_executed=False,retries=0,substitutions=0,aggregate_new_verified_descriptive=dict(tp=sum(v['tp'] for v in valid),fp=sum(v['fp'] for v in valid),fn=sum(v['fn'] for v in valid),queries_each=sum(v['queries']['SISON'] for v in valid),SISON_corrected=sum(v['corrected']['SISON'] for v in valid),RND_corrected=sum(v['corrected']['RND'] for v in valid)),units=rows,unstarted_ids=unstarted)
put('TERMINAL_EVIDENCE_AUDIT.json',summary)
print(json.dumps({k:v for k,v in summary.items() if k not in ['units','unstarted_ids']},indent=2))
