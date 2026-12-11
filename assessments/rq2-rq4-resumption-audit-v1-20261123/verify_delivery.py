"""Final additive-document QA and protected-input rehash. No experimental execution."""
import hashlib,json,re
from pathlib import Path
H=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
names=['CURRENT_RESEARCH_STATUS.md','RQ2_RQ3_EXISTING_EVIDENCE_REVIEW.md','MATCHED_36_BATCH_READINESS.md','RQ4_VALIDATION_AND_RECOVERY_GAP.md','RQ2_RQ4_COMPLETION_ROADMAP.md','RESEARCHER_DECISIONS_PENDING.md']
# This receipt itself is published below; do not mistake its forward link for a missing file.
links=[]
for n in names:
    s=(H/n).read_text(); assert len(s)>1000
    for link in re.findall(r'\]\(([^)]+)\)',s):
        if '://' not in link:
            target=H/link.split('#')[0]
            if target.name!='FINAL_VERIFICATION.json': assert target.exists(),(n,link)
            links.append(dict(document=n,target=link))
x=read(H/'INDEPENDENT_STATUS_AND_ARITHMETIC.json'); y=read(H/'FRESH_RAW_RECONCILIATION.json')
assert len(y['completed_units'])==x['counts']['verified']==13
assert {u['unit_id'] for u in y['completed_units']}=={u['unit_id'] for u in x['units']}
for u in x['units']:
    v=next(v for v in y['completed_units'] if v['unit_id']==u['unit_id'])
    assert [u[k] for k in ['tp','fp','fn']]==[v['detection'][k] for k in ['tp','fp','fn']]
    assert u['corrected']==v['corrected'] and u['queries']==v['queries']
assert x['batch_totals']['SISON_corrected']==41 and x['batch_totals']['RND_corrected']==8 and x['batch_totals']['queries']==72
assert x['static_check']['reason']=='Runtime environment fingerprint differs'
assert set(x['static_check']['environment_differences'])=={'platform'}
assert x['counts']['authorized_unexecuted']==0
index=read(H/'INPUT_SHA256.json'); changed=[p for p,d in index.items() if sha(p)!=d]; assert not changed,changed
proposal=read(H/'RECONSTRUCTED_MATCHED_36_PROPOSAL.json'); assert proposal['execution_authorized'] is False
checks=read(H/'SUPPLEMENTAL_CHECKS.json'); assert len(checks['noise_assignment_reconstructions'])==36
receipt=dict(status='PASS_WITH_DOCUMENTED_LAUNCH_BLOCKER',date='2026-11-23',timezone='Asia/Colombo',required_documents=names,local_document_links_checked=len(links),protected_input_fingerprints_rechecked=len(index),changed_inputs=changed,independent_arithmetic_matches_raw_reconciliation=True,fixed_campaign_counts=x['counts'],rq1_terminal_counts=checks['rq1_learning_terminal_counts'],matched_design_retained=True,matched_execution_authorized=False,launch_blocker=x['static_check']['environment_differences'],learning_campaigns_subjects_or_services_executed=False,historical_authorizations_changed=False,audit_independence='Two saved-record reconstruction paths plus journal/noise/input checks; no second-human-review claim.',rq1_verification_scope='Sealed report/evidence/protected indices freshly hashed; table totals and journal hash-chain/terminal bindings checked; prior complete raw oracle audit retained without rerunning it.',scripts=['reconcile_saved_evidence.py','independent_check.py','supplemental_checks.py','write_reports.py','verify_delivery.py'])
(H/'FINAL_VERIFICATION.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
artifacts={p.name:sha(p) for p in sorted(H.iterdir()) if p.is_file() and p.name!='ARTIFACT_SHA256.json'}
(H/'ARTIFACT_SHA256.json').write_text(json.dumps(artifacts,indent=2,sort_keys=True)+'\n')
print(json.dumps(dict(status=receipt['status'],documents=len(names),protected_inputs_unchanged=len(index),local_links=len(links))))
