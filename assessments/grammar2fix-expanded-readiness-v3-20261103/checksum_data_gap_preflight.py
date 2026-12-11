#!/usr/bin/env python3
"""Test one original-suite data gap resolved by exhaustive, non-final labels."""
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    splitfile=OUT/'prospective_train_validation_splits.json'
    sid='checksum/3b2376ab97bb5d1a5dbbf2b45cf062db320757549c761936d19df05e856de894e45695014cd8063cdc22148b13fa1803b3c9e77356931d66f4fbec0efacf7829/006'
    split=next(x for x in json.loads(splitfile.read_text())['subjects'] if x['subject_identifier']==sid)
    assert split['protected_failing_input'] and split['two_class_validation'] and split['canonical_overlap_count']==0
    f=[Path(split['protected_failing_input']['input_path']).read_text().rstrip('\n')]
    slug=hashlib.sha256(sid.encode()).hexdigest()[:24]
    plan={'subject_identifier':sid,'split_sha256':sha(splitfile),
          'protected_input_sha256':split['protected_failing_input']['input_sha256'],
          'f':f,'seed':17,'run_id':'v3-nonfinal-checksum-gap-'+slug,
          'whole_timeout_seconds':60,'oracle_timeout_seconds':2,
          'output':str(OUT/'disposable_clean_evidence'/slug)}
    planpath=OUT/'checksum_data_gap_preflight_plan.json';assert not planpath.exists()
    planpath.write_text(json.dumps(plan,indent=2)+'\n')
    target=Path(plan['output']);start=time.monotonic()
    try:
        export_evidence(subject=sid,benchmark=Path('/home/thilina-jayaranga/Documents/IntroClass'),
                        benchmark_type='IntroClass',output=target,seed=17,run_id=plan['run_id'],timeout=60,
                        f=tuple(f),oracle_timeout=2,
                        c_build_root='/tmp/string-isonoise-g2f-v3-checksum-gap-build')
        e=load_evidence(target);val={(Path(x['input_path']).read_text().rstrip('\n'),) for x in split['validation']}
        result={'outcome':'EVIDENCE_LOADED','training_count':len(e.T),
                'mutable_count':len(general_inputs(e.T,e.context)),
                'training_labels':{label:sum(x.value==label for x in e.T.values()) for label in ('PASS','FAIL')},
                'protected_f_matches_plan':list(e.context.f)==f,'validation_overlap_count':len(set(e.T)&val),
                'evidence_jsonl_sha256':sha(target/'evidence.jsonl'),
                'context_sha256':sha(target/'context.json'),'manifest_sha256':sha(target/'manifest.json')}
    except Exception as exc:
        result={'outcome':'PREFLIGHT_FAILED','exception_type':type(exc).__name__,'exception':str(exc),
                'failure_file':str(target/'failure.json') if (target/'failure.json').exists() else None}
    result.update({'elapsed_seconds':round(time.monotonic()-start,3),'output':str(target)})
    (OUT/'checksum_data_gap_preflight_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['outcome'],result.get('training_count'),result['elapsed_seconds'])
if __name__=='__main__':main()
