"""Read-only evidence checks and a new gate receipt; never launches a unit."""
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET
from tools.expanded_v10.common import *
from tools.expanded_v10.verification import audit_completed
from tools.expanded_v9.controller import verify_source,enumerate_units
from tools.expanded_v9.schema import validate

subjects=read(COHORT)['subjects'];identity=lambda s:(s['benchmark_family'],s['subject_identifier'])
keys={identity(s) for s in subjects};assert len(subjects)==len(keys)==200
assert not any(s['subject_identifier']=='118-A-bug-18103516-18103560' for s in subjects)
for subject in subjects:verify_source(subject)
units=enumerate_units(read(COHORT));assert len(units)==18000 and units==read(V9/'proposed_unit_manifest_18000.json')['units']
matrix=read(OUT/'updated_technical_compatibility_matrix_200.json')['subjects']
assert {(r['family'],r['subject_id']) for r in matrix}==keys and len(matrix)==200
counts=Counter(r['technical_status'] for r in matrix)
retained={(r['family'],r['subject_id']):r for r in read(OUT/'retained_191_independent_reconstruction.json')['subjects']}
new={(r['family'],r['subject_id']):r for r in read(OUT/'seven_deadline_final_dispositions.json')['subjects']}
complete=failed=0
for row in matrix:
    key=row['family'],row['subject_id']
    if row['technical_status']=='TECHNICALLY_COMPATIBLE':
        folder=retained[key]['evidence'] if key in retained else new[key]['output']
        audit_completed(folder);complete+=1
    elif row['technical_status']=='TECHNICAL_FAILURE':
        folder=Path(new[key]['output']);r=validate(read(folder/'failed_result.json'))
        assert r['metrics'] is None and read(folder/'execution_failure.json')['error_type']=='MemoryError'
        assert all(c['metrics'] is None for c in r['conditions'].values());failed+=1
    else:assert row['technical_status']=='BLOCKED_BY_SCIENTIFIC_POLICY'
assert complete==195 and failed==3 and counts['BLOCKED_BY_SCIENTIFIC_POLICY']==2
approvals=read(OUT/'researcher_approval_record_PENDING.json')
assert len(approvals['decisions'])==7 and all(d['researcher_approval_status']=='PENDING_RESEARCHER_APPROVAL' for d in approvals['decisions'])
assert approvals['signature'] is None and approvals['final_execution_authorized'] is False
for name,binding in approvals['bindings'].items():
    if binding.get('path'):assert sha(binding['path'])==binding['sha256'],name
for entry in read(OUT/'implementation_manifest.json'):assert sha(entry['path'])==entry['sha256']
tests=[]
for name in ['FINAL_ALL_regression_tests.xml','frozen_kernel_regression_tests.xml']:
    suite=next(ET.parse(OUT/name).getroot().iter('testsuite'))
    assert suite.get('failures')=='0' and suite.get('errors')=='0'
    tests.append(dict(path=str(OUT/name),tests=int(suite.get('tests'))))
charts=OUT/'SYNTHETIC_PIPELINE_TEST_NOT_RESULTS'
for p in charts.glob('SYNTHETIC_NOT_RESULTS_figure*'):assert sha(p)==sha(V9/'synthetic_figures_verified'/p.name)
assert len(list(charts.glob('*.pdf')))==len(list(charts.glob('*.svg')))==len(list(charts.glob('*.png')))==6
assert read(charts/'v10_reporting_addendum_manifest.json')['warning'].startswith('SYNTHETIC_TEST_DATA')
before=read(OUT/'protected_before.json')
assert all((ROOT/p).is_file() and sha(ROOT/p)==h for p,h in before.items())
seven=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')['units']
assert len(seven)==7
for unit in seven:
    root=Path(unit['canonical_path'])
    assert {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}=={f['relative_path'] for f in unit['files']}
    assert all(sha(root/f['relative_path'])==f['expected_sha256'] for f in unit['files'])
requests=[read(p) for d in ['deadline_cases','diagnostic_recheck'] for p in (OUT/d).glob('*/request.json')]
assert len(requests)==10 and all(r['scope']=='DISPOSABLE_NONFINAL_SMOKE' and r['unit_id'] not in {u['unit_id'] for u in units} for r in requests)
omission=read(OUT/'preservation_baseline_omission_investigation.json')
assert sha(omission['path'])==omission['current_sha256'] and Path(omission['path']).stat().st_ctime<(OUT/'protected_before.json').stat().st_mtime
future=ROOT/'results/expanded-fixed-v9'
assert not future.exists() or not any(p.is_file() for p in future.rglob('*'))
result=dict(status='FAIL',reason='Three resource failures and two unresolved label-domain policies; no production data or researcher approval',
    governance_status='BLOCKED_PENDING_APPROVAL',technical_counts=dict(counts),subject_identities=200,proposed_units=18000,
    completed_raw_integrations_reconstructed=complete,failed_units_with_null_metrics=failed,
    source_reference_suite_checks=200,regression=tests,synthetic_figure_format_files_verified=18,
    production_evidence_approved=False,final_protocol_approved=False,final_execution_ready=False,researcher_decisions_open=7,
    protected_hashes_rechecked_after_final_tests=len(before),historical_seven_preserved=True,
    baseline_omission=omission,new_reserved_final_units_executed=0,
    verifier_path=str(Path(__file__).resolve()),verifier_sha256=sha(__file__))
create(OUT/'independent_final_readiness_gate.json',result)
print('AUDIT CHECKS PASS; EXECUTION GATE FAIL/BLOCKED:',dict(counts),sum(t['tests'] for t in tests),'regression tests')
