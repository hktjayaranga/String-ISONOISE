"""Independent finite-evidence selection, with unresolved cases retained in inventory."""
import json,sys,collections
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(OUT)]
from reconstruct import save,sha,digest,key
from tools.expanded_v7.packaging import verify_split,source_input
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from tools.expanded_v13.noise_contract import verify_noise
from string_isonoise.core.detection_oracle import build_detection_oracle

def read(p):return json.loads(Path(p).read_text())
def lines(p):return [json.loads(l) for l in Path(p).read_text().splitlines()]
def binding(p):return dict(path=str(Path(p).resolve()),sha256=sha(p))
def main():
 candidates=read(OUT/'candidate_inventory.json')['subjects'];indexed={key(s):s for s in candidates}
 v4=ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103';v18=ROOT/'assessments/cohort-decision-continuation-v18-20261105';v5=ROOT/'assessments/grammar2fix-methodological-closure-v5-20261104'
 pure={key(s):s for s in read(v5/'exact_proposed_cohort_manifest_200.json')['subjects']}
 base_splits={key(s):s for s in read(v4/'validated_training_heldout_split_plan_200.json')['subjects']}
 all_splits={key(s):s for s in read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/prospective_train_validation_splits.json')['subjects']}
 history={key(s):s for s in read(v4/'updated_subject_readiness_inventory_348.json')}
 old83={key(s) for s in read(v18/'exact_cohort_PROPOSED.json')['subjects']}
 oldexcluded={key(s):s for s in read(v5/'exact_proposed_exclusions_148.json')}
 incompat={};amendments={};witnesses=[]
 for filename,category in [('initialization_identity_checks.json','PROTECTED_INPUT_UNINITIALIZED_STATE'),('blank_query_identity_checks.json','REQUIRED_BLANK_QUERY_UNINITIALIZED_STATE')]:
  for w in read(v18/filename)['subjects']:
   k=tuple(w['subject']);s=indexed[k];assert w['source_sha256']==s['buggy_sha256'];assert w['label'] is None
   text=w.get('stderr',w.get('execution',{}).get('stderr',''));assert 'use-of-uninitialized-value' in text
   spl=base_splits[k];x=tuple(w.get('protected_input',w.get('query',{}).get('input',[])))
   if filename.startswith('initialization'):assert x==source_input(spl['protected_failing_input'])
   else:
    e=load_evidence(Path(spl['clean_evidence_path']));assert x in e.T
   incompat[k]=dict(category=category,evidence=binding(v18/filename),witness=w,input=list(x),semantic_label=None,root_cause='SOURCE_UNDEFINED_EXECUTION',alternative='Domain-aware query protocol would change the present original query trajectory; original source repair is a different benchmark.')
 for w in read(v18/'24_subject_adjudication.json')['subjects']:
  k=tuple(w['subject']);s=indexed[k]
  for role in ['buggy','golden']:assert w['source_fingerprints'][role]==s[role+'_sha256']
  if w.get('failure') is not None or 'DEFER'==w['recommendation']:
   incompat[k]=dict(category='REQUIRED_QUERY_BOUNDS_OR_INDEX_FAILURE',evidence=binding(v18/'24_subject_adjudication.json'),witness=w,semantic_label=None,root_cause='GENERATED_QUERY_OUTSIDE_DEFINED_SOURCE_DOMAIN',alternative='A restricted query generator would be a scientific amendment; no original abstention continuation exists.')
  elif w['removed_validation']:
   spl=base_splits[k];d=dict(min_bytes=1,max_bytes=99,min_ascii=33,max_ascii=126)
   def valid(c):
    x=source_input(c)[0];return 1<=len(x.encode())<=99 and all(33<=ord(ch)<=126 for ch in x)
   amended=dict(spl,validation=[c for c in spl['validation'] if valid(c)]);assert len(spl['validation'])-len(amended['validation'])==len(w['removed_validation']);amendments[k]=amended
 # Independently bind actual 124C production witness, separate from either 118A.
 ex=read(v18/'exact_exclusion_evidence_inventory.json')['subjects']
 w=next(x for x in ex if x['category']=='124C_PRODUCTION_UNCHECKED_LOWERCASE_OFFSET');k=tuple(w['subject']);assert w['buggy_sha256']==indexed[k]['buggy_sha256'];assert w['diagnostic']['label'] is None
 incompat[k]=dict(category='REQUIRED_QUERY_INVALID_CHARACTER_INDEX',evidence=binding(v18/'exact_exclusion_evidence_inventory.json'),witness=w,semantic_label=None,root_cause='UNSUPPORTED_GENERATED_CHARACTER_WITH_CONCRETE_UBSAN_FAILURE')
 for sid,doc in [('123-A-bug-1869815-1869826','codeflaws_123A_label_integrity_decision.md'),('checksum/a0e3fdae706d528dcf146cbad986ba9fd834440a7b500e32f04fad073e955a46e481c713ee118432f3fd5dfa1a63fc1caefd648a56a389e40e6362dfd51625b0/005','checksum_005_label_integrity_decision.md')]:
  k=next(k for k in indexed if k[1]==sid);incompat[k]=dict(category='PROTECTED_OR_REQUIRED_QUERY_SOURCE_UNDEFINED',evidence=binding(ROOT/'assessments/final-five-blocker-resolution-v11-20261104'/doc),source_sha256=indexed[k]['buggy_sha256'],semantic_label=None,root_cause='SOURCE_BOUNDS_OR_FAILED_CONVERSION',alternative='Requires different seed/query/domain policy and independent clean evidence; no automatic source modification.')
 checked=lines(OUT/'additional_checks.jsonl');success={tuple(r['subject']):r for r in checked if r['status']=='PASS'}
 # New concrete failures are not semantic labels.
 for r in checked:
  if r['status']=='PASS':continue
  for stage,rec in r.get('stages',{}).items():
   result=rec.get('result') or {}
   if 'SOURCE_UNDEFINED_OR_FAILED_DIAGNOSTIC_EXECUTION' in result.get('reason',''):
    k=tuple(r['subject']);incompat[k]=dict(category='FRESH_REQUIRED_EXECUTION_UBSAN_FAILURE',evidence=binding(Path(r['folder'])/(stage+'_result.json')),witness=result,semantic_label=None,root_cause='SOURCE_UNDEFINED_EXECUTION')
 recovered=read(OUT/'118A_recovery_split.json');amendments[key(recovered['subject'])]=recovered['split']
 for k,r in success.items():
  req=read(Path(r['folder'])/'learn_request.json');pure.setdefault(k,req['subject']);base_splits[k]=req['split']
 selected=[];deferred=[];unresolved=[];selected_splits=[];source_subjects=[];audits=[];risks={tuple(r['subject']):r for r in read(v18/'exact_unresolved_risks_43.json')['subjects']}
 smoke={ (r['family'],r['subject_id']):r for r in read(ROOT/'assessments/pre-execution-compatibility-v9-20261104/compatibility_matrix_200_FINAL.json')['subjects']}
 newprobes={tuple(r['subject']):r for r in lines(OUT/'new_archive_probes.jsonl')}
 for s in candidates:
  k=key(s);h=history.get(k,{});row=dict(s);row.update(production_ready=False,original_paper_provenance_category=s['original_paper_provenance_category'],selection_uses_detection_performance=False)
  if k in incompat:
   row.update(status='DEFERRED',confirmed_exclusion_under_current_workflow=True,reason=incompat[k]['category'],eligibility_evidence=incompat[k],previously_excluded_incorrectly=False);deferred.append(row);continue
  if k in pure:
   core=dict(pure[k]);core['original_suite_sha256']=core.get('original_suite_sha256',core.get('original_test_suite_sha256'));spl=amendments.get(k,base_splits[k]);isnew=k in success
   evpath=Path(success[k]['folder'])/'evidence' if isnew else Path(spl['clean_evidence_path'])
   try:
    v=verify_split(core,spl);e=load_evidence(evpath)
    assert e.context.f==v['protected_seed'] and e.T[e.context.f].value=='Fail'
    assert not set(e.T)&set(v['validation']);assert e.metadata['subject']==k[1]
    assert e.manifest['injected_mistakes']==0
    for role in ['buggy','golden']:assert sha(core[role+'_program_path'])==s[role+'_sha256']==core[role+'_sha256']
    noise=verify_noise(e,subject=k[1]);noise_path='noise_replays/'+digest(k)+'.json';(OUT/'noise_replays').mkdir(exist_ok=True);save(noise_path,noise)
    # One frozen learner construction checks representation/feature compatibility; no accuracy gate.
    learner=build_detection_oracle(e.T,e.context)
    if isnew:
     validity=binding(Path(success[k]['folder'])/'audit_result.json');grammar=binding(Path(success[k]['folder'])/'learn_result.json')
    else:
     saved=Path(smoke[k]['evidence'])
     labelrows=lines(saved/'independent_clean_label_probe.jsonl');byinput={tuple(x['input']):x for x in labelrows}
     for x,label in e.T.items():
      assert x in byinput;check=byinput[x];assert check['recorded_label']==check['observed_label']==label.value
      assert ('Pass' if check['buggy_output_sha256']==check['golden_output_sha256'] else 'Fail')==label.value
     validity=binding(saved/'independent_clean_label_probe.jsonl');grammar=binding(evpath/'manifest.json')
    content=[(Path(f['input_path']).name,f['input_sha256'],Path(f['expected_path']).name,f['expected_sha256']) for f in s['original_suite_files']] if s['benchmark_family']!='QuixBugs' else [(s['original_suite_files'][0]['sha256'])]
    config=digest([s['buggy_sha256'],s['golden_sha256'],sorted(content)])
    reason='SOURCE_SPLIT_LABELS_ORIGINAL_WORKFLOW_AND_FROZEN_INTERFACE_VERIFIED'
    row.update(status='SELECTED',confirmed_exclusion_under_current_workflow=False,reason=reason,source_manifest=core,configuration_sha256=config,split_sha256=digest(spl),training_identity_sha256=digest(sorted(v['training'])),validation_identity_sha256=digest(sorted(v['validation'])),protected_failing_input=list(v['protected_seed']),training_count=len(e.T),initial_training_count=len(v['training']),validation_count=len(v['validation']),validation_labels=dict(collections.Counter(c['label'] for c in spl['validation'])),clean_label_validity_evidence=validity,grammar2fix_compatibility_evidence=grammar,clean_evidence_path=str(evpath),reproduction_status='FRESH_ORIGINAL_GE_WITH_RAW_DIAGNOSTICS' if isnew else 'SAVED_ORIGINAL_GE_RECONSTRUCTED_AND_INDEPENDENT_RAW_LABEL_AUDIT_REUSED',noise_replay=binding(OUT/noise_path),noise_report_scope='DISPOSABLE_DIAGNOSTIC_NOT_PRODUCTION_ASSIGNMENTS',residual_source_review=risks.get(k),readiness_blockers=['FINAL_SELECTION_D1_D2_D6_APPROVAL_PENDING','PRODUCTION_DATASET_ACCEPTANCE_AND_FINAL_BATCH_AUTHORIZATION_PENDING']+([] if k not in risks else ['FINITE_SOURCE_SAFETY_EVIDENCE_ONLY; FUTURE_INVALID_QUERY_MUST_ABORT']),previously_deferred_subject_recovered=k not in old83,domain_compatibility='OBSERVED_DEFINED_SOURCE_DOMAIN_WITH_FAIL_CLOSED_GENERATION; EXTENDED_REFERENCE_AGREEMENT_REQUIRES_D2',production_evidence_package=None)
    selected.append(row);selected_splits.append(spl);source_subjects.append(core);audits.append(dict(subject=list(k),status='PASS',configuration=config,validation_disjoint=True,noise_assignments=90,frozen_learner_constructed=True,source_fingerprints_match=True))
   except Exception as exc:
    row.update(status='UNRESOLVED',reason='EVIDENCE_RECONSTRUCTION_OR_ELIGIBILITY_BLOCKER',blocker=str(exc),confirmed_exclusion_under_current_workflow=False);unresolved.append(row)
  else:
   reason=oldexcluded.get(k,{}).get('reason','No independently established failing seed, disjoint two-class validation and completed safe original learning trajectory.')
   if k in newprobes:
    pr=newprobes[k]
    reason='FULL_ORIGINAL_SUITE_NO_FAILING_EXAMPLE' if pr.get('labels')=={'PASS':10} else 'NEW_ARCHIVE_PROBE_UNLABELLED_OR_INCOMPLETE'
    row['new_archive_probe_evidence']=pr
   row.update(status='UNRESOLVED',reason=reason,confirmed_exclusion_under_current_workflow=False,previous_decision_reassessed=True,alternative_protocol='Additional independently labelled data, corrected engineering configuration, or an explicitly approved prospective seed/split/query protocol may establish eligibility. No model-performance criterion applies.')
   unresolved.append(row)
 # Reuse audits retain the original approvals/producers; this does not approve this cohort.
 from tools.expanded_v18.common import expected_plan
 from tools.expanded_v18.verifier import inspect
 reuse=[]
 for item in expected_plan()['reuse']:
  package=inspect(item['package']);k=tuple(item['subject']);assert k in {key(s) for s in selected}
  spl=next(x for x in selected_splits if key(x)==k);assert spl==package['request']['split']
  row=next(x for x in selected if key(x)==k);row['production_evidence_package']=item['package'];reuse.append(dict(item,source_and_split_unchanged=True,raw_labels_and_noise_verified=True,producer=package['request']['generator_version'],acceptance_for_final_dataset='PENDING'))
 save('selected_subject_manifest.json',dict(status='FINAL_SELECTION_COMPLETE_WITH_EXPLICIT_UNRESOLVED_CANDIDATES_NOT_APPROVED',subject_count=len(selected),subjects=selected))
 save('bound_source_subjects.json',dict(subjects=source_subjects));save('bound_splits.json',dict(status='PENDING_RESEARCHER_APPROVAL',subjects=selected_splits))
 save('exclusion_report.json',dict(scope='Confirmed incompatibility with this required workflow, not a claim that the whole program can never be studied',subjects=deferred));save('unresolved_candidates.json',dict(subjects=unresolved));save('selection_verification.json',dict(subjects=audits,reusable_packages=reuse))
 allrows=selected+deferred+unresolved;assert len(allrows)==len(candidates) and len({key(s) for s in allrows})==len(candidates)
 csvpath=OUT/'all_candidate_decisions.csv'
 import csv
 with csvpath.open('x',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['benchmark_family','subject_identifier','status','reason','production_ready','buggy_sha256','golden_sha256','original_paper_provenance_category','confirmed_exclusion_under_current_workflow']);w.writeheader();w.writerows({k:r.get(k) for k in w.fieldnames} for r in sorted(allrows,key=key))
 n=len(selected);configs=len({r['configuration_sha256'] for r in selected});summary=dict(FINAL_SELECTED_SUBJECTS=n,ORIGINAL_GRAMMAR2FIX_MEMBERSHIP_VERIFIED=0,DISTINCT_CONFIGURATIONS=configs,FAMILY_COUNTS=dict(collections.Counter(r['benchmark_family'] for r in selected)),PREVIOUSLY_DEFERRED_SUBJECTS_RECOVERED=sum(r['previously_deferred_subject_recovered'] for r in selected),CONFIRMED_INTEGRATION_DEFECTS_FIXED=2,SUBJECTS_EXCLUDED=len(deferred),EXCLUSION_REASON_DISTRIBUTION=dict(collections.Counter(r['reason'] for r in deferred)),UNRESOLVED_SUBJECTS=len(unresolved),PRODUCTION_READY_SUBJECTS=0,VERIFIED_EXISTING_PACKAGES_REUSABLE=len(reuse),REMAINING_PACKAGES_TO_GENERATE=n-len(reuse),PLANNED_FINAL_EXPERIMENTAL_UNITS=n*90,PLANNED_CONDITION_EXECUTIONS=n*90*4,TOTAL_DISCOVERED_CANDIDATES=len(candidates),APPROVAL_STATUS='PENDING',EXPERIMENT_READY_FOR_EXECUTION='NO',saved_artifact_family_count_matches=56,selected_previously_flagged_risks=sum(key(s) in risks for s in selected),removed_validation_rows=sum(len(base_splits[k]['validation'])-len(sp['validation']) for k,sp in amendments.items() if k in {key(s) for s in selected}),limitation='This is an actual positive selection and complete triage, not proof that unresolved candidates are intrinsically incompatible or that no larger cohort can be recovered under new approved protocols.')
 save('summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
