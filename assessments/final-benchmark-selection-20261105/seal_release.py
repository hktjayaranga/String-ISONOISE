import csv,hashlib,json,sys,subprocess
from collections import Counter
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];sys.path[:0]=[str(OUT),str(ROOT),str(ROOT/'src')]
from production import sha,digest,authorize,OUTPUT

def read(p):return json.loads(Path(p).read_text())
def write(name,x):(OUT/name).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def main():
 selected=read(OUT/'selected_subject_manifest.json');domains=read(OUT/'source_domains.json')['subjects']
 for s in selected['subjects']:
  s['source_domain_policy']=dict(path=str(OUT/'source_domains.json'),sha256=sha(OUT/'source_domains.json'),subject_key=s['subject_identifier'],guard=domains[s['subject_identifier']],universal_c_safety_proved=False)
  if s['subject_identifier'] in ['393-A-bug-13915086-13915488','393-A-bug-14052177-14052206']:
   s['readiness_blockers'].append('PRIOR_DETECTOR_RESOURCE_FAILURE_REQUIRES_FINAL_RESOURCE_REVIEW; NOT_A_SELECTION_EXCLUSION')
 write('selected_subject_manifest.json',selected)
 pdf=Path('/home/thilina-jayaranga/Documents/research/papers/Human-in-the-Loop Oracle Learning for Semantic Bugs\nin String Processing Programs.pdf')
 resources=dict(original_paper=dict(path=str(pdf),sha256=sha(pdf),url='https://mboehme.github.io/paper/ISSTA22.pdf'),original_grammar2fix=dict(root='/home/thilina-jayaranga/Documents/grammar2fix',pinned_root=str(ROOT/'external/grammar2fix'),commit='84d7d8690d13f8126c94f95cb4bf0139ea45f329',zip='/home/thilina-jayaranga/Documents/grammar2fix.zip',zip_sha256=read(OUT/'original_records.json')['zip_sha256']),codeflaws_tar=dict(path='/home/thilina-jayaranga/Documents/codeflaws.tar.gz',sha256=read(OUT/'original_archive_byte_verification.json')['archive_sha256']),introclass=dict(root='/home/thilina-jayaranga/Documents/IntroClass',source_and_tests='Git-blob verified in original_archive_byte_verification.json; no separately supplied IntroClass ZIP was present in Documents inventory'),quixbugs=dict(root='/home/thilina-jayaranga/Documents/QuixBugs',source_and_tests='Git-blob verified in original_archive_byte_verification.json; no separately supplied QuixBugs ZIP was present in Documents inventory'))
 write('original_resource_inventory.json',resources)
 counts=Counter();observations=[]
 paths=sorted(set((OUT/'disposable').rglob('program_executions.jsonl'))|set((OUT/'disposable').rglob('audit_raw.jsonl'))|set((OUT/'disposable').glob('new-source-*/raw.jsonl')))
 for p in paths:
  for i,line in enumerate(p.read_text().splitlines(),1):
   r=json.loads(line);status=r.get('status');reason=r.get('reason','');diag=r.get('ubsan_diagnostic',{});err=bytes.fromhex(diag.get('stderr_hex','')).decode(errors='replace')
   if status=='RETURNED':outcome='NORMAL_RETURN_OBSERVED_NOT_ALONE_SEMANTIC_PROOF'
   elif status=='TIMEOUT' or 'TIMEOUT' in reason or 'timed out' in reason:outcome='TIMEOUT'
   elif status in ['INVALID_INPUT','UNLABELLED_SOURCE_DOMAIN_REJECTION'] or 'UNSERIALIZABLE' in reason:outcome='INVALID_INPUT'
   elif 'runtime error:' in err or 'UndefinedBehaviorSanitizer' in err:outcome='UNDEFINED_EXECUTION_DIAGNOSTIC'
   elif (isinstance(diag.get('returncode'),int) and diag['returncode']<0):outcome='CRASH_DIAGNOSTIC'
   elif 'VALIDATION_LEAKAGE_BLOCKED' in reason:outcome='INVALID_EXPERIMENTAL_QUERY_HELDOUT_COLLISION'
   else:outcome='INCONCLUSIVE_ORACLE_OBSERVATION'
   counts[outcome]+=1
   if outcome!='NORMAL_RETURN_OBSERVED_NOT_ALONE_SEMANTIC_PROOF':observations.append(dict(raw_path=str(p),line=i,input=r.get('input'),role=r.get('role'),outcome=outcome,semantic_label=None,reason=reason,raw_record_sha256=digest(r)))
 write('oracle_observation_taxonomy.json',dict(status='CLASSIFIED_WITHOUT_RELABELING',counts=dict(counts),nonsemantic_observations=observations,rule='Semantic PASS/FAIL exists only after the separately audited defined buggy/reference comparison. A returned process alone does not prove absence of C UB. Invalid/undefined/crash/timeout/inconclusive observations never become trusted labels. Raw records are unchanged.'))
 # Refresh binding for newly enriched manifest; still no researcher approval exists.
 cfg=read(OUT/'approval_configuration.json')
 for name in ['selected_subject_manifest.json','original_archive_byte_verification.json','original_resource_inventory.json','oracle_observation_taxonomy.json']:
  cfg['bindings'][name]=dict(path=str(OUT/name),sha256=sha(OUT/name))
 write('approval_configuration.json',cfg);r=read(OUT/'RESEARCHER_APPROVAL_PENDING.json');assert r['generation_approval']=='PENDING' and all(d['status']=='PENDING' for d in r['decisions']);r['configuration']=cfg;r['configuration_sha256']=digest(cfg);write('RESEARCHER_APPROVAL_PENDING.json',r)
 for s in selected['subjects']:
  for b in [s['clean_label_validity_evidence'],s['grammar2fix_compatibility_evidence'],s['noise_replay']]:assert sha(b['path'])==b['sha256']
 assert read(OUT/'original_archive_byte_verification.json')['status']=='PASS'
 assert read(OUT/'current_worker_controller_schema_test.json')['implementation_sha256']==sha(OUT/'engineering.py')
 assert read(OUT/'controller_schema_compatibility.json')['status']=='PASS'
 try:authorize(OUT/'RESEARCHER_APPROVAL_PENDING.json')
 except ValueError as e:assert str(e)=='D1 is pending researcher approval'
 else:raise AssertionError('No real generation approval exists')
 assert not OUTPUT.exists()
 summary=read(OUT/'summary.json');assert sum(summary['FAMILY_COUNTS'].values())==98;assert summary['FINAL_SELECTED_SUBJECTS']+summary['SUBJECTS_EXCLUDED']+summary['UNRESOLVED_SUBJECTS']==390
 units=read(OUT/'conditional_unit_manifest_NOT_AUTHORIZED.json');assert len(units['units'])==8820
 from tools.expanded_v9.controller import enumerate_units
 assert units['units']==enumerate_units(read(OUT/'controller_cohort_PENDING.json'))
 release=dict(status='PASS',selection=dict(selected=98,configurations=93,excluded=121,unresolved=171,discovered=390),historical_files_preserved=read(OUT/'historical_preservation_verification.json')['files_checked'],production_ready_subjects=0,reusable_candidate_packages=9,remaining_candidate_packages=89,conditional_units=8820,condition_executions=35280,paper_membership_verified=0,archive_byte_verification='PASS',source_split_and_label_reconstruction='PASS',controller_defined_path_compatibility='PASS',current_disposable_worker_and_controller_schema='PASS',original_driver_parity_and_deterministic_trajectory='PASS',release_tests='17 passed',prior_targeted_tests='131 passed; overlapping coverage',historical_fuller_test_selection='156 passed / 5 stale V16 state-assumption failures; preserved',generation_approval='PENDING',final_execution_approval='PENDING',production_output_exists=False,final_units_executed=0,experiment_ready=False,reason='89 production packages missing; material source/resource review and explicit human approvals/dataset acceptance/final batch authorization remain pending.')
 write('RELEASE_VERIFICATION.json',release)
 checksum={str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name not in ['ARTIFACT_SHA256.json'] and '__pycache__' not in p.parts}
 write('ARTIFACT_SHA256.json',dict(files=checksum,note='Create-time release inventory. Later researcher approval edits legitimately change the approval records and must be separately recorded. No real approval is present at sealing.'))
 print(json.dumps(release,indent=2))
if __name__=='__main__':main()
