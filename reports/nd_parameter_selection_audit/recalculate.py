#!/usr/bin/env python3
"""Read-only reconstruction of saved Stage 5 units; writes audit outputs only."""
import json,csv,hashlib,statistics,collections,pathlib,math
from fractions import Fraction
P=pathlib.Path('results/stage5/g2f600/revised-benchmark-timeout-pilot')
OUT=pathlib.Path('reports/nd_parameter_selection_audit')
plan=json.loads((P/'experiment-plan.json').read_text()); report=json.loads((P/'selection-report.json').read_text()); rows=[]; errors=[]; keys=collections.Counter(); manifests=collections.defaultdict(set)
def load(p): return json.loads(p.read_text())
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def metric(p,t,universe):
 tp=len(p&t); fp=len(p-t); fn=len(t-p); tn=len(universe-(p|t)); pr=tp/(tp+fp) if tp+fp else 0.; re=tp/(tp+fn) if tp+fn else 0.; f=2*pr*re/(pr+re) if pr+re else 0.; acc=(tp+tn)/len(universe) if universe else 0.
 return dict(tp=tp,fp=fp,fn=fn,tn=tn,precision=pr,recall=re,f1=f,accuracy=acc)
for u in plan['units']:
 k=(u['N'],u['D'],u['subject_key'],u['rate'],u['seed']); keys[k]+=1; d=pathlib.Path(u['unit_output'])
 try:
  rec=load(d/'receipt.json'); result=load(d/'result.json'); settings=load(d/'settings.json'); trace=load(d/'trace.json'); corr=load(d/'confirmed_noise.json'); rnd=load(d/'random_selected.json'); mpath=pathlib.Path(rec['noise_manifest']); m=load(mpath)
  for name,sha in rec['artifacts'].items():
   if digest(d/name)!=sha: errors.append((k,'artifact '+name))
  if digest(mpath)!=rec['noise_sha256']: errors.append((k,'noise digest'))
  if any(settings[x]!=u[x] for x in ('N','D','subject_key','rate','seed')) or rec['worker_exit_code']!=0 or result['outcome']!='completed': errors.append((k,'settings/outcome'))
  universe={tuple(x) for x in m['eligible']}; truth={tuple(x['input']) for x in m['selected']}; sus={tuple(x) for x in sum((x['suspicious'] for x in trace),[])}; corrected={tuple(x['input']) for x in corr}; randomset={tuple(x) for x in rnd}
  if not truth<=universe or not sus<=universe or not corrected<=universe: errors.append((k,'set outside universe'))
  det=metric(sus,truth,universe); cor=metric(corrected,truth,universe)
  for name in ('precision','recall','f1','tp','fp','fn'):
   if abs(det[name]-result['detection'][name])>1e-12: errors.append((k,'detection '+name))
  q=result['query']['SISON']['trusted_relabelling_queries']; qr=result['query']['RND']['trusted_relabelling_queries'];
  if q!=qr or q!=len(randomset) or len(corrected)!=result['query']['SISON']['confirmed_noisy_labels'] or len(randomset&truth)!=result['query']['RND']['confirmed_noisy_labels']: errors.append((k,'query'))
  if any(not (0<=v<=u['N']) for it in trace for v in it['scores'].values()): errors.append((k,'score bounds'))
  manifests[k[2:]].add(rec['noise_sha256'])
  rows.append(dict(k=k,det=det,cor=cor,q=q,rnd=len(randomset&truth),syield=len(corrected)/q if q else 0.,ryield=len(randomset&truth)/q if q else 0.,runtime=result['runtime_seconds'],noise=len(truth),universe=len(universe),family=u['subject_key'].split(':')[0]))
 except Exception as e: errors.append((k,repr(e)))
print('plan',len(plan['units']),'read',len(rows),'duplicate keys',sum(v-1 for v in keys.values()),'errors',len(errors),'manifest conflicts',sum(len(v)!=1 for v in manifests.values())); print('examples',errors[:5]); assert not errors and len(rows)==2700 and len(keys)==2700 and all(len(x)==1 for x in manifests.values())
configs=sorted({r['k'][:2] for r in rows}); cases=sorted({r['k'][2:] for r in rows}); subjects=sorted({x[0] for x in cases}); rates=sorted({x[1] for x in cases}); seeds=sorted({x[2] for x in cases}); assert len(configs)==25 and len(cases)==108 and len(subjects)==12
by={c:[r for r in rows if r['k'][:2]==c] for c in configs}; assert all({r['k'][2:] for r in v}==set(cases) for v in by.values())
def mean(v): return statistics.mean(v)
def get(r,name):
 if name in ('precision','recall','f1','accuracy','tp','fp','fn','tn'): return r['det'][name]
 if name.startswith('cor_'): return r['cor'][name[4:]]
 return r[name]
def balanced(rr,name):
 ss=sorted({r['k'][2] for r in rr}); return mean([mean([mean([get(r,name) for r in rr if r['k'][2]==s and r['k'][3]==rate]) for rate in sorted({r['k'][3] for r in rr if r['k'][2]==s})]) for s in ss])
def choose(group):
 vals={c:(balanced(rr,'f1'),balanced(rr,'q')) for c,rr in group.items()}; best=max(a for a,b in vals.values()); near=[c for c in vals if best-vals[c][0]<=.01+1e-14]; minq=min(vals[c][1] for c in near); return sorted(c for c in near if abs(vals[c][1]-minq)<1e-12),vals
winner,vals=choose(by); print('winner',winner)
ranking=sorted(configs,key=lambda c:(-vals[c][0],c)); near=sorted([c for c in configs if max(v[0] for v in vals.values())-vals[c][0]<=.01],key=lambda c:vals[c][1]); print('near',near)
for name in ['precision','recall','f1','cor_f1','syield']:
 best=max(configs,key=lambda c:balanced(by[c],name)); print('best',name,best,balanced(by[best],name))
print('fastest',min(configs,key=lambda c:balanced(by[c],'runtime')))
with (OUT/'all_configurations_verified.csv').open('w',newline='') as f:
 w=csv.writer(f); w.writerow(['N','D','min_disagreements','min_proportion','planned','completed','valid_checked','matched','eligibility','detection_precision','detection_recall','detection_f1','detection_accuracy','tp_total','fp_total','fn_total','tn_total','correction_precision','correction_recall','correction_f1','corrected_total','remaining_total','sison_queries_total','sison_confirmations_per_query_mean','random_confirmations_per_query_mean','unnecessary_queries_total','runtime_mean_seconds','f1_rank','near_tie_query_rank','selection_status','verification_status','source'])
 for c in configs:
  rr=by[c]; b=lambda x:balanced(rr,x); saved=next(x for x in report['matched_ranking'] if (x['N'],x['D'])==c)
  assert all(abs(b(k)-saved['balanced_detection'][k])<1e-12 for k in ('precision','recall','f1'))
  w.writerow([*c,c[1]+1,(c[1]+1)/c[0],108,len(rr),len(rr),len(cases),'eligible',b('precision'),b('recall'),b('f1'),b('accuracy'),*[sum(r['det'][k] for r in rr) for k in ('tp','fp','fn','tn')],b('cor_precision'),b('cor_recall'),b('cor_f1'),sum(r['cor']['tp'] for r in rr),sum(r['cor']['fn'] for r in rr),sum(r['q'] for r in rr),b('syield'),b('ryield'),sum(r['q']-r['cor']['tp'] for r in rr),b('runtime'),ranking.index(c)+1,near.index(c)+1 if c in near else '', 'selected' if c==(30,22) else '', 'receipt and raw set arithmetic checked; no refitting',str(P/'experiment-plan.json')])
print('LOSO')
for s in subjects:
 group={c:[r for r in rr if r['k'][2]!=s] for c,rr in by.items()}; w,_=choose(group); print(s,w)
print('leave-rate')
for rate in rates:
 group={c:[r for r in rr if r['k'][3]!=rate] for c,rr in by.items()}; w,_=choose(group); print(rate,w)
print('leave-seed')
for seed in seeds:
 group={c:[r for r in rr if r['k'][4]!=seed] for c,rr in by.items()}; w,_=choose(group); print(seed,w)
print('subject-rate selected')
for s in subjects:
 rr=[r for r in by[(30,22)] if r['k'][2]==s]; print(s,round(mean(r['det']['f1'] for r in rr),6))
for rate in rates:
 rr=[r for r in by[(30,22)] if r['k'][3]==rate]; print('rate',rate,'f1',mean(r['det']['f1'] for r in rr),'recall',mean(r['det']['recall'] for r in rr))
print('median case F1 selected',statistics.median(r['det']['f1'] for r in by[(30,22)]))
families=sorted({r['family'] for r in rows}); famvals={c:mean([mean([r['det']['f1'] for r in by[c] if r['family']==fam]) for fam in families]) for c in configs}; print('families',families,'best',max(famvals,key=famvals.get),'selected',famvals[(30,22)],'bestvalue',max(famvals.values()))
