"""Separate final preservation/readiness check, based on input bytes and observations."""
from pathlib import Path
import json
import xml.etree.ElementTree as ET

from .common import create_json, read, sha
from .prepare import ROOT, OUT, V4
from .packaging import verify_mirror, source_input
from .readiness import inspect


def main():
    cohort = read(OUT/'exact_cohort_manifest_PROPOSED.json')
    splits = read(V4/'validated_training_heldout_split_plan_200.json')
    approvals = read(OUT/'researcher_approval_record_DRAFT.json')
    gate = inspect(cohort, splits, approvals,
                   protocol=(OUT/'revised_scientific_protocol_APPROVAL_DRAFT.md').read_text())
    mirrors = read(OUT/'provisional_package_manifests_200.json')['subjects']
    split_map = {(s['benchmark_family'], s['subject_identifier']): s for s in splits['subjects']}
    mirror_errors = []
    for receipt in mirrors:
        try:
            verify_mirror(receipt)
            split = split_map[receipt['benchmark_family'], receipt['subject_identifier']]
            if {tuple(x) for x in receipt['training_inputs']} != {source_input(x) for x in split['training']}:
                raise ValueError('Mirror training set differs from source split')
        except Exception as exc:
            mirror_errors.append(str(exc))
    before = read(OUT/'protected_before.json')
    changed = [name for name, digest in before.items() if not (ROOT/name).is_file() or sha(ROOT/name) != digest]
    protected_dirs = [ROOT/p for p in ('src', 'config', 'docs')]
    protected_dirs += list((ROOT/'assessments').glob('grammar2fix-*'))
    protected_dirs += list((ROOT/'results/stage5/g2f600').glob('revised-reserved-final*'))
    now = {str(p.relative_to(ROOT)) for d in protected_dirs for p in d.rglob('*')
           if p.is_file() and '__pycache__' not in p.parts}
    added = sorted(now - set(before))
    historical = read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    seven_errors = []
    for unit in historical['units']:
        for item in unit['files']:
            path = Path(unit['canonical_path'])/item['relative_path']
            if sha(path) != item['expected_sha256']:
                seven_errors.append(str(path))
    preservation = {'status': 'PASS' if not changed + added + seven_errors else 'FAIL',
                    'files_rehashed': len(before), 'changed_or_missing': changed, 'added_protected_files': added,
                    'historical_seven_errors': seven_errors, 'historical_units_preserved': len(historical['units'])}
    create_json(OUT/'protected_after_verification.json', preservation)
    if changed or added or seven_errors or mirror_errors:
        gate['status'] = 'FAIL'
        gate['errors'] += changed + added + seven_errors + mirror_errors
    xml = ET.parse(OUT/'runtime_complete_tests.xml')
    test_cases = xml.findall('.//testcase')
    checks_pass = not any(x.find('failure') is not None or x.find('error') is not None for x in test_cases)
    noise = read(OUT/'disposable_30_seed_noise_verification.json')
    if noise['units_checked'] != 18000 or len(noise['subjects']) != 200 or noise['alias_subjects'] != 14:
        raise ValueError('Noise verification coverage differs')
    # Recompute dose counts independently from each supplied mutable count, not its PASS flag.
    for subject in noise['subjects']:
        if len(subject['units']) != 90:
            raise ValueError('Incomplete 30-seed noise coverage')
        seen = set()
        for unit in subject['units']:
            key = unit['base_seed'], unit['requested_rate']
            if key in seen or unit['actual_flips'] != max(1, round(unit['requested_rate'] * unit['mutable_count'])):
                raise ValueError('Duplicate noise cell or inconsistent realized count')
            seen.add(key)
        if seen != {(101*i, r) for i in range(1,31) for r in (.05,.1,.2)}:
            raise ValueError('Wrong repetition/rate grid')
    gate.update(
        status='BLOCKED_PENDING_APPROVAL' if gate['status'] == 'BLOCKED_PENDING_APPROVAL' else gate['status'],
        fixture_tests={'status': 'PASS' if checks_pass else 'FAIL', 'tests': len(test_cases)},
        disposable_mirrors={'status': 'PASS' if not mirror_errors else 'FAIL', 'count': len(mirrors)},
        disposable_noise={'status': 'PASS', 'plans': 18000, 'alias_subjects': 14},
        historical_preservation=preservation,
        query_budget={'fixture_status': 'PASS' if checks_pass else 'FAIL', 'production_status': 'NOT_TESTED'},
        new_reserved_final_units_executed=0,
        no_final_launcher_invoked=True)
    create_json(OUT/'expanded_execution_readiness_report.json', gate)
    print(json.dumps({'status': gate['status'], 'checks': gate['checks'], 'blockers': gate['blockers'],
                      'preservation': preservation['status'], 'tests': len(test_cases),
                      'new_reserved_final_units_executed': 0}, indent=2))
    if gate['status'] == 'FAIL':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
