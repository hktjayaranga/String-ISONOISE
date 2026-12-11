"""Independent stdlib evidence audit. Does not import the new controller or classifier."""
from pathlib import Path
import hashlib,json,xml.etree.ElementTree as ET,statistics,datetime
P=Path(__file__).resolve().parent;R=P.parents[1]
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def check():
    checks=[]
    baseline=read(P/'BASELINE.json')['files']
    assert all(Path(f['path']).is_file() and sha(f['path'])==f['sha256'] for f in baseline),'Historical/scientific source or data changed'
    checks.append(dict(check='historical_scientific_preservation',status='PASS',files=len(baseline)))
    inventory=read(P/'ORIGINAL_GRID_INVENTORY.json');grid=read(inventory['original_manifest']['path'])['units'];assert len(grid)==8550 and len({u['unit_id'] for u in grid})==8550
    assert all(digest({k:v for k,v in u.items() if k!='unit_id'})==u['unit_id'] for u in grid)
    counts={};root=R/'results/expanded-fixed-v9/v11/final-selection-95-v1-20261106'
    for u in grid:
        folder=root/u['unit_id'];comp=folder/'completion.json';status='UNATTEMPTED'
        if folder.exists():
            if comp.exists():
                obj=read(comp);status='VERIFIED' if obj['status']=='COMPLETED' else 'TERMINAL_'+obj['status']
                for a in obj['artifacts']:assert sha(a['path'])==a['sha256']
            else:status='INTERRUPTED_UNRESOLVED'
        counts[status]=counts.get(status,0)+1
    assert counts==inventory['counts']=={'VERIFIED':62,'INTERRUPTED_UNRESOLVED':1,'TERMINAL_TIMEOUT':1,'UNATTEMPTED':8486}
    m=read(P/'PROPOSED_FULL_GRID_REMAINING.json');assert m['unit_ids']==[u['unit_id'] for u in inventory['units'] if u['status']=='UNATTEMPTED'];assert len(m['unit_ids'])==8486
    stages=read(P/'PROPOSED_EXECUTION_STAGES.json')['stages'];assert len(stages)==36 and [u for s in stages for u in s['unit_ids']]==m['unit_ids']
    checks.append(dict(check='original_grid_and_current_disjoint_inventory',status='PASS',counts=counts,remaining_manifest_sha256=sha(P/'PROPOSED_FULL_GRID_REMAINING.json')))
    implementation=read(P/'IMPLEMENTATION_FINGERPRINTS.json');assert all(sha(r['path'])==r['sha256'] for r in implementation)
    run=P/'test-runs/run-08';xml=ET.parse(run/'junit.xml');cases=xml.findall('.//testcase');assert len(cases)==132 and not xml.findall('.//failure') and not xml.findall('.//error') and not xml.findall('.//skipped')
    names=[v.attrib['name'] for v in cases]
    for token in ['Codeflaws','IntroClass Checksum','IntroClass Syllables','lcs_length','longest_common_subsequence','levenshtein','is_valid_parenthesization']:assert any(token in n for n in names)
    for f in (R/'tools/final_grid_v1').iterdir():
        if f.is_file() and f.suffix in {'.py','.sh'}:assert sha(f)==sha(run/'source'/f.name),'Tested source changed: '+f.name
    for f in (R/'tests/unit').glob('test_final_grid_v1*.py'):assert sha(f)==sha(run/'tests'/f.name)
    guard=read(run/'kernel_guard.json');assert guard['attempts']==[] and guard['executed_learner_fits']==0 and guard['final_campaign_calls']==0 and guard['pytest_exitstatus']==0
    checks.append(dict(check='disposable_tests_and_exact_source',status='PASS',tests=len(cases),junit_sha256=sha(run/'junit.xml'),guard_sha256=sha(run/'kernel_guard.json')))
    q=read(P/'host-qualification/run-02/qualification.json');assert q['status']=='PASS' and q['final_units_executed']==q['learner_fits']==0 and q['implementation_sha256']==sha(P/'IMPLEMENTATION_FINGERPRINTS.json') and q['controls_sha256']==sha(P/'EXECUTION_CONTROLS_CANDIDATE.json')
    assert len(q['tests'])==7 and all(t['passed'] and sha(t['receipt_path'])==t['receipt_sha256'] for t in q['tests'])
    local=read(P/'host-qualification/run-02/local_oom.json');assert local['cleanup_confirmed'] and local['resource_after']['events']['oom_kill']>local['resource_before']['events']['oom_kill'] and local['resource_before']['memory.max']==str(64*1024**2)
    normal=read(P/'host-qualification/run-02/normal.json');assert normal['resource_before']['memory.max']==str(2*1024**3) and normal['cleanup_confirmed']
    assert read(P/'host-qualification/run-02/nested.json')['cleanup_confirmed'];assert read(P/'host-qualification/run-02/controller_death.json')['child_dead']
    checks.append(dict(check='real_delegated_host_qualification',status='PASS',tests=7,qualification_sha256=sha(P/'host-qualification/run-02/qualification.json')))
    # Independently inspect a mixed-outcome fixture using raw receipts rather than production reconcile().
    roots=sorted({p.resolve() for p in Path('/tmp/string-grid-v1-test-run-08').glob('test_mixed_reconciliation_pres*/epoch')});assert len(roots)==1
    mix={}
    for f in (roots[0]/'units').glob('*/disposition.json'):
        d=read(f);mix[d['status']]=mix.get(d['status'],0)+1;assert sha(f.parent/'audit.json')==d['audit_sha256']
    assert mix=={'VERIFIED_SUCCESS':1,'VERIFIED_ELIGIBLE_FAILURE':1}
    checks.append(dict(check='independent_mixed_outcome_receipts',status='PASS',counts=mix))
    assert not (P/'RESEARCHER_APPROVAL.json').exists()
    return dict(status='PASS',scope='INDEPENDENT_SAVED_EVIDENCE_ACCEPTANCE_NOT_EXECUTION_AUTHORITY',checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),implementation_sha256=sha(P/'IMPLEMENTATION_FINGERPRINTS.json'),checks=checks,counts=counts,final_scientific_units_executed=0,learner_fits=0,execution_amendments_authorized=False,final_execution_authorized=False,auditor_source_sha256=sha(__file__))
if __name__=='__main__':print(json.dumps(check(),indent=2))
