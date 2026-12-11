"""Read-only reconciliation of test results, bindings, historical artifacts and refusal gates."""
import ast,json,subprocess,sys
from pathlib import Path
from tools.full_rq1_campaign_v2.common import *
OUT=Path(__file__).resolve().parent
execution=load(OUT/'FINAL_SYNTHETIC_EXECUTION_v3.json')
require(execution['exit_code']==0 and execution['implementation_sha256']==implementation(),'Tests no longer bind current implementation')
for path,expected in execution['test_sha256'].items():require(sha(path)==expected,'Test source changed after execution')
for p in PACKAGE.glob('*.py'):ast.parse(p.read_text(),str(p))
source=load(OUT/'IMPLEMENTATION_SHA256.json');require(source['implementation']==implementation() and source['implementation_list_sha256']==digest(implementation()),'Implementation inventory mismatch')
policy=load(OUT/'PREPARATION_RESOURCE_POLICY_PENDING.json');learning=load(OUT/'LEARNING_RESOURCE_POLICY_PENDING.json')
from tools.full_rq1_campaign_v2.calibration import values
require(values(policy)==values(learning),'Calibration/source resource values differ between collection and learning proposals')
negative=[]
for prefix in ('CALIBRATION','VALIDATION_BATCH'):
 m=load(OUT/(prefix+'_MANIFEST_PENDING.json'));a=load(OUT/(prefix+'_AUTHORIZATION_PENDING.json'))
 require(a['status']=='PENDING' and a['researcher_name'] is None and a['confirmation'] is None and m['implementation_sha256']==implementation() and
         a['manifest_sha256']==sha(OUT/(prefix+'_MANIFEST_PENDING.json')) and a['implementation_list_sha256']==digest(implementation()) and
         a['resource_policy_sha256']==m['resource_policy']['sha256'] and not Path(m['output_root']).exists(),'Pending authority/manifest/output scope changed')
 for p,expected in m['dependencies'].items():require(sha(p)==expected,'Dependency changed')
 require(not Path(m['host_readiness_root']).exists(),'No new host receipt should exist')
 command=[str(ROOT/'.venv/bin/python'),'-B','-m','tools.full_rq1_campaign_v2.preparation','check','--manifest',str(OUT/(prefix+'_MANIFEST_PENDING.json')),'--authorization',str(OUT/(prefix+'_AUTHORIZATION_PENDING.json'))]
 result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
 require(result.returncode==2 and 'Separate preparation-batch authorization absent' in result.stdout,'Pending authorization did not fail closed')
 negative.append({'command':command,'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
baseline=load(OUT/'PRESERVATION_BASELINE.json');changed=[p for p,h in baseline.items() if not Path(p).is_file() or sha(p)!=h]
require(not changed,'Historical baseline changed: '+repr(changed))
# Rehash all artifacts listed by the accepted 95-package manifest. Never execute its binaries or old workers.
manifest=ROOT/'assessments/final-production-review-20261106/PROPOSED_ACCEPTED_DATASET_MANIFEST.json'
require(sha(manifest)=='1fec49acbb0da089d71a59ea11c6af8786a0c71076bcc886ede1566232b1f45b','Accepted 95 manifest changed')
data=load(manifest);artifact_count=0;package_rows=[]
for s in data['subjects']:
 package=Path(s['production']['package_path']);path=package/'package_manifest.json'
 require(sha(path)==s['production']['package_manifest_sha256'],'Accepted package manifest changed')
 pm=load(path)
 for relative,expected in pm['artifacts'].items():
  p=package/relative
  require(not p.is_symlink() and p.resolve()==p and p.is_relative_to(package) and sha(p)==expected,'Accepted package artifact changed: '+str(p));artifact_count+=1
 package_rows.append({'subject':s['subject'],'package_manifest_sha256':sha(path),'hashed_artifacts':len(pm['artifacts'])})
require(len(package_rows)==95,'Accepted package count changed')
old_results=[p for p in baseline if '/results/expanded-fixed-v9/v11/final-selection-95-v1-20261106/' in p and p.endswith('/result.json')]
require(len(old_results)==13,'Historical result accounting changed')
final={'result':'INDEPENDENT_STATIC_AND_SYNTHETIC_REVIEW_PASS','tests':execution['junit_suites'],
 'implementation_files':len(implementation()),'implementation_list_sha256':digest(implementation()),
 'historical_baseline_files_unchanged':len(baseline),'accepted_packages_preserved':len(package_rows),
 'accepted_package_artifacts_rehashed':artifact_count,'completed_scientific_units_unchanged':13,
 'pending_authorization_rejections':negative,'package_bindings':package_rows,
 'real_benchmark_or_learning_execution_performed':False,'host_service_or_cgroup_changes_performed':False,
 'limits':'Synthetic tests do not demonstrate real cross-family learner completion, host calibration or final cohort eligibility.'}
new_json(OUT/'INDEPENDENT_READINESS_VERIFICATION_v2.json',final)
print(json.dumps({k:v for k,v in final.items() if k not in {'package_bindings','pending_authorization_rejections'}},indent=2))
