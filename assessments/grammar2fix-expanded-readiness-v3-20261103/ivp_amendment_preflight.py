#!/usr/bin/env python3
"""Create a prospective IVP split amendment, then test isolated clean evidence."""
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
V2=OUT.parent/'grammar2fix-feasibility-v2-20261103'
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    oldfile=OUT/'prospective_train_validation_splits.json'
    old=next(x for x in json.loads(oldfile.read_text())['subjects'] if x['subject_identifier']=='is_valid_parenthesization')
    extra=json.loads((V2/'quixbugs_proposed_extra_holdout.json').read_text())
    assert extra['stable'] and extra['original_suite_nonoverlap']
    assert len(extra['repeated_records'])==3 and all(x['label']=='FAIL' and x['golden_matches_expected'] for x in extra['repeated_records'])
    orig_fail=next(x for x in old['validation'] if x['label']=='FAIL')
    orig_pass=next(x for x in old['validation'] if x['label']=='PASS')
    new_fail={'input_path':str(V2/'quixbugs_proposed_extra_holdout.json')+'#assessment-derived-input',
              'input_sha256':extra['repeated_records'][0]['input_identity_sha256'],
              'canonical_input_sha256':extra['repeated_records'][0]['serialized_sha256'],
              'input_components':extra['input_components'],'label':'FAIL','golden_matches_original_expected':True,
              'provenance':'assessment-derived before v3 clean generation; three independent golden/buggy repeats'}
    training=[old['training'][0],orig_fail]; validation=[orig_pass,new_fail]
    assert len({x['canonical_input_sha256'] for x in training+validation})==4
    amendment={'schema_version':1,'subject_identifier':'is_valid_parenthesization',
               'basis_split_sha256':sha(oldfile),'v2_extra_case_file_sha256':sha(V2/'quixbugs_proposed_extra_holdout.json'),
               'purpose':'prospective candidate split amendment before any v3 IVP clean evidence; protocol approval still required',
               'training':training,'validation':validation,'protected_failing_input':orig_fail,
               'training_labels':{'PASS':1,'FAIL':1},'validation_labels':{'PASS':1,'FAIL':1},
               'canonical_overlap_count':0,'evaluation_data_provenance_requires_researcher_approval':True}
    path=OUT/'quix_ivp_prospective_split_amendment.json'
    assert not path.exists();path.write_text(json.dumps(amendment,indent=2)+'\n')
    slug=hashlib.sha256(b'ivp-v3-nonfinal-amendment').hexdigest()[:24]
    plan={'purpose':'non-final clean evidence','subject_identifier':'is_valid_parenthesization',
          'amendment_sha256':sha(path),'seed':17,'run_id':'v3-nonfinal-ivp-'+slug,
          'f':orig_fail['input_components'],'output':str(OUT/'disposable_clean_evidence'/slug),
          'oracle_timeout_seconds':2,'whole_timeout_seconds':60}
    planpath=OUT/'quix_ivp_clean_preflight_plan.json';assert not planpath.exists();planpath.write_text(json.dumps(plan,indent=2)+'\n')
    target=Path(plan['output']);start=time.monotonic()
    try:
        export_evidence(subject='is_valid_parenthesization',benchmark=Path('/home/thilina-jayaranga/Documents/QuixBugs'),
                        benchmark_type='QuixBugs',output=target,seed=17,run_id=plan['run_id'],timeout=60,
                        f=tuple(plan['f']),oracle_timeout=2)
        e=load_evidence(target);val={tuple(x['input_components']) for x in validation}
        result={'outcome':'EVIDENCE_LOADED','training_count':len(e.T),
                'mutable_count':len(general_inputs(e.T,e.context)),
                'training_labels':{label:sum(x.value==label for x in e.T.values()) for label in ('PASS','FAIL')},
                'protected_f_matches_plan':list(e.context.f)==plan['f'],
                'validation_overlap_count':len(set(e.T)&val),
                'evidence_jsonl_sha256':sha(target/'evidence.jsonl'),
                'context_sha256':sha(target/'context.json'),
                'manifest_sha256':sha(target/'manifest.json')}
    except Exception as exc:
        result={'outcome':'PREFLIGHT_FAILED','exception_type':type(exc).__name__,'exception':str(exc),
                'failure_file':str(target/'failure.json') if (target/'failure.json').exists() else None}
    result.update({'elapsed_seconds':round(time.monotonic()-start,3),'output':str(target)})
    (OUT/'quix_ivp_clean_preflight_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['outcome'],result.get('training_count'),result['elapsed_seconds'])

if __name__=='__main__':main()
