#!/usr/bin/env python3
"""Use a second original failing seed in a bounded, isolated QuixBugs preflight."""
import hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=json.loads((OUT/'quix_lcs_historical_seed_plan.json').read_text());target=Path(p['output'])
 split=next(x for x in json.loads((OUT/'prospective_train_validation_splits.json').read_text())['subjects'] if x['subject_identifier']==p['subject_identifier'])
 start=time.monotonic()
 try:
  export_evidence(subject=p['subject_identifier'],benchmark=Path('/home/thilina-jayaranga/Documents/QuixBugs'),
                  benchmark_type='QuixBugs',output=target,seed=p['seed'],run_id=p['run_id'],
                  timeout=p['whole_timeout_seconds'],f=tuple(p['f']),oracle_timeout=p['oracle_timeout_seconds'])
  e=load_evidence(target);val={tuple(x['input_components']) for x in split['validation']}
  result={'outcome':'EVIDENCE_LOADED','training_count':len(e.T),
          'mutable_count':len(general_inputs(e.T,e.context)),
          'protected_f_matches_plan':list(e.context.f)==p['f'],
          'validation_overlap_count':len(set(e.T)&val),
          'evidence_jsonl_sha256':sha(target/'evidence.jsonl'),
          'context_sha256':sha(target/'context.json'),'manifest_sha256':sha(target/'manifest.json')}
 except Exception as exc:result={'outcome':'PREFLIGHT_FAILED','exception_type':type(exc).__name__,
                                'exception':str(exc),'failure_file':str(target/'failure.json') if (target/'failure.json').exists() else None}
 result.update({'elapsed_seconds':round(time.monotonic()-start,3),'output':str(target)})
 (OUT/'quix_lcs_historical_seed_result.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result['outcome'],result.get('training_count'),result['elapsed_seconds'])
if __name__=='__main__':main()
