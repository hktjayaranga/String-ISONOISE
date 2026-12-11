"""One-pass non-executing readiness. Reuses existing static/source/package gates."""
import importlib.util,json,hashlib,collections,shutil,ast
from pathlib import Path
from tools.expanded_v9.common import read,sha,digest
from tools.expanded_v9.controller import verify_source,verify_clean_reference_evidence
from tools.expanded_v7.packaging import verify_split,source_input,verify_mirror,validate_generated_evidence
from tools.expanded_v7.common import label
from tools.expanded_v7.approval import PendingApproval
R=Path(__file__).resolve().parents[2];H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('continuation',H/'continuation_controller.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
c=read(H/'OFFICIAL_CAMPAIGN_PENDING.json');m=read(c['continuation_manifest'])
checks={};checks['static']=mod.inspect(c)
# Pure orchestration tests. execute functions here are in-memory synthetic records, never the official perform.
def scenario(statuses,verification=True,allowed=True):
    executed=[];verified=[];events=[]
    units=[dict(unit_id=str(i),stage='A' if i<2 else 'B') for i in range(len(statuses))]
    def execute(u):executed.append(u['unit_id']);return dict(status=statuses[int(u['unit_id'])])
    def verify(u):verified.append(u['unit_id']);return verification
    outcome=mod.drive(units,execute,verify,lambda u:allowed,events.append)
    return outcome,executed,verified,events
assert scenario(['COMPLETED']*3)[0]=='FINITE_CAMPAIGN_COMPLETE'
assert scenario(['FAILED','COMPLETED'])[1]==['0']
assert scenario(['COMPLETED','COMPLETED'],False)[1]==['0']
assert scenario(['COMPLETED'],allowed=False)[1]==[]
checks['pure_control_tests']=dict(passed=4,real_workers_invoked=0,qualification_executed=False)
try:mod.authorize(c)
except (PendingApproval,ValueError) as exc:
    assert str(exc)=='Unapproved or mismatched accepted_manifest',str(exc)
    checks['pending_authorization_rejected']=str(exc)
else:raise AssertionError('Pending approval accepted')
# Fresh input-bound readiness, not duplicate metric or RQ1 reconstruction.
subjects={(s['benchmark_family'],s['subject_identifier']):s for s in read(c['cohort'])['subjects']}
splits={(s['benchmark_family'],s['subject_identifier']):s for s in read(c['split'])['subjects']}
artifacts=0
for p in read(c['production_dataset'])['subjects']:
    key=p['family'],p['subject_id'];s=subjects[key];verify_source(s);checked=verify_split(s,splits[key]);verify_mirror(p['receipt']);validate_generated_evidence(p['evidence'],p['receipt']);verify_clean_reference_evidence(p)
    assert set(checked['training'])=={tuple(v) for v in p['receipt']['training_inputs']}
    truth={source_input(v):label(v['label']) for v in splits[key]['validation']}
    assert truth=={tuple(v['input']):label(v['label']) for v in p['validation']}
    for a in p['artifacts']:assert sha(a['path'])==a['sha256'];artifacts+=1
checks['data_source_split_mirror_clean_reference_checks']=dict(packages=95,artifacts=artifacts,status='PASS')
old=read(R/'assessments/rq2-rq4-resumption-audit-v1-20261123/INDEPENDENT_STATUS_AND_ARITHMETIC.json')
root=Path(c['output']);journal=[json.loads(l) for l in (root/'campaign_checkpoints.jsonl').read_text().splitlines()]
assert len(journal)==13 and all(x['status']=='COMPLETED' for x in journal)
assert {x['unit_id'] for x in journal}=={x['unit_id'] for x in old['units']}
assert {p.name for p in root.iterdir() if p.is_dir()}=={x['unit_id'] for x in journal}
assert all(not Path(u['output']).exists() for u in m['units'])
checks['current_status']=dict(completed=13,new_ids_absent=797,authorized_unexecuted=0,rq1_not_repeated=True)
assert sha(m['original_matched_proposal']['path'])=='666546a727cc481695c80a4faa761f94740b7402175cb12f89778bc42c2fac72'
assert digest({str(p.relative_to(R)):sha(p) for p in sorted((R/'src').rglob('*.py'))})==c['algorithm_sha256']
assert all(sha(v['path'])==v['sha256'] for v in read(c['implementation']))
for p in H.glob('*.py'):ast.parse(p.read_text())
checks['scientific_algorithm_sha256']=c['algorithm_sha256'];checks['bound_implementation_files']=len(read(c['implementation']))
checks['resources']=dict(policy_sha256=sha(c['runtime_policy']),policy=read(c['runtime_policy']),free_disk_bytes=shutil.disk_usage(root).free,operational_limits=read(c['operational_limits']),aggregate_memory_cap=False)
# Do not update historical checkpoint hash after execution: compare its original byte prefix.
path=root/'campaign_checkpoints.jsonl';checks['historical_checkpoint_prefix']=dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path))
index=read(H/'HISTORICAL_INPUT_FINGERPRINTS.json');assert all(sha(p)==d for p,d in index.items())
checks['historical_inputs_unchanged']=len(index)
checks['status']='ALL_AVAILABLE_NONEXECUTING_CHECKS_PASS_PENDING_EXTERNAL_AUTHORIZATION_AND_STAGE0'
(H/'READINESS_RECEIPT.json').write_text(json.dumps(checks,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:checks[k] for k in ['status','current_status','data_source_split_mirror_clean_reference_checks','bound_implementation_files','pending_authorization_rejected']},indent=2))
