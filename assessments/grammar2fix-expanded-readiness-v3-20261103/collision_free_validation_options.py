#!/usr/bin/env python3
"""Feasibility only: count original held-out classes remaining after evidence collisions."""
import json,sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
def main():
 splits={(x['benchmark_family'],x['subject_identifier']):x for x in json.loads((OUT/'prospective_train_validation_splits.json').read_text())['subjects']}
 amendment=OUT/'quix_ivp_prospective_split_amendment.json'
 if amendment.exists():splits['QuixBugs','is_valid_parenthesization']=json.loads(amendment.read_text())
 audit=json.loads((OUT/'expanded_noise_preflight_audit.json').read_text());out=[]
 for x in audit:
  if x['clean_run_outcome']!='EVIDENCE_LOADED':continue
  fam,sid=x['benchmark_family'],x['subject_identifier']
  sp=splits[fam,sid]
  e=load_evidence(Path(x['evidence_path']))
  old=sp['validation'];unused=[];collided=[]
  for case in old:
   value=tuple(case['input_components']) if fam=='QuixBugs' else (Path(case['input_path']).read_text().rstrip('\n'),)
   (collided if value in e.T else unused).append(case)
  remaining=Counter(z['label'] for z in unused)
  out.append({'benchmark_family':fam,'subject_identifier':sid,
              'original_validation_count':len(old),'collision_count':len(collided),
              'collision_input_sha256':[z['canonical_input_sha256'] for z in collided],
              'unused_validation_count':len(unused),'unused_labels':dict(remaining),
              'unused_validation_case_sha256':[z['canonical_input_sha256'] for z in unused],
              'two_class_after_collision_exclusion':remaining['PASS']>0 and remaining['FAIL']>0,
              'rule_status':'POTENTIAL_PROTOCOL_AMENDMENT_ONLY; must be predeclared before final evidence generation'})
 (OUT/'collision_free_validation_options.json').write_text(json.dumps(out,indent=2)+'\n')
 c=[x for x in out if x['collision_count']]
 print('collided subjects',len(c),'two-class salvageable',sum(x['two_class_after_collision_exclusion'] for x in c))
if __name__=='__main__':main()
