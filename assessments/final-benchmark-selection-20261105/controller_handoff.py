"""Prepare pending controller bindings; never approve a dataset or run a unit."""
import json,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];sys.path[:0]=[str(OUT),str(ROOT),str(ROOT/'src')]
from production import OUTPUT,digest,sha
from tools.expanded_v9.controller import enumerate_units,verify_source
from tools.expanded_v9.common import environment_snapshot

def read(p):return json.loads(Path(p).read_text())
def write(name,x):(OUT/name).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def main():
 subjects=read(OUT/'bound_source_subjects.json')['subjects'];cohort=dict(status='PENDING',provenance='ARCHIVE_DERIVED',subject_count=98,subjects=subjects)
 for s in subjects:verify_source(s)
 write('controller_cohort_PENDING.json',cohort)
 units=enumerate_units(cohort);assert len(units)==8820
 write('conditional_unit_manifest_NOT_AUTHORIZED.json',dict(status='NOT_AUTHORIZED',subject_count=98,unit_count=8820,condition_execution_count=35280,N=30,D=22,rates=[.05,.10,.20],seeds=list(range(101,3031,101)),units=units))
 plan=read(OUT/'production_plan.json');oldroot=Path(plan['output']);plan['output']=str(OUTPUT)
 for r in plan['fresh']:r['output']=str(OUTPUT/Path(r['output']).relative_to(oldroot))
 write('production_plan.json',plan)
 write('controller_parameters_PENDING.json',dict(N=30,D=22,seeds=list(range(101,3031,101)),noise_rates=[.05,.10,.20]))
 write('controller_environment.json',environment_snapshot())
 runtime=dict(whole_unit_seconds=900,c_oracle_seconds=2,c_grace_seconds=2,levenshtein_seconds=2,other_quixbugs='remaining_unit_deadline',memory_bytes=1536*1024**2,process_limit=4096,automatic_retry=False,max_concurrent_units=1,memory_management=dict(mode='EXACT_DOCUMENT_COUNT_REPLAY_GC',collection_interval_fits=100,max_entries=4096,max_features=250000))
 write('controller_runtime_POLICY_PENDING.json',runtime)
 implementation=[dict(path=str(p),sha256=sha(p)) for folder in ['src','tools'] for p in sorted((ROOT/folder).rglob('*.py'))]
 write('controller_implementation.json',implementation)
 protocol=OUT/'FINAL_PROTOCOL_PENDING.md';protocol.write_text('''# Final fixed-evidence protocol - PENDING\n\n98 archive-derived identities / 93 configurations. Exact sources and splits are bound in this workspace. N=30, D=22; rates .05/.10/.20; thirty seeds 101 through 3030 step101. Each unit pairs NC/RND/SISON/FULL on fixed inputs and noise, with equal actual SISON/RND trusted queries. Invalid inputs, UB, crashes, timeouts and inconclusive observations remain unlabelled. No automatic replacement/retry. Report realized doses/aliases and configuration-aware sensitivity.\n\nAll new D1/D2/D6 decisions require researcher approval. Inherited D3/D4/D5/D7 choices must be explicitly evidence-bound in the final controller record. Dataset acceptance requires 98 complete externally verified production packages, including nine immutable reused packages, plus resolution/acceptance of material source-safety concerns. The two recovered 393A subjects have prior memory/resource failures and require review under the proposed final resource mode; they are not excluded for slow detector performance. The runtime policy here is proposed, not approved.\n\nDataset acceptance, final protocol freezing, external human attestation and an exact first-batch authorization remain pending. This file grants no execution authority.\n''')
 campaign=dict(population_count=98,approval=str(OUT/'FINAL_EXECUTION_APPROVAL_PENDING.json'),cohort=str(OUT/'controller_cohort_PENDING.json'),split=str(OUT/'bound_splits.json'),protocol=str(protocol),parameters=str(OUT/'controller_parameters_PENDING.json'),implementation=str(OUT/'controller_implementation.json'),production_dataset=str(OUTPUT/'dataset_ACCEPTED_BY_RESEARCHER.json'),unit_manifest=str(OUT/'conditional_unit_manifest_NOT_AUTHORIZED.json'),runtime_policy=str(OUT/'controller_runtime_POLICY_PENDING.json'),environment=str(OUT/'controller_environment.json'),environment_sha256=digest(environment_snapshot()),algorithm_sha256=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}),output=str(ROOT/'results/expanded-fixed-v9/v11/final-selection-98-20261105'))
 write('final_campaign_PENDING.json',campaign)
 decisions=[dict(id='D'+str(i),researcher_approval_status='PENDING',chosen_option=None,human_authorization_evidence=dict(path=None,sha256=None)) for i in range(1,8)]
 bindings={k:dict(path=campaign[k],sha256=sha(campaign[k]) if Path(campaign[k]).is_file() else None,approval_status='PENDING') for k in ['cohort','split','protocol','parameters','implementation','production_dataset','unit_manifest','runtime_policy','environment']};bindings['campaign']=dict(path=str(OUT/'final_campaign_PENDING.json'),sha256=sha(OUT/'final_campaign_PENDING.json'),approval_status='PENDING')
 write('FINAL_EXECUTION_APPROVAL_PENDING.json',dict(scope='EXPANDED_ARCHIVE_FIXED_EVIDENCE_V11',decisions=decisions,bindings=bindings,final_execution_authorized=False,signature=None,final_execution_authorization=None,batches=[]))
 # Refresh only the still-pending, newly created generation review to bind the final concrete engineering files.
 cfg=read(OUT/'approval_configuration.json');cfg['output']=str(OUTPUT)
 for name in ['production.py','engineering.py','production_plan.json','conditional_unit_manifest_NOT_AUTHORIZED.json','test_handoff.py','controller_cohort_PENDING.json','controller_handoff.py']:
  cfg['bindings'][name]=dict(path=str(OUT/name),sha256=sha(OUT/name))
 write('approval_configuration.json',cfg);r=read(OUT/'RESEARCHER_APPROVAL_PENDING.json');assert r['generation_approval']=='PENDING';r['configuration']=cfg;r['configuration_sha256']=digest(cfg);write('RESEARCHER_APPROVAL_PENDING.json',r)
 write('controller_schema_compatibility.json',dict(status='PASS',subjects_source_and_suite_verified=98,units_exactly_equal_existing_enumerator=True,unit_count=len(units),production_namespace_accepted_by_existing_controller=OUTPUT.is_relative_to(ROOT/'data/expanded-production-candidates-v11'),dataset_acceptance_pending=True,final_batch_authorization_pending=True,not_a_final_authorization=True))
if __name__=='__main__':main()
