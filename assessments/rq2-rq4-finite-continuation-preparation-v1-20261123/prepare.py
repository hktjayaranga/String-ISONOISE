"""Metadata-only preparation. Never launches an experimental or subject process."""
import json,hashlib,collections,shutil
from pathlib import Path
from tools.expanded_v9.common import environment_snapshot,digest
R=Path(__file__).resolve().parents[2]; H=Path(__file__).resolve().parent
A=R/'assessments/final-experiment-95-v1-20261106'; AUD=R/'assessments/rq2-rq4-resumption-audit-v1-20261123'
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(n,v): (H/n).write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
def bind(p):return dict(path=str(p),sha256=sha(p))
old=read(A/'final_95_campaign_PENDING.json'); expected=read(old['environment']); current=environment_snapshot()
difference={k:dict(old=expected[k],new=current[k]) for k in expected if expected[k]!=current[k]}
assert set(difference)=={'platform'} and current['platform']=='Linux-7.0.0-43-generic-x86_64-with-glibc2.43'
put('ENVIRONMENT_CURRENT.json',current)
put('ENVIRONMENT_AMENDMENT_PENDING.json',dict(status='PENDING_RESEARCHER_APPROVAL_AND_SYNTHETIC_QUALIFICATION',historical_environment=bind(Path(old['environment'])),prospective_environment=bind(H/'ENVIRONMENT_CURRENT.json'),differences=difference,scientific_equivalence_claim=False,scientific_algorithm_sha256=old['algorithm_sha256'],required_qualification='kernel_process_resource_v1',qualification_script=str(H/'qualify_runtime.py'),policy='Exact prospective fingerprint; unchanged scientific dependencies and source. Qualify process supervision/resource semantics before any scientific unit. No historical fingerprint relaxed.'))
accepted=read(old['accepted_manifest']); packages=read(old['production_dataset'])['subjects']; pmap={(s['family'],s['subject_id']):s for s in packages}
group=collections.defaultdict(list)
for s in accepted['subjects']:group[s['configuration_identity']].append(s)
families=['Codeflaws','IntroClass Syllables','IntroClass Checksum','QuixBugs']
reps=sorted([min(v,key=lambda s:(s['benchmark_family'],s['subject_identifier'])) for v in group.values()],key=lambda s:(families.index(s['benchmark_family']),s['configuration_identity'],s['subject_identifier']))
history=read(AUD/'INDEPENDENT_STATUS_AND_ARITHMETIC.json')['units']; done={u['unit_id'] for u in history}
grid=read(old['unit_manifest'])['units']; gmap={(u['family'],u['subject_id'],u['rate'],u['seed']):u for u in grid}
proposal_path=R/'assessments/post-12-scientific-decision-v1-20261106/MATCHED_36_PROPOSAL_v1.json'; proposal=read(proposal_path)
matched={u['unit_id'] for u in proposal['units']}; matchedconfigs={s['configuration_identity'] for s in proposal['subjects']}
selected=[]
noise_evidence={}
for key,p in pmap.items():
    a=[v for v in p['artifacts'] if Path(v['path']).name in ['noise_90.json','all_90_noise_replay.json']]
    assert len(a)==1 and sha(a[0]['path'])==a[0]['sha256']
    v=read(a[0]['path']);assert v['status']=='PASS' and v['units_checked']==90
    noise_evidence[key]=(a[0],{(n['requested_rate'],n['base_seed']):n for n in v['units']})
for s in reps:
    p=pmap[s['benchmark_family'],s['subject_identifier']]
    selected.append(dict(family=s['benchmark_family'],subject_id=s['subject_identifier'],configuration_identity=s['configuration_identity'],selection='LEXICAL_SUBJECT_REPRESENTATIVE_WITHIN_EXACT_CONFIGURATION',source=bind(Path(s['frozen_selected_subject']['buggy_program_path'])),reference=bind(Path(s['frozen_selected_subject']['golden_program_path'])),package_manifest_sha256=p['package_manifest_sha256'],split_sha256=p['split_sha256'],validation_sha256=p['validation_sha256'],evidence=p['evidence'],matched_stratum=s['configuration_identity'] in matchedconfigs))
put('CANDIDATE_CONFIGURATION_MANIFEST.json',dict(status='PROPOSED_NOT_AUTHORIZED',accepted_manifest=bind(Path(old['accepted_manifest'])),accepted_subjects=95,distinct_configurations=len(selected),representatives=selected,family_counts=dict(collections.Counter(s['family'] for s in selected)),selection_rule='Census of all accepted exact configuration identities; lexicographically smallest (family, subject_identifier) within each. No observed metric or runtime ranks candidates. First three frozen base seeds, all three rates.'))
panel=[]
for s in selected:
    for rate in [.05,.1,.2]:
        for seed in [101,202,303]:
            u=dict(gmap[s['family'],s['subject_id'],rate,seed]); u.update(configuration_identity=s['configuration_identity'],stratum='ORIGINAL_MATCHED_36' if s['matched_stratum'] else 'CONFIGURATION_CENSUS_COMPLEMENT',historical_consumed=u['unit_id'] in done,output=str(Path(old['output'])/u['unit_id']),source_sha256=s['source']['sha256'],reference_sha256=s['reference']['sha256'],package_manifest_sha256=s['package_manifest_sha256'],split_sha256=s['split_sha256'],validation_sha256=s['validation_sha256']); a,ns=noise_evidence[s['family'],s['subject_id']];n=ns[rate,seed];u.update(noise_evidence=a,noise_seed=n['noise_seed'],planned_flip_count=n['actual_flips'],mutable_count=n['mutable_count']);panel.append(u)
assert len(panel)==810 and {u['unit_id'] for u in panel if u['historical_consumed']}==done
new={u['unit_id']:u for u in panel if not u['historical_consumed']}
ordered=[new[u['unit_id']] for u in proposal['units']]
assert {u['unit_id'] for u in ordered}==matched
ordered += [u for u in panel if u['unit_id'] in new and u['unit_id'] not in matched and u['seed']==101]
ordered += [u for u in panel if u['unit_id'] in new and u['unit_id'] not in matched and u['seed']!=101]
assert len(ordered)==len({u['unit_id'] for u in ordered})==797
for i,u in enumerate(ordered):
    assert not Path(u['output']).exists()
    u['order']=i+1;u['stage']='MATCHED_36' if i<36 else 'CONFIGURATION_BREADTH_101' if u['seed']==101 else 'REPEATED_NOISE_202_303'
put('BALANCED_PANEL_810.json',dict(note='Analytical panel only. Historical cells are reused as evidence, never rerun; prospective-only results also mandatory.',units=panel))
admin=R/'results/expanded-fixed-v9/v11/continuation-90config-v1-20261123'
resource=read(old['runtime_policy'])
put('CAMPAIGN_OPERATIONAL_LIMITS.json',dict(whole_unit_seconds=900,max_new_units=797,unit_deadline_sum_seconds=797*900,overall_live_process_seconds=216*3600,qualification_timeout_seconds=30,independent_verifier_seconds_per_unit=120,reporting_seconds=3600,min_free_disk_bytes=10*1024**3,max_new_output_bytes=10*1024**3,verification_output=str(admin),max_concurrent_units=1,no_retry=True,no_substitution=True,first_terminal_failure_stops_campaign=True,interruption_policy='Stop. Existing partial/complete claims never retried; any later session needs explicit remaining-scope decision.',stage_transition='Only all prior completed units independently verified, integrity/runtime/resource gates pass; never inspect scientific favorability.'))
put('ORDERED_CAMPAIGN_MANIFEST.json',dict(status='PROPOSED_NOT_AUTHORIZED',scope='FIXED_EVIDENCE_OD_DETECTION_QUERY_RECOVERY',unit_count=797,configuration_count=90,accepted_subject_count=95,selected_subject_count=90,reused_historical_units=13,analytical_panel_cells=810,original_matched_proposal=bind(proposal_path),original_grid=bind(Path(old['unit_manifest'])),candidate_manifest=bind(H/'CANDIDATE_CONFIGURATION_MANIFEST.json'),environment=bind(H/'ENVIRONMENT_CURRENT.json'),environment_amendment=bind(H/'ENVIRONMENT_AMENDMENT_PENDING.json'),analysis=bind(H/'ANALYSIS_CONTRACT.json'),operational_limits=bind(H/'CAMPAIGN_OPERATIONAL_LIMITS.json'),resource_policy=bind(Path(old['runtime_policy'])),administrative_output=str(admin),stages=[dict(name=n,unit_count=sum(u['stage']==n for u in ordered)) for n in ['MATCHED_36','CONFIGURATION_BREADTH_101','REPEATED_NOISE_202_303']],units=ordered))
put('FINITE_BATCH_PENDING.json',dict(status='PENDING_RESEARCHER_APPROVAL',unit_ids=[u['unit_id'] for u in ordered]))
implementation=read(old['implementation'])
for n in ['continuation_controller.py','qualify_runtime.py','verify_completed_unit.py','produce_results.py']:
    implementation.append(bind(H/n))
put('IMPLEMENTATION_FINGERPRINTS.json',implementation)
c=dict(old,approval=str(H/'RESEARCHER_APPROVAL_PENDING.json'),environment=str(H/'ENVIRONMENT_CURRENT.json'),environment_sha256=digest(current),implementation=str(H/'IMPLEMENTATION_FINGERPRINTS.json'),continuation_manifest=str(H/'ORDERED_CAMPAIGN_MANIFEST.json'),environment_amendment=str(H/'ENVIRONMENT_AMENDMENT_PENDING.json'),analysis_contract=str(H/'ANALYSIS_CONTRACT.json'),operational_limits=str(H/'CAMPAIGN_OPERATIONAL_LIMITS.json'))
put('OFFICIAL_CAMPAIGN_PENDING.json',c)
approval=read(A/'NEXT_FINITE_BATCH_APPROVAL_12_v1_PENDING.json')
approval['final_execution_authorized']=False;approval['signature']=None;approval['final_execution_authorization']=None
for k,b in approval['bindings'].items():
    p=H/'FINITE_BATCH_PENDING.json' if k=='batch' else H/'OFFICIAL_CAMPAIGN_PENDING.json' if k=='campaign' else Path(c[k])
    approval['bindings'][k]=dict(**bind(p),approval_status='PENDING')
for k,n in [('continuation_manifest','ORDERED_CAMPAIGN_MANIFEST.json'),('environment_amendment','ENVIRONMENT_AMENDMENT_PENDING.json'),('analysis_contract','ANALYSIS_CONTRACT.json'),('operational_limits','CAMPAIGN_OPERATIONAL_LIMITS.json')]:approval['bindings'][k]=dict(**bind(H/n),approval_status='PENDING')
for d in approval['decisions']:d['researcher_approval_status']='PENDING';d['human_authorization_evidence']=None
approval['batches']=[dict(**bind(H/'FINITE_BATCH_PENDING.json'),approval_status='PENDING',unit_ids=[u['unit_id'] for u in ordered])]
approval['prospective_scope']='Only 797 exact new IDs, stage0 synthetic qualification followed by all three integrity-gated stages; excludes independent validation collection/evaluation and OG recovery.'
put('RESEARCHER_APPROVAL_PENDING.json',approval)
# Fingerprints include existing package artifacts; no regeneration or result reconstruction.
paths={Path(v['path']) for s in packages for v in s['artifacts']}
paths.update(Path(v['path']) for v in read(old['implementation']))
paths.update(Path(s['frozen_selected_subject'][k]) for s in accepted['subjects'] for k in ['buggy_program_path','golden_program_path'])
paths.update(Path(old[k]) for k in ['environment','protocol','runtime_policy','cohort','split','parameters','production_dataset','unit_manifest','accepted_manifest','dataset_acceptance_receipt','approval'])
paths.update((A/'NEXT_FINITE_BATCH_APPROVAL_12_v1_PENDING.json',proposal_path))
for u in history:
    folder=Path(old['output'])/u['unit_id'];paths.update(p for p in folder.iterdir() if p.is_file())
paths.add(Path(old['output'])/'campaign_checkpoints.jsonl')
put('HISTORICAL_INPUT_FINGERPRINTS.json',{str(p):sha(p) for p in sorted(paths)})
print(json.dumps(dict(new_units=len(ordered),configurations=len(selected),stage_counts=read(H/'ORDERED_CAMPAIGN_MANIFEST.json')['stages'],manifest_sha256=sha(H/'ORDERED_CAMPAIGN_MANIFEST.json'),campaign_sha256=sha(H/'OFFICIAL_CAMPAIGN_PENDING.json'))))
