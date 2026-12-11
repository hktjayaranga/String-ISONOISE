#!/usr/bin/env python3
"""Disposable original-case filtering prototype for slow QuixBugs Levenshtein."""
import hashlib,json,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 sid='levenshtein';original=Path('/home/thilina-jayaranga/Documents/QuixBugs')
 splitfile=OUT/'prospective_train_validation_splits.json'
 sp=next(x for x in json.loads(splitfile.read_text())['subjects'] if x['subject_identifier']==sid)
 assert sp['protected_failing_input'] and sp['two_class_validation']
 train_indices=sorted(int(x['input_path'].rsplit('#',1)[1]) for x in sp['training'])
 validation_indices=sorted(int(x['input_path'].rsplit('#',1)[1]) for x in sp['validation'])
 source=original/'json_testcases'/f'{sid}.json';lines=source.read_text().splitlines()
 mirror=Path('/tmp/string-isonoise-g2f-v3-levenshtein-filtered-suite')
 copied=[('python_programs',f'{sid}.py'),('correct_python_programs',f'{sid}.py')]
 plan={'purpose':'non-final engineering prototype; original buggy/golden byte-identical, only prospectively assigned training test lines',
       'subject_identifier':sid,'original_root':str(original),'mirror_root':str(mirror),
       'source_sha256':{str(Path(folder)/name):sha(original/folder/name) for folder,name in copied},
       'original_suite_sha256':sha(source),'training_original_indices':train_indices,
       'validation_original_indices':validation_indices,
       'excluded_slow_original_indices':[2,3],
       'training_line_sha256':{str(i):hashlib.sha256(lines[i].encode()).hexdigest() for i in train_indices},
       'split_sha256':sha(splitfile),'f':sp['protected_failing_input']['input_components'],
       'seed':17,'run_id':'v3-nonfinal-lev-filtered-suite','oracle_timeout_seconds':2,
       'whole_timeout_seconds':60,'output':str(OUT/'disposable_clean_evidence/levenshtein-filtered-suite')}
 p=OUT/'levenshtein_filtered_suite_plan.json';assert not p.exists();p.write_text(json.dumps(plan,indent=2)+'\n')
 assert not mirror.exists()
 for folder,name in copied:
  target=mirror/folder/name;target.parent.mkdir(parents=True,exist_ok=True)
  shutil.copy2(original/folder/name,target)
  assert sha(target)==sha(original/folder/name)
 target=mirror/'json_testcases'/f'{sid}.json';target.parent.mkdir(parents=True,exist_ok=True)
 target.write_text('\n'.join(lines[i] for i in train_indices)+'\n')
 start=time.monotonic();outpath=Path(plan['output'])
 try:
  export_evidence(subject=sid,benchmark=mirror,benchmark_type='QuixBugs',output=outpath,
                  seed=17,run_id=plan['run_id'],timeout=60,f=tuple(plan['f']),oracle_timeout=2)
  e=load_evidence(outpath);val={tuple(x['input_components']) for x in sp['validation']}
  result={'outcome':'EVIDENCE_LOADED','training_count':len(e.T),
          'mutable_count':len(general_inputs(e.T,e.context)),
          'validation_overlap_count':len(set(e.T)&val),
          'buggy_golden_source_hashes_unchanged':all(sha(mirror/folder/name)==sha(original/folder/name) for folder,name in copied),
          'evidence_sha256':sha(outpath/'evidence.jsonl')}
 except Exception as exc:result={'outcome':'PREFLIGHT_FAILED','exception_type':type(exc).__name__,
                                'exception':str(exc),'failure_file':str(outpath/'failure.json') if (outpath/'failure.json').exists() else None}
 result.update({'elapsed_seconds':round(time.monotonic()-start,3),'output':str(outpath)})
 (OUT/'levenshtein_filtered_suite_result.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result['outcome'],result.get('training_count'),result.get('validation_overlap_count'),result['elapsed_seconds'])
if __name__=='__main__':main()
