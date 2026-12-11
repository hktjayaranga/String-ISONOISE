"""Deterministically bind final selection to the original archive-derived 348."""
import collections
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UNIVERSE = ROOT / 'assessments/grammar2fix-expanded-readiness-v3-20261103/subject_readiness_inventory_348.json'
POLICY = HERE / 'FINAL_348_ELIGIBILITY_POLICY.json'
EXPECTED_UNIVERSE_SHA = 'dbfafd32e40255a7f6e76d949d0106ade1369ec41809e206f903eed6a8b24a04'
EXPECTED_POLICY_SHA = 'b1aac5d763b67fecab8c962055b169af58f1097aa0676f48d59ed1bdce8d1dfe'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + '\n')

def key(row):
    return (row['benchmark_family'], row['subject_identifier'])

def main():
    assert sha(UNIVERSE) == EXPECTED_UNIVERSE_SHA
    assert sha(POLICY) == EXPECTED_POLICY_SHA
    universe = json.loads(UNIVERSE.read_text())
    keys = [key(r) for r in universe]
    assert len(keys) == len(set(keys)) == 348
    prior = list(csv.DictReader((HERE / 'all_candidate_decisions.csv').open()))
    bykey = {key(r): r for r in prior}
    assert len(bykey) == len(prior) == 390
    assert set(keys) == {key(r) for r in prior if r['original_paper_provenance_category'] == 'B'}
    old_selected = json.loads((HERE / 'selected_subject_manifest.json').read_text())['subjects']
    selected_bykey = {key(r): r for r in old_selected}
    assert len(selected_bykey) == len(old_selected) == 98
    assert set(selected_bykey) <= set(keys)
    exclusions = {key(r): r for r in json.loads((HERE / 'exclusion_report.json').read_text())['subjects'] if key(r) in set(keys)}
    unresolved = {key(r): r for r in json.loads((HERE / 'unresolved_candidates.json').read_text())['subjects'] if key(r) in set(keys)}
    assert len(exclusions) == 121 and len(unresolved) == 129
    assert set(keys) == set(selected_bykey) | set(exclusions) | set(unresolved)
    v18 = {key(r) for r in json.loads((ROOT / 'assessments/cohort-decision-continuation-v18-20261105/exact_cohort_PROPOSED.json').read_text())['subjects']}
    assert len(v18) == 83 and v18 <= set(selected_bykey)
    plan = json.loads((HERE / 'production_plan.json').read_text())
    reuse = {tuple(r['subject']): r for r in plan['reuse']}
    assert len(reuse) == 9 and set(reuse) <= set(selected_bykey)
    verification = json.loads((HERE / 'selection_verification.json').read_text())
    verified = {tuple(r['subject']) for r in verification['subjects'] if r['status'] == 'PASS'}
    assert verified == set(selected_bykey)
    items, decisions = [], []
    for source in universe:
        ident = key(source)
        prev = bykey[ident]
        assert prev['buggy_sha256'] == source['buggy_sha256']
        assert prev['golden_sha256'] == source['golden_sha256']
        if ident in selected_bykey:
            old = selected_bykey[ident]
            assert old['buggy_sha256'] == source['buggy_sha256'] and old['golden_sha256'] == source['golden_sha256']
            assert old['original_test_suite_sha256'] == source['original_test_suite_sha256']
            assert old['training_identity_sha256'] and old['validation_identity_sha256'] and old['split_sha256']
            assert old['validation_labels'].get('PASS', 0) and old['validation_labels'].get('FAIL', 0)
            assert old['status'] == 'SELECTED' and not old['selection_uses_detection_performance']
            entry = dict(old)
            entry['final_candidate_universe_sha256'] = EXPECTED_UNIVERSE_SHA
            entry['eligibility_policy_sha256'] = EXPECTED_POLICY_SHA
            entry['protected_failing_input_fingerprint'] = source['protected_failing_input_sha256']
            entry['protected_failing_input_serialized_identity_sha256'] = hashlib.sha256(json.dumps(old['protected_failing_input'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            entry['training_split_fingerprint'] = old['training_identity_sha256']
            entry['validation_split_fingerprint'] = old['validation_identity_sha256']
            entry['configuration_identity'] = old['configuration_sha256']
            entry['eligibility_evidence'] = {'prior_selection_verification': str(HERE / 'selection_verification.json'), 'prior_selection_verification_sha256': sha(HERE / 'selection_verification.json'), 'reason': old['reason']}
            entry['provenance_classification'] = 'ARCHIVE_DERIVED_B_EXACT_PAPER_MEMBERSHIP_UNVERIFIED'
            entry['reusable_package_status'] = 'REUSABLE_UNCHANGED' if ident in reuse else 'NONE_FRESH_REQUIRED'
            entry['reusable_package_manifest_sha256'] = reuse[ident]['manifest_sha256'] if ident in reuse else None
            items.append(entry)
            status, reason, evidence = 'SELECTED', 'ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED', entry['eligibility_evidence']
        elif ident in exclusions:
            record = exclusions[ident]
            status, reason = 'EXCLUDED', prev['reason']
            evidence = record.get('eligibility_evidence', {'source': str(HERE / 'exclusion_report.json'), 'source_sha256': sha(HERE / 'exclusion_report.json')})
        else:
            record = unresolved[ident]
            status, reason = 'EXCLUDED', 'EXCLUDED_INSUFFICIENT_EVIDENCE'
            evidence = {'missing_requirement': record.get('blocker', prev['reason']), 'prior_reason': prev['reason'], 'source': str(HERE / 'unresolved_candidates.json'), 'source_sha256': sha(HERE / 'unresolved_candidates.json')}
        decisions.append({'benchmark_family': ident[0], 'subject_identifier': ident[1], 'status': status, 'reason': reason, 'evidence': evidence, 'buggy_program_path': source['buggy_program_path'], 'buggy_sha256': source['buggy_sha256'], 'golden_program_path': source['golden_program_path'], 'golden_sha256': source['golden_sha256'], 'original_test_suite_path': source.get('original_test_suite_path'), 'original_test_suite_sha256': source.get('original_test_suite_sha256'), 'provenance_classification': 'ARCHIVE_DERIVED_B_EXACT_PAPER_MEMBERSHIP_UNVERIFIED'})
    assert len(items) == 98 and len(decisions) == 348
    assert sum(r['status'] == 'EXCLUDED' for r in decisions) == 250
    save(HERE / 'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json', {'schema_version': '1.0', 'candidate_universe': 'FINAL_CANDIDATE_UNIVERSE_348', 'candidate_universe_path': str(UNIVERSE), 'candidate_universe_sha256': EXPECTED_UNIVERSE_SHA, 'eligibility_policy_path': str(POLICY), 'eligibility_policy_sha256': EXPECTED_POLICY_SHA, 'subject_count': len(items), 'subjects': items})
    save(HERE / 'FINAL_STRING_ISONOISE_EXCLUSION_INVENTORY.json', {'candidate_universe_sha256': EXPECTED_UNIVERSE_SHA, 'eligibility_policy_sha256': EXPECTED_POLICY_SHA, 'excluded_count': 250, 'subjects': [d for d in decisions if d['status'] == 'EXCLUDED']})
    save(HERE / 'FINAL_STRING_ISONOISE_ALL_348_DECISIONS.json', {'candidate_universe_sha256': EXPECTED_UNIVERSE_SHA, 'eligibility_policy_sha256': EXPECTED_POLICY_SHA, 'selected_count': 98, 'excluded_count': 250, 'unresolved_count': 0, 'subjects': decisions})
    save(HERE / 'FINAL_348_PACKAGE_REUSE.json', {'reusable_verified_packages': 9, 'fresh_production_packages_required': 89, 'packages': [dict(r, final_status='REUSABLE_UNCHANGED') for r in plan['reuse']], 'basis': 'Nine unchanged package manifests and contents passed tools.expanded_v18.verifier.inspect; source/split bindings match the selected manifest.'})
    counts = collections.Counter(d['reason'] for d in decisions if d['status'] == 'EXCLUDED')
    families = collections.Counter(x['benchmark_family'] for x in items)
    result = {'canonical_candidate_universe': 348, 'candidate_universe_sha256': EXPECTED_UNIVERSE_SHA, 'final_selected_subjects': 98, 'final_excluded_subjects': 250, 'unresolved_subjects': 0, 'distinct_configurations': len({x['configuration_sha256'] for x in items}), 'family_counts': dict(families), 'selected_from_v18_83': len(v18 & set(selected_bykey)), 'additional_subjects_recovered_beyond_v18': len(set(selected_bykey) - v18), 'selected_from_latest_98': 98, 'latest_98_outside_canonical_348': [], 'exclusion_reason_counts': dict(sorted(counts.items())), 'reusable_verified_production_packages': 9, 'fresh_production_packages_required': 89, 'planned_final_units': 98 * 90, 'planned_condition_executions': 98 * 90 * 4, 'eligibility_policy_sha256': EXPECTED_POLICY_SHA, 'final_manifest_sha256': sha(HERE / 'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json'), 'targeted_selection_verification': 'PASS', 'D1_D2_D6_approval_status': 'PENDING', 'benchmark_frozen_ready_for_production_generation': 'NO_RESEARCHER_APPROVAL_PENDING'}
    save(HERE / 'FINAL_348_FREEZE_SUMMARY.json', result)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
