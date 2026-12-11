"""Create-only final-selection evidence handoff. No final experiment entry point."""
import argparse,datetime,fcntl,json,os,sys,time
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];BASE=ROOT/'assessments/final-benchmark-selection-20261105';sys.path[:0]=[str(OUT),str(ROOT/'assessments/final-production-authorization-v2-20261106'),str(ROOT),str(ROOT/'src')]
from engineering_v3 import VERSION,POLICY,sha,digest,audit,read_domain
from tools.expanded_v13.common import strict_read as read,create
from tools.expanded_v11.supervision import run
OUTPUT=ROOT/'data/expanded-production-candidates-v11/final-selection-98-boundary-v3-20261106'
CONFIRMATION='I approve the 133-A D2 validation/domain amendment, engineering 1.0.2 continuation binding, new create-only output namespace, D6 amendment and candidate evidence generation only.'

def files(root):return {str(p.relative_to(root)):sha(p) for p in sorted(Path(root).rglob('*')) if p.is_file()}
def authorize(path):
 a=read(path)
 if set(a)!={'schema_version','configuration','configuration_sha256','decisions','generation_approval','researcher'}:raise ValueError('Unexpected approval record schema')
 cfg=read(OUT/'AUTH_V3_APPROVAL_CONFIGURATION.json')
 if cfg['output']!=str(OUTPUT) or cfg['generator_version']!=VERSION or cfg['fresh_count']!=75 or cfg['reuse_count']!=23:raise ValueError('V3 campaign configuration mismatch')
 if a['configuration']!=cfg or a['configuration_sha256']!=digest(cfg):raise ValueError('Exact configuration binding changed')
 for b in cfg['bindings'].values():
  if sha(b['path'])!=b['sha256']:raise ValueError('Bound selection/implementation/resource file changed: '+b['path'])
 for source,expected_sha in read(BASE/'frozen_implementation_bindings.json').items():
  if sha(source)!=expected_sha:raise ValueError('Frozen implementation changed: '+source)
 from tools.expanded_v13.dependencies import snapshot
 if snapshot()!=read(BASE/'runtime_dependencies.json'):raise ValueError('Runtime dependencies changed')
 expected=read(OUT/'AUTH_V3_APPROVAL_DECISIONS.json')
 if [dict(id=d['id'],choice=d['choice']) for d in a['decisions']]!=expected:raise ValueError('Scientific choices changed')
 for d in a['decisions']:
  if d['status']!='APPROVED':raise ValueError(d['id']+' is pending researcher approval')
 if a['generation_approval']!='APPROVED':raise ValueError('Generation approval is pending')
 r=a['researcher']
 if set(r)!={'name','reviewed_on','confirmation'} or not isinstance(r['name'],str) or not r['name'].strip() or r['confirmation']!=CONFIRMATION:raise ValueError('Missing explicit researcher identity/confirmation')
 datetime.date.fromisoformat(r['reviewed_on'])
 return a

def bound_split(identity):
 splits=read(BASE/'bound_splits.json')['subjects']
 original=next(x for x in splits if [x['benchmark_family'],x['subject_identifier']]==list(identity))
 if list(identity)!=['Codeflaws','133-A-bug-18285631-18285709']:return original
 amendment=read(OUT/'split_133A_v3.json')
 if amendment['original_bound_splits_sha256']!=sha(BASE/'bound_splits.json') or amendment['original_split_sha256']!=digest(original):raise ValueError('Original 133-A split changed')
 amended=amendment['amended_split']
 if amended.get('training')!=original.get('training') or amended.get('protected_failing_input')!=original.get('protected_failing_input'):raise ValueError('133-A training/protected identity changed')
 removed={x['path'] for x in amendment['removed']}
 if {Path(x).name for x in removed}!={'heldout-input-pos60','heldout-input-pos61','heldout-input-pos62'}:raise ValueError('Wrong 133-A removal identities')
 removed_cases=[x for x in original['validation'] if x['input_path'] in removed]
 if len(removed_cases)!=3 or [dict(path=x['input_path'],sha256=x['input_sha256'],label=x['label']) for x in removed_cases]!=amendment['removed']:raise ValueError('133-A removed case metadata changed')
 if [x for x in original['validation'] if x['input_path'] not in removed]!=amended['validation']:raise ValueError('133-A validation amendment changed')
 from tools.expanded_v7.packaging import source_input,verify_split
 subject=next(x for x in read(BASE/'bound_source_subjects.json')['subjects'] if [x['benchmark_family'],x['subject_identifier']]==list(identity))
 verify_split(subject,amended)
 reads=[{'function':'scanf','capacity_bytes':100}]
 if any(read_domain(source_input(x),reads) for x in removed_cases):raise ValueError('Removed 133-A case is not source-boundary invalid')
 if any(not read_domain(source_input(x),reads) for x in amended['training']+amended['validation']+[amended['protected_failing_input']]):raise ValueError('Retained 133-A split exceeds source boundary')
 if {x['label'] for x in amended['validation']}!={'PASS','FAIL'}:raise ValueError('133-A validation lost a required class')
 return amended

def validate_request(r):
 if r.get('scope')!='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED':raise ValueError('Disposable evidence cannot be production evidence')
 if r.get('stage')=='discover' or r.get('allow_heldout_for_split_discovery'):raise ValueError('Split discovery is never a production operation')
 plan=read(OUT/'production_plan.json');target=next((x for x in plan['fresh'] if x['subject']==[r['subject']['benchmark_family'],r['subject']['subject_identifier']]),None)
 if target is None or Path(r['output']).resolve()!=Path(target['output']).resolve():raise ValueError('Unbound production identity/output')
 subject=next(x for x in read(BASE/'bound_source_subjects.json')['subjects'] if [x['benchmark_family'],x['subject_identifier']]==target['subject'])
 split=bound_split(target['subject'])
 if r['subject']!=subject or r['split']!=split or r['compiler']!=target['compiler'] or r.get('domain')!=target['domain'] or r['resources']!=POLICY or r.get('generator_version')!=VERSION:raise ValueError('Production source/split/policy differs from exact approved plan')
 if sha(r['authorization'])!=r['authorization_sha256']:raise ValueError('Approval record changed during generation')

def inspect_new(folder):
 folder=Path(folder);request=read(folder/'request.json');validate_request(request);authorize(request['authorization'])
 complete=read(folder/'package_completion.json');manifest=read(folder/'package_manifest.json')
 if complete['status']!='VERIFIED_CANDIDATE_NOT_APPROVED' or complete['manifest_sha256']!=sha(folder/'package_manifest.json'):raise ValueError('Incomplete/failed candidate')
 actual=files(folder);actual.pop('package_manifest.json');actual.pop('package_completion.json')
 if actual!=manifest['artifacts']:raise ValueError('Package membership/hash mismatch')
 from tools.expanded_v7.packaging import verify_mirror,verify_split,validate_generated_evidence,source_input
 from string_isonoise.grammar2fix.evidence_loader import load_evidence
 from tools.expanded_v13.noise_contract import verify_noise
 verify_split(request['subject'],request['split']);receipt=read(folder/'source_receipt.json');verify_mirror(receipt);validate_generated_evidence(folder/'evidence',receipt);e=load_evidence(folder/'evidence')
 generation=read(folder/'evidence/generation_request.json')
 if generation.get('generation_scope')!=request['scope'] or e.metadata['run_id']!=request['run_id'] or not request['run_id'].startswith('v11-production-candidate-v13-final-selection-'):raise ValueError('Wrong fresh production generation provenance')
 observations=[json.loads(l) for l in (folder/'audit_raw.jsonl').read_text().splitlines()];outputs={}
 for row in observations:
  if row['status']!='RETURNED' or row['label'] is not None or row['value_sha256']!=digest(row['value']):raise ValueError('Unlabelled/invalid raw execution or inconsistent output hash')
  outputs.setdefault((tuple(row['input']),row['role']),[]).append(row['value'])
 expected={x:v.value for x,v in e.T.items()}
 for case in request['split']['training']+request['split']['validation']:expected[source_input(case)]=case['label'].capitalize()
 for x,label in expected.items():
  b=outputs.get((x,'buggy'),[]);g=outputs.get((x,'golden'),[])
  if len(b)!=2 or len(g)!=2 or len(set(b))!=1 or len(set(g))!=1 or ('Pass' if b[0]==g[0] else 'Fail')!=label:raise ValueError('Missing repeated raw clean-label proof')
 verify_noise(e,subject=request['subject']['subject_identifier'],saved=read(folder/'noise_90.json'))
 validation=read(folder/'validation.json')
 return dict(subject=[request['subject']['benchmark_family'],request['subject']['subject_identifier']],family=request['subject']['benchmark_family'],subject_id=request['subject']['subject_identifier'],package=str(folder),manifest_sha256=sha(folder/'package_manifest.json'),evidence=str(folder/'evidence'),receipt=receipt,receipt_path=str(folder/'source_receipt.json'),build=read(folder/'build_receipt.json').get('build_root'),validation=validation,validation_sha256=digest(validation),clean_reference_evidence=str(folder/'clean_reference_evidence.jsonl'),clean_reference_sha256=sha(folder/'clean_reference_evidence.jsonl'),artifacts=[dict(path=str(folder/p),sha256=h) for p,h in files(folder).items()])

def check(path):
 authorize(path);plan=read(OUT/'production_plan.json')
 from tools.expanded_v18.verifier import inspect
 for p in plan['reuse']:
  if sha(Path(p['package'])/'package_manifest.json')!=p['manifest_sha256']:raise ValueError('Reused package manifest changed')
  if p['kind']=='ORIGINAL_VERIFIED':inspect(p['package'])
  elif p['kind']=='V2_COMPLETED_VERIFIED':
   from production_v2 import inspect_new
   inspect_new(p['package'])
  else:raise ValueError('Unknown reuse provenance')
 return dict(status='AUTHORIZED_CANDIDATE_GENERATION_ONLY',fresh=len(plan['fresh']),reuse=len(plan['reuse']),final_execution_authorized=False)

def generate(path):
 check(path);plan=read(OUT/'production_plan.json');OUTPUT.mkdir(parents=True,exist_ok=False)
 create(OUTPUT/'claim.json',dict(approval_path=str(Path(path).resolve()),approval_sha256=sha(path),plan_sha256=sha(OUT/'production_plan.json')))
 lock=(OUTPUT/'campaign.lock').open('x');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 subjects={(s['benchmark_family'],s['subject_identifier']):s for s in read(BASE/'bound_source_subjects.json')['subjects']};splits={tuple(x['subject']):bound_split(x['subject']) for x in plan['fresh']};entries=[]
 for target in plan['fresh']:
  identity=tuple(target['subject']);folder=Path(target['output']);folder.mkdir(parents=True,exist_ok=False);started=time.monotonic()
  req=dict(subject=subjects[identity],split=splits[identity],output=str(folder),scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',resources=POLICY,run_id='v11-production-candidate-v13-final-selection-'+digest(identity)[:12],compiler=target['compiler'],domain=target['domain'],authorization=str(Path(path).resolve()),authorization_sha256=sha(path),generator_version=VERSION)
  create(folder/'request.json',req)
  for stage,seconds in [('prepare',60),('build',180),('learn',600),('audit',600)]:
   authorize(path);seconds=min(seconds,1500-(time.monotonic()-started))
   if seconds<=0:raise TimeoutError('Whole-subject generation limit exceeded; no automatic retry')
   request=dict(req,stage_seconds=seconds,stage=stage);p=folder/(stage+'_request.json');create(p,request)
   receipt=run([str(ROOT/'.venv/bin/python'),str(OUT/'engineering_v3.py'),str(p),stage],folder/(stage+'.log'),seconds);create(folder/(stage+'_process.json'),receipt)
   result=read(folder/(stage+'_result.json')) if (folder/(stage+'_result.json')).exists() else {}
   if receipt['status']!='COMPLETED' or result.get('status')!='PASS':
    fail=dict(status='STOPPED_UNLABELLED_NO_RETRY',subject=list(identity),stage=stage,label=None,final_execution_authorized=False);create(OUTPUT/'campaign_failure.json',fail);return fail
  create(folder/'package_manifest.json',dict(generator_version=VERSION,status='CANDIDATE_NOT_APPROVED',artifacts=files(folder),source_sha256=subjects[identity]['buggy_sha256'],reference_sha256=subjects[identity]['golden_sha256'],split_sha256=digest(splits[identity])))
  create(folder/'package_completion.json',dict(status='VERIFIED_CANDIDATE_NOT_APPROVED',manifest_sha256=sha(folder/'package_manifest.json'),production_dataset_approved=False))
  entries.append(inspect_new(folder));create(OUTPUT/'checkpoints'/(digest(identity)+'.json'),entries[-1])
 from tools.expanded_v18.verifier import dataset_entry
 from production_v2 import inspect_new as inspect_v2
 reused_entries=[dataset_entry(Path(p['package'])) if p['kind']=='ORIGINAL_VERIFIED' else inspect_v2(p['package']) for p in plan['reuse']]
 combined=entries+reused_entries
 assert len(combined)==len({(e['family'],e['subject_id']) for e in combined})==plan['subject_count']
 create(OUTPUT/'dataset_candidates_NOT_APPROVED.json',dict(scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',subjects=combined,reused_packages=plan['reuse'],subject_count=len(combined),production_dataset_approved=False,final_execution_authorized=False))
 return dict(status='CANDIDATES_GENERATED_NOT_APPROVED',fresh=len(entries),reused=len(plan['reuse']),final_execution_authorized=False)

def verify(path,destination):
 check(path);destination=Path(destination).resolve()
 if not destination.is_relative_to(OUT/'independent_production_audits'):raise ValueError('External audit output must use the final-selection independent_production_audits namespace')
 destination.mkdir(parents=True,exist_ok=False);plan=read(OUT/'production_plan.json');results=[]
 for i,target in enumerate(plan['fresh']):
  folder=Path(target['output']);entry=inspect_new(folder);auditout=destination/str(i);auditout.mkdir()
  # Fresh repeated ordinary/UBSan executions with separate output, immutable package.
  before=files(folder);req=dict(read(folder/'request.json'),audit_output=str(auditout),stage_seconds=600,stage='external_audit')
  request_path=auditout/'external_request.json';create(request_path,req)
  receipt=run([str(ROOT/'.venv/bin/python'),str(OUT/'engineering_v3.py'),str(request_path),'external_audit'],auditout/'external.log',600)
  create(auditout/'process_receipt.json',receipt)
  if receipt['status']!='COMPLETED':raise ValueError('External verification failed or timed out; no semantic result')
  result=read(auditout/'external_audit_result.json')
  if result.get('status')!='PASS':raise ValueError('External verification did not pass')
  if files(folder)!=before:raise ValueError('External verification modified package')
  results.append(dict(subject=target['subject'],result=result,manifest_sha256=entry['manifest_sha256']))
 create(destination/'external_verification.json',dict(status='PASS',fresh_packages=results,reused_packages=plan['reuse'],production_dataset_approved=False,final_execution_authorized=False));return dict(status='PASS',fresh=len(results),reused=len(plan['reuse']))

def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['check','generate','verify']);p.add_argument('--authorization',required=True);p.add_argument('--output');a=p.parse_args()
 try:
  result=check(a.authorization) if a.command=='check' else generate(a.authorization) if a.command=='generate' else verify(a.authorization,a.output)
  print(json.dumps(result));return 0 if result['status']!='STOPPED_UNLABELLED_NO_RETRY' else 2
 except (ValueError,OSError,KeyError,TypeError,TimeoutError) as e:print(json.dumps(dict(status='BLOCKED',reason=str(e),production_dataset_approved=False,final_execution_authorized=False)));return 2
if __name__=='__main__':raise SystemExit(main())
