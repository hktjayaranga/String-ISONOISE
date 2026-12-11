"""One prospective alternative split-discovery test; never modifies an old split."""
import json,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(OUT))
from run_checks import *
from tools.expanded_v11.supervision import run

def main():
 records=[json.loads(l) for l in (OUT/'additional_checks.jsonl').read_text().splitlines()]
 targets=[r for r in records if any('VALIDATION_LEAKAGE_BLOCKED_BEFORE_EXECUTION' in str(v.get('result')) for v in r.get('stages',{}).values())]
 save('alternative_split_discovery_plan_BEFORE_EXECUTION.json',dict(status='DISPOSABLE_POLICY_TEST_NOT_APPROVED',subjects=[r['subject'] for r in targets],seed=17,max_learning_seconds=60,rule='One complete original Grammar2Fix query-discovery trajectory on the original training mirror. Disclose that historical held-out identities queried in discovery lose validation status. Freeze remaining original validation identities before a separate clean confirmation; never move a removed original validation row into the original training suite. Must retain both held-out classes. Do not filter or replace any learner query. No label/model-performance acceptance threshold. Production requires D2/D6 approval.'))
 for i,prior in enumerate(targets):
  old=Path(prior['folder']);r=read(old/'learn_request.json');s=r['subject'];spl=r['split'];folder=OUT/'disposable'/('split-discovery-%02d'%i);folder.mkdir(parents=True,exist_ok=False)
  req=dict(r,output=str(folder));reports={}
  for stage,seconds in [('prepare',30),('build',90),('discover',60)]:
   p=folder/(stage+'_request.json');p.write_text(json.dumps(dict(req,stage_seconds=seconds),indent=2)+'\n')
   report=run([str(ROOT/'.venv/bin/python'),str(OUT/'engineering.py'),str(p),stage],folder/(stage+'.log'),seconds)
   report['result']=read(folder/(stage+'_result.json')) if (folder/(stage+'_result.json')).exists() else None;reports[stage]=report
   if report['status']!='COMPLETED':break
  result=dict(subject=prior['subject'],status='UNRESOLVED_DISCOVERY',folder=str(folder),stages=reports)
  if len(reports)==3 and reports['discover']['status']=='COMPLETED':
   from string_isonoise.grammar2fix.evidence_loader import load_evidence
   e=load_evidence(folder/'evidence');queries=set(e.T)
   removed=[c for c in spl['validation'] if source_input(c) in queries];amended=dict(spl,validation=[c for c in spl['validation'] if source_input(c) not in queries]);amended['validation_labels']=dict(Counter(c['label'] for c in amended['validation']))
   save('disposable/split-discovery-%02d/amendment_FROZEN_BEFORE_CONFIRMATION.json'%i,dict(split=amended,removed=removed,query_identities_sha256=digest(sorted(queries)),policy_approval='PENDING'))
   if set(amended['validation_labels'])=={'PASS','FAIL'}:
    result['confirmation']=stages(s,amended,OUT/'disposable'/('split-confirmation-%02d'%i),compiler=r['compiler']);result['status']=result['confirmation']['status']
   else:result['status']='UNRESOLVED_HELDOUT_CLASS_SUPPORT'
  append(OUT/'split_discovery_results.jsonl',result);print(json.dumps(dict(subject=prior['subject'],status=result['status'])),flush=True)
if __name__=='__main__':main()
