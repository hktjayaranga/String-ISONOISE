#!/usr/bin/env python3
"""Disposable train-only Codeflaws mirror prototype for validation leakage."""
import hashlib,json,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,build_c_subject
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 sid='113-A-bug-691902-691903'
 srcroot=Path('/home/thilina-jayaranga/Documents/codeflaws');original=srcroot/sid
 splitfile=OUT/'prospective_train_validation_splits.json'
 sp=next(x for x in json.loads(splitfile.read_text())['subjects'] if x['subject_identifier']==sid and x['benchmark_family']=='Codeflaws')
 mirror=Path('/tmp/string-isonoise-g2f-v3-train-only-codeflaws');folder=mirror/sid
 source_names=[p.name for p in original.iterdir() if p.suffix=='.c']
 training_files=[Path(x['input_path']).name for x in sp['training']]
 file_names=source_names+training_files+[n.replace('input','output') for n in training_files]
 assert sp['protected_failing_input'] and sp['two_class_validation'] and all(not n.startswith('heldout-') for n in file_names)
 plan={'purpose':'non-final engineering prototype; byte-identical sources, original training test files only',
       'subject_identifier':sid,'original_root':str(srcroot),'mirror_root':str(mirror),
       'source_file_hashes':{n:sha(original/n) for n in source_names},
       'copied_training_file_hashes':{n:sha(original/n) for n in file_names if n not in source_names},
       'excluded_validation_input_hashes':{Path(x['input_path']).name:x['input_sha256'] for x in sp['validation']},
       'split_sha256':sha(splitfile),'seed':17,'f':[Path(sp['protected_failing_input']['input_path']).read_text().rstrip('\n')],
       'run_id':'v3-nonfinal-train-only-codeflaws-113A','oracle_timeout_seconds':2,'whole_timeout_seconds':60,
       'build_root':'/tmp/string-isonoise-g2f-v3-train-only-build',
       'output':str(OUT/'disposable_clean_evidence/train-only-codeflaws-113A')}
 planpath=OUT/'train_only_codeflaws_probe_plan.json';assert not planpath.exists()
 planpath.write_text(json.dumps(plan,indent=2)+'\n')
 assert not folder.exists();folder.mkdir(parents=True)
 for name in file_names:
  shutil.copy2(original/name,folder/name)
  assert sha(folder/name)==sha(original/name)
 start=time.monotonic();target=Path(plan['output'])
 try:
  spec=resolve_c_subject('Codeflaws',mirror,sid,build_root=Path(plan['build_root']),require_binaries=False)
  build_c_subject(spec,timeout_seconds=30)
  export_evidence(subject=sid,benchmark=mirror,benchmark_type='Codeflaws',output=target,
                  seed=17,run_id=plan['run_id'],timeout=60,f=tuple(plan['f']),oracle_timeout=2,
                  c_build_root=plan['build_root'])
  e=load_evidence(target);val={(Path(x['input_path']).read_text().rstrip('\n'),) for x in sp['validation']}
  result={'outcome':'EVIDENCE_LOADED','training_count':len(e.T),
          'mutable_count':len(general_inputs(e.T,e.context)),
          'validation_overlap_count':len(set(e.T)&val),
          'source_hashes_identical':all(sha(folder/n)==sha(original/n) for n in source_names),
          'evidence_sha256':sha(target/'evidence.jsonl'),'build_manifest_sha256':sha(spec.build_dir/'build.json')}
 except Exception as exc:result={'outcome':'PREFLIGHT_FAILED','exception_type':type(exc).__name__,
                                'exception':str(exc),'failure_file':str(target/'failure.json') if (target/'failure.json').exists() else None}
 result.update({'elapsed_seconds':round(time.monotonic()-start,3),'output':str(target)})
 (OUT/'train_only_codeflaws_probe_result.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result['outcome'],result.get('training_count'),result.get('validation_overlap_count'),result['elapsed_seconds'])
if __name__=='__main__':main()
