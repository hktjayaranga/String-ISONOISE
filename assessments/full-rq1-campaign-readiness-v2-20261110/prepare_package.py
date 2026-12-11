"""Additive static package builder. No benchmark, learner, compiler or cgroup execution."""
from pathlib import Path
import json,string
from tools.full_rq1_campaign_v2.common import *
from tools.full_rq1_campaign_v2.compatibility import build_matrix
from tools.full_rq1_campaign_v2.training import original_cases,prepare
from tools.full_rq1_campaign_v2.isolation import configuration_receipt
from tools.full_rq1_campaign_v2.calibration import FLAGS
from tools.full_rq1_campaign_v2.builder import preparation_manifest,authorization_template
from tools.full_rq1_campaign_v2.domain import POLICY
from tools.full_rq1_validation_v4.contract import domain_for
from tools.full_rq1_stage_c3_v1.contract import input_identity

OUT=Path(__file__).resolve().parent

def put(name,value):
 path=OUT/name
 if path.exists():require(load(path)==value,'Refuse to rewrite previously prepared binding: '+str(path))
 else:new_json(path,value)
 return {'path':str(path),'sha256':sha(path)}

ranks=load(RANKED)['ranked_candidates'];previous=load(ROOT/'assessments/full-rq1-automated-campaign-v1-20261110/RQ1_DETAILED_RANK_FRONTIER_23_v1.json')
lookup={r['canonical_identity']:dict(r,benchmark_family=f) for f,rows in ranks.items() for r in rows}
frontier=[dict(r,benchmark_family=f) for f,n in zip(FAMILIES,(5,8,8,4)) for r in ranks[f][:n]]
conditional={FAMILIES[0]:(2,3,5),FAMILIES[1]:(1,5,7),FAMILIES[2]:(4,7,8),FAMILIES[3]:(1,2,3)}
selected=[r for r in frontier if r['rank_in_family'] in conditional[r['benchmark_family']]]
assert len(selected)==12
training_root=OUT/'training_snapshots'
if training_root.exists():
 bindings=load(training_root/'training_bindings.json')
 for r in frontier:require(load(bound(bindings[r['canonical_identity']]))['cases']==original_cases(r),'Preserved training snapshot differs')
else:bindings=prepare([r['canonical_identity'] for r in frontier],training_root)
policy=load(ROOT/'assessments/full-rq1-automated-campaign-v1-20261110/RQ1_RESOURCE_POLICY_PENDING_v1.json')
policy.update(schema='full-rq1-campaign-resources-v2',c_diagnostic_address_space_bytes=32*2**40,
              c_diagnostic_dispatch='CONTROLLER_PRIVATE_VALIDATED_RPC_V2',run_wall_seconds=3600,service_seconds_per_job=4500,
              status='PENDING_RESEARCHER_APPROVAL_AND_HOST_CALIBRATION')
prep_policy=put('PREPARATION_RESOURCE_POLICY_PENDING.json',policy)
learning=copy=None
learning=dict(policy,run_wall_seconds=4500,service_seconds_per_job=4500)
learning_policy=put('LEARNING_RESOURCE_POLICY_PENDING.json',learning)
compiler={'path':str(Path('/usr/bin/gcc-13').resolve()),'sha256':sha('/usr/bin/gcc-13')}
contracts={'status':'PENDING','researcher_name':None,'review_date':None,'confirmation':None,'subjects':{}}
query_policy=put('NATIVE_QUERY_POLICY_DECISION_PENDING.json',{
 'status':'PENDING','policy':POLICY,'researcher_name':None,'review_date':None,'confirmation':None,
 'upstream_semantics_unchanged':True,'unlabelled_invalid_execution':True,
 'recommended_interpretation':'Defined exact buggy/reference output agreement on explicitly reviewed learning domains; retain original narrower validation populations. Not abstract task correctness.',
 'known_limitations':['IVP native alphanumerics exceed its documented parentheses precondition; broader defined-reference agreement requires explicit approval.',
                      'Exact LCS reference string agreement is not equivalence of all valid longest common subsequences.',
                      'No native query filtering, replacement, truncation, or label fabrication. A guard violation leaves a run incomplete.',
                      'Alphabet coverage alone is neither proof of execution-domain closure nor an eligibility criterion.'],
 'required_confirmation':'I approve the bound cross-family native-query/source-reference agreement policy, exact source contracts and unchanged fuzzer semantics; invalid executions remain unlabelled. This does not authorize execution.'})
rankdec={'status':'PENDING','researcher_name':None,'review_date':None,'confirmation':None,'decisions':{}}
conditional_ids={r['canonical_identity'] for r in selected}
for r in frontier:
 if r['rank_in_family']<max(conditional[r['benchmark_family']]) and r['canonical_identity'] not in conditional_ids:
  old=next((c for c in previous['candidates'] if c['canonical_identity']==r['canonical_identity']),{})
  category=(old.get('prior_detailed_review') or {}).get('static_review_category','SOURCE_REVIEW_REQUIRED')
  reason=({'Codeflaws':{1:'Required original 100-byte scanf %s token exceeds s[100] including NUL; preserve all original cases.',4:'tag[10] indexed by s[i]-A for isalpha: native letters outside A..J can be out of bounds.'}}.get(r['benchmark_family'],{}).get(r['rank_in_family']) or category)
  if r['benchmark_family']=='IntroClass Checksum' and r['rank_in_family']==3:
   reason='Original proposed two-digit domain does not cover the full original suite/native queries and analytically yields no FAIL support. Broadening merely to manufacture FAIL is forbidden; consistent broader source/reference agreement needs a separate decision.'
  rankdec['decisions'][r['canonical_identity']]={'canonical_identity':r['canonical_identity'],'status':'PENDING_RESEARCHER_DISPOSITION','reason':reason,
    'source_sha256':{role:r[role+'_sha256'] for role in ('buggy','golden')},'formal_exclusion_recorded':False}
rank_ref=put('RANK_FRONTIER_DECISIONS_PENDING.json',rankdec)
# Prepare domains and identity-only envelopes without generating any new validation case.
subjects=[];printable=''.join(chr(i) for i in range(32,127));allrows=[]
for original in frontier:
 s=dict(original);f=s['benchmark_family'];rank=s['rank_in_family'];cases=original_cases(s);values=[r[0] for r in cases]
 old=next((c for c in previous['candidates'] if c['canonical_identity']==s['canonical_identity']),{})
 static=(old.get('prior_detailed_review') or {}).get('static_review_category')
 entry=dict(s,source_review_status=static or 'STATIC_REVIEW_ONLY',training=bindings[s['canonical_identity']],
            original_cases=len(cases),distinct_original_input_identities=len({input_identity(v) for v in values}),
            maximum_component_length=max(max(map(len,v)) for v in values),required_evidence=['Exact source/domain contract approval','Independently reconstructed source-defined training labels and failing seed','No invalid execution on required preflight inputs','Live private-host readback','Representative full-learning pilot outcome'],
            status='PENDING_EVIDENCE',formal_exclusion=False,conditional_candidate=s['canonical_identity'] in conditional_ids)
 if f=='Codeflaws' and rank==1:
  entry['confirmed_unsafe_required_inputs']=[]
  for p in sorted(Path(s['original_test_suite_path']).glob('*input-*')):
   value=p.read_text().rstrip('\n');token=value.split()[0] if value.split() else ''
   if len(token.encode())+1>100:entry['confirmed_unsafe_required_inputs'].append({'path':str(p),'file_sha256':sha(p),'input_sha256':input_identity([value]),'consumed_token_bytes':len(token.encode()),'required_buffer_bytes':len(token.encode())+1,'declared_buffer_bytes':100})
  assert len(entry['confirmed_unsafe_required_inputs'])==4
 if f=='Codeflaws' and rank==4:entry['native_source_conflict']='Both sources access tag[s[i]-A] after isalpha; A..J only, native fuzzer emits other letters. Requires a prospective rank/domain decision.'
 if s['canonical_identity'] not in conditional_ids:
  allrows.append(entry);continue
 s['training']=bindings[s['canonical_identity']];s['configuration_identity']=digest([s['buggy_sha256'],s['golden_sha256'],s['original_test_suite_sha256']])
 s['maximum_prescan_inputs']=len(cases);s['source_guards']={};s['no_confirmed_unsafe_required_input']=True
 if f=='QuixBugs':
  s['domain']={'transport':'PYTHON_TYPED_JSON','components':[{'min_length':0,'max_length':255,'alphabet':printable if rank==1 else printable.replace('_',''),'first_alphabet':printable if rank==1 else printable.replace('_','')} for _ in values[0]]}
  s['validation_domain']=domain_for(f,rank);s['output_contract']='PYTHON_BOOL' if rank==1 else 'PYTHON_TYPED_JSON'
  s['python_return_type']={1:'bool',2:'int',3:'str'}[rank];s['python_function']=s['subject_identifier']
  s['python_execution']={'interpreter_path':str(ROOT/'.venv/bin/python'),'interpreter_sha256':sha(ROOT/'.venv/bin/python')}
 else:
  limit=127 if f=='Codeflaws' and rank==2 else 100000 if f=='Codeflaws' and rank==3 else 104 if f=='Codeflaws' else 255 if f=='IntroClass Syllables' else 4094 if rank==7 else 999999
  s['domain']={'transport':'GNU_ECHO_LITERAL_EQUIVALENT','components':[{'min_length':1 if f=='Codeflaws' and rank==3 else 0,'max_length':limit,'alphabet':printable,'first_alphabet':printable}]}
  if f=='Codeflaws':
   alphabet=string.ascii_lowercase if rank==2 else '.'+string.ascii_uppercase if rank==3 else string.ascii_letters
   s['validation_domain']={'transport':'GNU_ECHO_ONE_ARGUMENT','components':[{'min_length':1,'max_length':100,'alphabet':alphabet,'first_alphabet':alphabet}]}
   if rank==5:s['source_guards']={'scanf_s_requires_token':True,'scanf_s_buffer_bytes':105}
  else:
   s['validation_domain']=domain_for(f,rank)
   s['source_guards']={'scanf_s_requires_token':True,'scanf_s_buffer_bytes':(20 if rank==7 else 21) if f=='IntroClass Syllables' else 4095 if rank==7 else 1000000}
  s['output_contract']='C_FULL_STDOUT';s['c_execution']={'compiler_path':compiler['path'],'compiler_sha256':compiler['sha256'],**{mode+'_flags':flags for mode,flags in FLAGS.items()}}
 s['allowed_characters']=printable if len(values[0])==1 else printable.replace('_','')
 unique=[list(v) for v in dict.fromkeys(map(tuple,values))]
 # Existing IVP validation/envelope remains byte-identical. For other candidates,
 # envelope lexical space covers BOTH the full original suite and validation domain.
 if f=='QuixBugs' and rank==1:
  oldm=load(ROOT/'assessments/full-rq1-envelope-freeze-clean-003-v1-20261110/DISPOSABLE_CLEAN_MANIFEST_PENDING_v3.json')
  # Reuse exact accepted-dataset envelope reference from its freeze artifact provenance.
  matrix_row=next(r for r in previous['candidates'] if r['canonical_identity']==s['canonical_identity'])
  frozen=ROOT/'assessments/full-rq1-envelope-freeze-clean-003-v1-20261110/IVP_ENVELOPE_001_VERIFIED_FROZEN_DATASET_v1.json'
  # Find the pinned envelope by its subject and original accepted construction, no guessed new input identities.
  old_collection=ROOT/'assessments/full-rq1-validation-envelope-001-preparation-v1-20261109'
  candidates=[]
  for p in old_collection.glob('*.json'):
   v=load(p)
   if v.get('schema')=='full-rq1-query-envelope-v1' and v.get('canonical_subject')==s['canonical_identity']:candidates.append(p)
  require(len(candidates)==1,'Ambiguous accepted IVP envelope reference')
  s['envelope_config']={'path':str(candidates[0]),'sha256':sha(candidates[0])}
  s['validation']={'path':str(frozen),'sha256':sha(frozen)};s['validation_kind']='IVP_ENVELOPE_ACCEPTED'
  accepted=ROOT/'assessments/full-rq1-envelope-freeze-clean-003-v1-20261110/DATASET_RESEARCHER_ACCEPTANCE_PENDING_v1.json'
  s['validation_acceptance']={'path':str(accepted),'sha256':sha(accepted)}
 else:
  envelope_domain=dict(s['domain'],transport='PYTHON_TYPED_JSON' if f=='QuixBugs' else 'GNU_ECHO_ONE_ARGUMENT')
  delta=Path('/home/thilina-jayaranga/Documents/grammar2fix/Utils/DeltaMinimize.py')
  cfg={'schema':'full-rq1-query-envelope-v1','canonical_subject':s['canonical_identity'],'family':f,
    'source_paths':{r:s[r+'_program_path'] for r in ('buggy','golden')},'source_sha256':{r:s[r+'_sha256'] for r in ('buggy','golden')},
    'training_suite_path':s['training']['path'],'training_suite_sha256':s['training']['sha256'],
    'upstream_delta_path':str(delta),'upstream_delta_sha256':sha(delta),'domain':envelope_domain,'output_contract':s['output_contract'],
    'original_suite_inputs':unique,'training_inputs':unique,'planned_prescan_inputs':unique,'protected_seed_candidates':unique}
  from tools.full_rq1_collision_v2.envelope import validate_config
  validate_config(cfg)
  s['envelope_config']=put('envelopes/'+digest(s['canonical_identity'])[:24]+'.json',cfg)
 s['prescan_isolation_kind']='CONFIGURATION_ONLY_NO_EXECUTION'
 s['prescan_isolation']=put('isolation/'+digest(s['canonical_identity'])[:24]+'.json',configuration_receipt(s))
 s['query_policy_approval']=query_policy
 s['rank_frontier_decisions']=[{'canonical_identity':r['canonical_identity'],'approval':rank_ref} for r in ranks[f] if r['rank_in_family']<rank and r['canonical_identity'] not in conditional_ids]
 contracts['subjects'][s['canonical_identity']]={'canonical_identity':s['canonical_identity'],'status':'PENDING_RQ1_SOURCE_CONTRACT',
  'native_query_policy':POLICY,'domain':s['domain'],'validation_domain':s['validation_domain'],
  'source_sha256':{r:s[r+'_sha256'] for r in ('buggy','golden')},'training_sha256':s['training']['sha256'],
  'envelope_config_sha256':s['envelope_config']['sha256'],'output_contract':s['output_contract'],
  'source_guards':s['source_guards'],'execution':s.get('python_execution',s.get('c_execution')),
  'defined_reference_agreement_acknowledged':False,'static_source_contract_requires_researcher_review':True}
 entry.update(proposed_learning_domain=s['domain'],proposed_validation_domain=s['validation_domain'],proposed_source_guards=s['source_guards'],
              accepted_validation_inputs=64 if f=='QuixBugs' and rank==1 else 0,
              missing_validation='NONE_FOR_EXISTING_NARROW_IVP_VALIDATION' if f=='QuixBugs' and rank==1 else 'New separately authorized class-blind collection with at least 20 valid inputs and 5 per class; then researcher acceptance.')
 entry['required_evidence']+=['Native query-domain methodological decision','All higher-rank dispositions before selecting this candidate']
 subjects.append(s);allrows.append(entry)
contract_ref=put('SOURCE_CONTRACTS_PENDING.json',contracts)
for s in subjects:s['domain_approval']=contract_ref
board=put('COHORT_EVIDENCE_AND_RANK_FRONTIER.json',{'status':'NO_FINAL_12_COHORT_FROZEN','candidate_frame_sha256':UNIVERSE_SHA,
 'ranked_metadata_sha256':RANKED_SHA,'examined_frontier':25,'verified_final_eligible_subjects':0,
 'conditional_candidates_not_selected':{f:[s['canonical_identity'] for s in subjects if s['benchmark_family']==f] for f in FAMILIES},
 'accepted_prospective_validation_bindings':1,'missing_conditional_validation_bindings':11,
 'unapproved_higher_rank_dispositions':len(rankdec['decisions']),'rows':allrows})
put('COHORT_BINDINGS_CONDITIONAL_NOT_FROZEN.json',{'status':'PENDING_EVIDENCE_AND_DECISIONS','subjects':subjects,'execution_authorized':False})
missing=[s for s in subjects if not s.get('validation')]
manifest=preparation_manifest('VALIDATION',missing,prep_policy,str(ROOT/'data/full-rq1-campaign-preparation-validation-v2-001'),rank_context_subjects=subjects)
put('VALIDATION_BATCH_MANIFEST_PENDING.json',manifest)
put('VALIDATION_BATCH_AUTHORIZATION_PENDING.json',authorization_template(manifest,OUT/'VALIDATION_BATCH_MANIFEST_PENDING.json'))
calibration=preparation_manifest('CALIBRATION',[],prep_policy,str(ROOT/'data/full-rq1-campaign-preparation-calibration-v2-001'),compiler=compiler)
put('CALIBRATION_MANIFEST_PENDING.json',calibration)
put('CALIBRATION_AUTHORIZATION_PENDING.json',authorization_template(calibration,OUT/'CALIBRATION_MANIFEST_PENDING.json'))
matrix=build_matrix();matrix.update(schema='full-rq1-campaign-compatibility-v2',current_review_package=str(OUT),new_frontier_review_sha256=board['sha256'])
for row in matrix['rows']:
 extra=next((r for r in allrows if r['canonical_identity']==row['canonical_identity']),None)
 if extra:row['campaign_v2_review']=extra
put('COMPATIBILITY_ALL_348.json',matrix)
put('IMPLEMENTATION_SHA256.json',{'implementation':implementation(),'implementation_list_sha256':digest(implementation())})
print(json.dumps({'status':'PENDING_ONLY','conditional_candidates':len(subjects),'missing_validation_jobs':len(missing),'rank_decisions':len(rankdec['decisions']), 'implementation_list_sha256':digest(implementation())}))
