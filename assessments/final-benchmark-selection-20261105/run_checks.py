import json,os,sys,time
from pathlib import Path
from collections import Counter
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
sys.path[:0]=[str(OUT),str(ROOT),str(ROOT/'src')]
from reconstruct import save,sha,digest,key
from engineering import POLICY,build,guarded
from tools.expanded_v11.supervision import run
from tools.expanded_v7.packaging import source_input,verify_split

def read(p):return json.loads(Path(p).read_text())
def append(p,x):
 with Path(p).open('a') as f:f.write(json.dumps(x,sort_keys=True)+'\n')
def stages(s,split,folder,compiler='gcc',domain=None,learning_seconds=60):
 folder.mkdir(parents=True,exist_ok=False)
 req=dict(subject=s,split=split,output=str(folder),scope='DISPOSABLE_NONFINAL',resources=POLICY,run_id='v13-disposable-generator-final-selection-'+digest(key(s))[:12],compiler=compiler,domain=domain)
 reports={}
 for stage,seconds in [('prepare',30),('build',90),('learn',learning_seconds),('audit',180)]:
  r=dict(req,stage_seconds=seconds);p=folder/(stage+'_request.json');p.write_text(json.dumps(r,indent=2)+'\n')
  report=run([str(ROOT/'.venv/bin/python'),str(OUT/'engineering.py'),str(p),stage],folder/(stage+'.log'),seconds)
  report['result']=read(folder/(stage+'_result.json')) if (folder/(stage+'_result.json')).exists() else None;reports[stage]=report
  if report['status']!='COMPLETED' or report['result']['status']!='PASS':break
 result=dict(subject=list(key(s)),folder=str(folder),stages=reports,status='PASS' if len(reports)==4 and all(r['status']=='COMPLETED' and r['result']['status']=='PASS' for r in reports.values()) else 'UNRESOLVED_EXECUTION',compiler=compiler)
 append(OUT/'additional_checks.jsonl',result);print(json.dumps(dict(subject=key(s),status=result['status'],last_stage=stage)),flush=True)
 return result

def main():
 allrows=read(OUT/'candidate_inventory.json')['subjects'];old=read(ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103/updated_subject_readiness_inventory_348.json');indexed={key(s):s for s in allrows}
 splits={key(s):s for s in read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/prospective_train_validation_splits.json')['subjects']}
 v4={key(s):s for s in read(ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103/validated_training_heldout_split_plan_200.json')['subjects']}
 domain=dict(min_bytes=1,max_bytes=99,min_ascii=33,max_ascii=126)
 sid='118-A-bug-18282023-18282195';s=indexed[('Codeflaws',sid)];split=dict(v4[key(s)])
 removed=[c for c in split['validation'] if not (1<=len(source_input(c)[0].encode())<=99 and all(33<=ord(ch)<=126 for ch in source_input(c)[0]))]
 split['validation']=[c for c in split['validation'] if c not in removed];split['validation_labels']=dict(Counter(c['label'] for c in split['validation']))
 save('118A_recovery_split.json',dict(subject=s,split=split,removed_validation=removed,domain=domain,status='PENDING_D2_APPROVAL'))
 stages(s,split,OUT/'disposable/118A_recovery',domain=domain)
 # Current compiler errors do not survive as eligibility failures after a verified compatible build.
 compiler_candidates=[s for s in old if not s['v4_proposed'] and s.get('legacy_compiler_compatibility') is True and 'compiler' in str(s.get('not_proposed_reason')).lower()]
 save('compiler_reassessment_plan.json',dict(compiler='gcc-13',compiler_sha256=sha('/usr/bin/gcc-13'),learning_seconds=60,selection_on_performance=False,subjects=[list(key(s)) for s in compiler_candidates],limitation='Compiler configuration differs from both original Ubuntu18 compiler and current GCC15; approval required before production. Incomplete bounded execution remains unresolved, never an exclusion.'))
 for i,s in enumerate(compiler_candidates):
  spl=splits[key(s)];
  try:verify_split(s,spl)
  except Exception as e:
   append(OUT/'additional_checks.jsonl',dict(subject=list(key(s)),status='UNRESOLVED_SPLIT',reason=str(e)));continue
  stages(s,spl,OUT/'disposable'/('compiler-%02d'%i),compiler='gcc-13')
 # Additional source versions absent all original experiment records: original suite probes only.
 from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,c_test_files
 from tools.expanded_v13.runtime import RawExecutions
 init=read(ROOT/'assessments/cohort-decision-continuation-v18-20261105/initialization_identity_checks.json')['subjects'];bad={x['source_sha256'] for x in init}
 for i,s in enumerate(s for s in allrows if not s['original_experiment_records']):
  folder=OUT/'disposable'/('new-source-%02d'%i);folder.mkdir(parents=True,exist_ok=False)
  if s['buggy_sha256'] in bad:
   append(OUT/'new_archive_probes.jsonl',dict(subject=list(key(s)),status='KNOWN_SOURCE_UNINITIALIZED_STATE',source_hash=s['buggy_sha256'],label=None));continue
  try:
   root=Path('/home/thilina-jayaranga/Documents/IntroClass');spec=resolve_c_subject('IntroClass',root,s['subject_identifier'],build_root=folder/'unused',require_binaries=False)
   receipt=dict(mirror_root=str(root),protected_seed=['x'])
   built=build(s,receipt,folder/'build',compiler='gcc-13')
   def sink(row):append(folder/'raw.jsonl',row)
   backend=RawExecutions(s,receipt,built,POLICY,sink);cases=[]
   for a,b in c_test_files(spec):
    x=(a.read_text().rstrip('\n'),)
    try:
     vals=[(backend.execute('buggy',x),backend.execute('golden',x)) for _ in range(2)]
     lab=('PASS' if vals[0][0]==vals[0][1] else 'FAIL') if vals[0]==vals[1] else None
     expected_match=vals[0][1].rstrip('\n')==b.read_text().rstrip('\n')
     cases.append(dict(input_path=str(a),input_sha256=sha(a),canonical_input_sha256=__import__('hashlib').sha256(x[0].encode()).hexdigest(),label=lab,golden_matches_original_expected=expected_match))
    except Exception as e:cases.append(dict(input_path=str(a),label=None,reason=str(e)));break
   save('disposable/new-source-%02d/cases.json'%i,cases)
   counts=Counter(c['label'] for c in cases);result=dict(subject=list(key(s)),status='ORIGINAL_SUITE_PROBED',folder=str(folder),labels=dict(counts),cases=cases)
   append(OUT/'new_archive_probes.jsonl',result)
   vals=list({c.get('canonical_input_sha256'):c for c in cases if c['label'] and c['golden_matches_original_expected']}.values())
   fail=sorted([c for c in vals if c['label']=='FAIL'],key=lambda c:c['canonical_input_sha256']);pas=sorted([c for c in vals if c['label']=='PASS'],key=lambda c:c['canonical_input_sha256'])
   if not counts[None] and len(fail)>=2 and pas:
    val=fail[-1:]+pas[-1:];train=[c for c in vals if c not in val];spl=dict(benchmark_family=s['benchmark_family'],subject_identifier=s['subject_identifier'],training=train,validation=val,protected_failing_input=next(c for c in train if c['label']=='FAIL'),training_labels=dict(Counter(c['label'] for c in train)),validation_labels=dict(Counter(c['label'] for c in val)))
    save('disposable/new-source-%02d/prospective_split.json'%i,spl)
    stages(s,spl,OUT/'disposable'/('new-learning-%02d'%i),compiler='gcc-13')
   print(json.dumps(dict(new_subject=key(s),labels=dict(counts))),flush=True)
  except Exception as e:append(OUT/'new_archive_probes.jsonl',dict(subject=list(key(s)),status='UNRESOLVED_PROBE',reason=str(e),label=None))
if __name__=='__main__':main()
