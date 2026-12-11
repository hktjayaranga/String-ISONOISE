"""Finalize this task's unapproved draft bindings; preserve their earlier development bytes."""
from pathlib import Path
from tools.full_rq1_campaign_v2.common import *
from tools.full_rq1_campaign_v2.builder import preparation_manifest,authorization_template
from tools.full_rq1_campaign_v2.manifest import schedule
OUT=Path(__file__).resolve().parent
names=['PREPARATION_RESOURCE_POLICY_PENDING.json','CALIBRATION_MANIFEST_PENDING.json','CALIBRATION_AUTHORIZATION_PENDING.json',
       'VALIDATION_BATCH_MANIFEST_PENDING.json','VALIDATION_BATCH_AUTHORIZATION_PENDING.json','IMPLEMENTATION_SHA256.json']
saved={name:{'sha256':sha(OUT/name),'value':load(OUT/name)} for name in names}
for name in ('CALIBRATION_AUTHORIZATION_PENDING.json','VALIDATION_BATCH_AUTHORIZATION_PENDING.json'):
 a=saved[name]['value'];require(a['status']=='PENDING' and a['researcher_name'] is None and a['confirmation'] is None,'Cannot revise an approved draft')
if (OUT/'DEVELOPMENT_BINDING_SNAPSHOT_v2.json').exists():require(load(OUT/'DEVELOPMENT_BINDING_SNAPSHOT_v2.json')==saved,'Development snapshot differs')
else:new_json(OUT/'DEVELOPMENT_BINDING_SNAPSHOT_v2.json',saved)
def write(name,value):
 p=OUT/name
 # Only this fresh assessment package's unapproved development files are updated.
 p.write_text(__import__('json').dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
p=saved['PREPARATION_RESOURCE_POLICY_PENDING.json']['value'];p['service_seconds_per_job']=4500
write('PREPARATION_RESOURCE_POLICY_PENDING.json',p);pref={'path':str(OUT/'PREPARATION_RESOURCE_POLICY_PENDING.json'),'sha256':sha(OUT/'PREPARATION_RESOURCE_POLICY_PENDING.json')}
subjects=load(OUT/'COHORT_BINDINGS_CONDITIONAL_NOT_FROZEN.json')['subjects']
compiler={'path':str(Path('/usr/bin/gcc-13').resolve()),'sha256':sha('/usr/bin/gcc-13')}
for phase,name,rows in [('CALIBRATION','CALIBRATION',[]),('VALIDATION','VALIDATION_BATCH',[s for s in subjects if not s.get('validation')])]:
 root=ROOT/'data'/('full-rq1-campaign-preparation-calibration-v2-001' if phase=='CALIBRATION' else 'full-rq1-campaign-preparation-validation-v2-001')
 spec={'phase':phase,'subjects':rows,'resource_policy':pref,'output_root':str(root),'compiler':compiler if phase=='CALIBRATION' else None,
       'rank_context_subjects':subjects if phase=='VALIDATION' else None}
 require(load(OUT/(name+'_SPEC_PENDING.json'))==spec,'Preparation spec unexpectedly changed')
 m=preparation_manifest(phase,rows,pref,str(root),compiler=compiler if phase=='CALIBRATION' else None,rank_context_subjects=subjects if phase=='VALIDATION' else None)
 write(name+'_MANIFEST_PENDING.json',m);write(name+'_AUTHORIZATION_PENDING.json',authorization_template(m,OUT/(name+'_MANIFEST_PENDING.json')))
write('IMPLEMENTATION_SHA256.json',{'implementation':implementation(),'implementation_list_sha256':digest(implementation())})
plan=schedule(subjects)
grid={'schema':'CONDITIONAL_DESIGN_NOT_EXECUTABLE','status':'PENDING_ELIGIBILITY_AND_RESEARCHER_DECISIONS',
 'subjects':[{'canonical_identity':s['canonical_identity'],'benchmark_family':s['benchmark_family'],'rank_in_family':s['rank_in_family'],'configuration_identity':s['configuration_identity']} for s in subjects],
 'plan':plan,'planned_learning_runs_if_eligible':1440,'planned_clean':360,'planned_noisy':1080,'planned_paired_comparisons':1080,
 'selected_final_eligible_subjects':0,'cohort_is_not_frozen':True,'execution_authorized':False}
require(load(OUT/'CONDITIONAL_CAMPAIGN_GRID_NOT_EXECUTABLE.json')==grid,'Conditional grid changed')
print({'implementation_list_sha256':digest(implementation()),'calibration_manifest_sha256':sha(OUT/'CALIBRATION_MANIFEST_PENDING.json'),
       'validation_manifest_sha256':sha(OUT/'VALIDATION_BATCH_MANIFEST_PENDING.json')})
