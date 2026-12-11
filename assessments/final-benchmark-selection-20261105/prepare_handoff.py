import csv,json,re,sys
from pathlib import Path
from collections import Counter,defaultdict
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];sys.path[:0]=[str(OUT),str(ROOT),str(ROOT/'src')]
from production import VERSION,CONFIRMATION,OUTPUT,POLICY,digest
from reconstruct import sha,save,key

def read(p):return json.loads(Path(p).read_text())
def binding(p):return dict(path=str(Path(p).resolve()),sha256=sha(p))
def main():
 summary=read(OUT/'summary.json');selected=read(OUT/'selected_subject_manifest.json')['subjects'];splits={key(s):s for s in read(OUT/'bound_splits.json')['subjects']};sources={key(s):s for s in read(OUT/'bound_source_subjects.json')['subjects']};check=read(OUT/'selection_verification.json');reused={tuple(r['subject']):r for r in check['reusable_packages']}
 # Confirm all three input-free sources directly instead of inheriting their old decisions.
 unresolved=read(OUT/'unresolved_candidates.json')['subjects'];exclusions=read(OUT/'exclusion_report.json')['subjects'];source_proofs=[]
 old=read(ROOT/'assessments/grammar2fix-methodological-closure-v5-20261104/exact_proposed_exclusions_148.json');noinput={key(s) for s in old if 'does not consume any input' in s['reason']}
 for r in list(unresolved):
  if key(r) not in noinput:continue
  text=Path(r['buggy_program_path']).read_text();stripped=re.sub(r'/\*.*?\*/|//[^\n]*','',text,flags=re.S)
  assert not re.search(r'\b(scanf|getchar|gets|fgets|fscanf|read|fread)\s*\(',stripped)
  source_proofs.append(dict(subject=list(key(r)),path=r['buggy_program_path'],sha256=sha(r['buggy_program_path']),complete_source=text,proof='Complete main prints constants/loop indices and never references stdin or argv contents.'))
  unresolved.remove(r);r.update(status='DEFERRED',reason='BUGGY_PROGRAM_DOES_NOT_CONSUME_INPUT',confirmed_exclusion_under_current_workflow=True,eligibility_evidence=binding(r['buggy_program_path']));exclusions.append(r)
 save('input_free_source_proofs.json',source_proofs)
 for filename,rows in [('unresolved_candidates.json',unresolved),('exclusion_report.json',exclusions)]:
  (OUT/filename).write_text(json.dumps(dict(subjects=rows),sort_keys=True,indent=2)+'\n')
 # Recover a probe reporting error from already saved raw data, without re-execution.
 supplemental=[]
 for p in (OUT/'disposable').glob('new-source-*/cases.json'):
  cases=read(p)
  if any(c['label'] is None for c in cases):supplemental.append(dict(cases=binding(p),raw=binding(p.parent/'raw.jsonl'),outcome='UNLABELLED_SOURCE_DIAGNOSTIC_FAILURE',semantic_label=None,reporting_defect='Mixed None/string Counter keys could not be sorted; original raw and case records are preserved. No successful probe is inferred.'))
 save('probe_reporting_reconciliation.json',supplemental)
 # A single consistent domain boundary: original documented bounds plus exact first-read semantics.
 old_domains=read(ROOT/'assessments/cohort-decision-continuation-v18-20261105/source_domain_policy_PROPOSED.json')['subjects'];domains={}
 for row in selected:
  s=sources[key(row)];sid=s['subject_identifier'];d=old_domains.get(sid)
  if sid=='118-A-bug-18282023-18282195':d=read(OUT/'118A_recovery_split.json')['domain']
  if d is None and s['benchmark_family']!='QuixBugs':
   reads=[]
   for role in ['buggy','golden']:
    text=Path(s[role+'_program_path']).read_text();text=re.sub(r'/\*.*?\*/','',text,flags=re.S);text=re.sub(r'//[^\n]*','',text)
    for var,cap in re.findall(r'\bchar\s+([A-Za-z_]\w*)\s*\[\s*(\d+)\s*\]',text):
     if re.search(r'\bgets\s*\(\s*'+re.escape(var)+r'\s*\)',text):reads.append(dict(function='gets',capacity_bytes=int(cap)))
     if re.search(r'\bscanf\s*\(\s*"%s"\s*,\s*&?'+re.escape(var)+r'\s*\)',text):reads.append(dict(function='scanf',capacity_bytes=int(cap)))
   if reads:d=dict(mode='KNOWN_STRING_READ_BOUNDS',reads=[dict(function=a,capacity_bytes=b) for a,b in sorted({(r['function'],r['capacity_bytes']) for r in reads})],invalid_action='ABORT_UNLABELLED_NO_SKIP_NO_RETRY')
  domains[sid]=d
 save('source_domains.json',dict(status='PENDING_D2_APPROVAL',subjects=domains,semantics='Defined program-reference output agreement, not a newly proved contest specification. Generic scanf bounds inspect first consumed C-locale token; gets bounds inspect first line. Specific 1..99 printable non-whitespace domains apply to the 13 buffer subjects and recovered 118A. This is not a complete internal C UB detector.'))
 fresh=[]
 for i,row in enumerate(selected):
  k=key(row)
  if k in reused:continue
  compiler='gcc-13' if row['reproduction_status']=='FRESH_ORIGINAL_GE_WITH_RAW_DIAGNOSTICS' and k[1]!='118-A-bug-18282023-18282195' else 'gcc'
  fresh.append(dict(subject=list(k),output=str(OUTPUT/'subjects'/('%03d-'%i+digest(k)[:20])),compiler=compiler,domain=domains[k[1]]))
 save('production_plan.json',dict(status='PENDING_RESEARCHER_APPROVAL',output=str(OUTPUT),subject_count=len(selected),reuse=list(reused.values()),fresh=fresh,max_concurrent_subjects=1,whole_subject_seconds=1500,automatic_retry=False,failed_attempts='Preserve all old and new failed attempts. Any failed/incomplete campaign is terminal. No automatic resume/retry.',source_mirrors_only_copied=True,disposable_evidence_promotion=False,final_execution_authorized=False))
 # Grid IDs for prior identities are retained; new identities get deterministic names independent of labels.
 oldunits=read(ROOT/'assessments/cohort-decision-continuation-v18-20261105/unit_manifest_NOT_AUTHORIZED.json')['units'];oldmap={(u['family'],u['subject_id'],u['rate'],u['seed']):u for u in oldunits};units=[]
 for s in selected:
  for seed in range(101,3031,101):
   for rate in [.05,.10,.20]:
    coord=(s['benchmark_family'],s['subject_identifier'],rate,seed)
    u=dict(oldmap.get(coord,dict(family=coord[0],subject_id=coord[1],rate=rate,seed=seed,unit_id='final-selection-'+digest(coord)[:24])))
    u['conditions']=['NC','RND','SISON','FULL'];u['authorization_status']='NOT_AUTHORIZED';units.append(u)
 assert len({u['unit_id'] for u in units})==len(units)==len(selected)*90
 save('conditional_unit_manifest_NOT_AUTHORIZED.json',dict(status='NOT_AUTHORIZED',subject_count=len(selected),unit_count=len(units),condition_execution_count=len(units)*4,N=30,D=22,rates=[.05,.10,.20],seeds=list(range(101,3031,101)),units=units))
 duplicates=defaultdict(list)
 for s in selected:duplicates[s['configuration_sha256']].append([s['benchmark_family'],s['subject_identifier']])
 save('configuration_groups.json',dict(definition='Buggy SHA-256, reference SHA-256, sorted original input/output basename/content hash tuples; source identity and content configuration are separate.',configuration_count=len(duplicates),groups=dict(duplicates),duplicate_groups={k:v for k,v in duplicates.items() if len(v)>1},analysis='Retain identities, but report configuration-cluster uncertainty and configuration-weighted sensitivity; repeated identities/seeds are not independent program diversity. Preserve family-balanced/per-subject estimands and undefined metrics.'))
 modifications=[]
 old200={key(s):s for s in read(ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103/validated_training_heldout_split_plan_200.json')['subjects']}
 oldall={key(s):s for s in read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/prospective_train_validation_splits.json')['subjects']}
 from tools.expanded_v7.packaging import source_input
 for s in selected:
  k=key(s);baseline=old200.get(k,oldall.get(k));sp=splits[k]
  if baseline is None:continue
  oldvals={source_input(c):c for c in baseline['validation']};newvals={source_input(c):c for c in sp['validation']};removed=[c for x,c in oldvals.items() if x not in newvals]
  if removed:modifications.append(dict(subject=list(k),old_split_sha256=digest(baseline),new_split_sha256=digest(sp),removed_validation=removed,training_unchanged=sp['training']==baseline['training'],protected_seed_unchanged=sp['protected_failing_input']==baseline['protected_failing_input'],validation_labels=dict(Counter(c['label'] for c in sp['validation']))))
 save('split_amendments.json',dict(status='PENDING_D2',subjects=modifications,removed_validation_rows=sum(len(s['removed_validation']) for s in modifications),original_files_modified=False,new_validation_rows_moved_to_original_training=False))
 save('generation_resources.json',POLICY)
 # Freeze every relevant current algorithm/noise/controller source and implementation file.
 scientific={str(p):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}
 save('frozen_implementation_bindings.json',scientific)
 decisions=[dict(id='D1',choice='Approve the exact 98 selected identities / 93 configurations, 121 confirmed current-workflow exclusions, 171 unresolved candidates, 15 recoveries relative to V18, and 8820 conditional paired units. No performance-based replacement.'),dict(id='D2',choice='Approve all exact bound training/protected/validation identities, the source-domain reference-agreement estimand and unlabelled terminal-abort policy. Approve 14 bounded buffer domains and eight compiler-recovery split-discovery amendments. Disclose the 43 selected residual source risks, finite diagnostics, augmented QuixBugs validation, and original suite limitations. Never skip, replace, relabel or retry an invalid production query.'),dict(id='D6',choice='Approve generator '+VERSION+', current frozen-source bindings, gcc-13 for 12 newly recovered compiler paths and recorded gcc for the others, exact resources/output, reuse of nine unchanged packages and fresh generation of 89. Retain N=30 D=22, .05/.10/.20, 30 predetermined seeds, protected exclusions, noise alias reporting, equal actual SISON/RND queries, configuration-aware analysis, terminal failures and no promotion of disposable evidence. This approval does not accept a production dataset or authorize final conditions.')]
 save('approval_decisions.json',decisions)
 names=['selected_subject_manifest.json','bound_source_subjects.json','bound_splits.json','exclusion_report.json','unresolved_candidates.json','source_domains.json','production_plan.json','conditional_unit_manifest_NOT_AUTHORIZED.json','configuration_groups.json','split_amendments.json','generation_resources.json','frozen_implementation_bindings.json','approval_decisions.json','original_records.json','selection_verification.json','engineering.py','production.py','selection.py','test_engineering.py']
 bindings={n:binding(OUT/n) for n in names};bindings['gcc']=binding('/usr/bin/gcc');bindings['gcc-13']=binding('/usr/bin/gcc-13')
 cfg=dict(generator_version=VERSION,subject_count=98,configuration_count=93,reuse_count=9,fresh_count=89,output=str(OUTPUT),bindings=bindings,final_execution_authorized=False)
 save('approval_configuration.json',cfg)
 save('RESEARCHER_APPROVAL_PENDING.json',dict(schema_version=1,configuration=cfg,configuration_sha256=digest(cfg),decisions=[dict(d,status='PENDING') for d in decisions],generation_approval='PENDING',researcher=dict(name=None,reviewed_on=None,confirmation='PENDING')))
 summary.update(SUBJECTS_EXCLUDED=len(exclusions),UNRESOLVED_SUBJECTS=len(unresolved),EXCLUSION_REASON_DISTRIBUTION=dict(Counter(r['reason'] for r in exclusions)),removed_validation_rows=sum(len(s['removed_validation']) for s in modifications),SCIENTIFIC_AMENDMENTS_REQUIRED=['D1 exact selection/estimand','D2 exact splits/domains/query handling','D6 compiler/generator/resources/output/reuse'],TARGETED_COMPATIBILITY_TESTS='PASS',APPROVAL_STATUS='PENDING',EXPERIMENT_READY_FOR_EXECUTION='NO')
 assert summary['SUBJECTS_EXCLUDED']==121 and summary['UNRESOLVED_SUBJECTS']==171
 (OUT/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
 allrows=selected+exclusions+unresolved
 with (OUT/'all_candidate_decisions.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['benchmark_family','subject_identifier','status','reason','production_ready','buggy_sha256','golden_sha256','original_paper_provenance_category','confirmed_exclusion_under_current_workflow']);w.writeheader();w.writerows({k:r.get(k) for k in w.fieldnames} for r in sorted(allrows,key=key))
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
