"""Final metadata/arithmetic and local-link QA. No scientific or qualification execution."""
import ast,hashlib,importlib.util,json,re
from collections import Counter
from pathlib import Path
H=Path(__file__).resolve().parent;R=H.parents[1]
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('finaladapter',H/'continuation_controller.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
c=read(H/'OFFICIAL_CAMPAIGN_PENDING.json');m=read(c['continuation_manifest']);p=read(H/'BALANCED_PANEL_810.json');record=read(c['approval'])
assert a.inspect(c)['unit_count']==797
assert not record['final_execution_authorized'] and record['signature'] is None
assert all(b['approval_status']=='PENDING' and sha(b['path'])==b['sha256'] for b in record['bindings'].values())
assert all(d['researcher_approval_status']=='PENDING' and d['human_authorization_evidence'] is None for d in record['decisions'])
assert len({u['configuration_identity'] for u in p['units']})==90
assert Counter(u['historical_consumed'] for u in p['units'])=={False:797,True:13}
assert {u['unit_id'] for u in m['units']}=={u['unit_id'] for u in p['units'] if not u['historical_consumed']}
assert len(set((u['configuration_identity'],u['rate'],u['seed']) for u in p['units']))==810
assert (H/'EXACT_UNIT_IDS.txt').read_text().splitlines()==[u['unit_id'] for u in m['units']]
assert [s['unit_count'] for s in m['stages']]==[36,253,508]
assert not Path(m['administrative_output']).exists()
assert all(not Path(u['output']).exists() for u in m['units'])
checks=read(H/'READINESS_RECEIPT.json');assert checks['bound_implementation_files']==282
for binding in read(c['implementation']):assert sha(binding['path'])==binding['sha256']
for f in H.glob('*.py'):ast.parse(f.read_text())
links=0
for f in H.glob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',f.read_text()):
        if '://' not in target:assert (H/target.split('#')[0]).exists(),(f.name,target)
        links+=1
index=read(H/'HISTORICAL_INPUT_FINGERPRINTS.json'); changed=[p for p,d in index.items() if sha(p)!=d];assert not changed,changed
request=(H/'RESEARCHER_AUTHORIZATION_REQUEST.md').read_text()
for name in ['ORDERED_CAMPAIGN_MANIFEST.json','OFFICIAL_CAMPAIGN_PENDING.json','ENVIRONMENT_AMENDMENT_PENDING.json','IMPLEMENTATION_FINGERPRINTS.json']:
    assert sha(H/name) in request
receipt=dict(status='PREPARATION_VERIFIED_AWAITING_ONE_EXACT_AUTHORIZATION',new_units=797,configurations=90,stage_counts=[36,253,508],reused_historical_cells=13,planned_panel_cells=810,environment_difference='platform kernel only: 7.0.0-42 to 7.0.0-43',source_algorithm_sha256=c['algorithm_sha256'],scientific_source_changed=False,historical_inputs_unchanged=len(index),historical_approvals_changed=False,qualification_executed=False,learning_or_subjects_executed=False,authorization_granted=False,readiness=checks['status'],local_links_checked=links,manifest_sha256=sha(H/'ORDERED_CAMPAIGN_MANIFEST.json'),official_campaign_sha256=sha(H/'OFFICIAL_CAMPAIGN_PENDING.json'),environment_amendment_sha256=sha(H/'ENVIRONMENT_AMENDMENT_PENDING.json'),implementation_sha256=sha(H/'IMPLEMENTATION_FINGERPRINTS.json'),qualification_required_after_authorization='Five bounded synthetic OS checks, then automatic integrity-gated scientific stages',independent_validation_scope='Separate prospective protocol prepared; collection/evaluation not authorized',scope_limits='Accepted-configuration descriptive detection/efficiency and fixed-split OD results only; no broad unseen-input or OG restoration claim')
(H/'FINAL_PREPARATION_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
(H/'ARTIFACT_SHA256.json').write_text(json.dumps({p.name:sha(p) for p in sorted(H.iterdir()) if p.is_file() and p.name!='ARTIFACT_SHA256.json'},indent=2,sort_keys=True)+'\n')
print(json.dumps(receipt,indent=2))
