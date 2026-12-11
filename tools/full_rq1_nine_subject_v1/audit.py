"""Read-only reconstruction of the original roster and its admission limitations.

No candidate imports, subprocesses, validation generators, compilation, model
execution, cgroup changes, or learning are available in this module.
"""
from collections import Counter
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, sha, bound, require, inventory, digest
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_campaign_v3.manifest import subject_preflight, job_id
from tools.full_rq1_stage_c3_v1.contract import input_identity
from .planning import original_nine, intent, admission_blockers

ORIGINAL = ROOT / 'assessments/full-rq1-ten-subject-integration-v1-20261117/manifest_PENDING.json'
ORIGINAL_SHA = 'b6bef398c985f4c8c3971f7c10d8b69977b7ff3ca084094b0e0c2002c25e7bab'
COHORT = ROOT / 'assessments/full-rq1-ten-subject-pilot-preparation-v1-20261117/COHORT_QUALIFICATION_MANIFEST.json'
COHORT_SHA = '4cf8e0aa0179e1951e96a66f2548ec639cedeb1d25169195a921e5dffb3d47fb'
CHECKPOINT = 'c49d99c0286359970fc135f76de4ac00b5d716bca0d0e72db6b26cf74e5f93ca'
FINAL_IVP = ROOT / 'results/rq1-ivp256-final-v1-20261119/FINAL_AUDIT_RECEIPT.json'


def reference(path):
    return {'path': str(path), 'sha256': sha(path)}


def reconstruct():
    bound({'path': str(ORIGINAL), 'sha256': ORIGINAL_SHA})
    bound({'path': str(COHORT), 'sha256': COHORT_SHA})
    old = load(ORIGINAL); nine = original_nine(old); q = load(COHORT)
    require(q['subject_contracts'] == old['subjects'], 'Frozen cohort/manifest disagreement')
    root = Path(old['output_root']); ledger = audit_ledger(old, root)
    require(ledger['checkpoint_sha256'] == CHECKPOINT, 'Original pilot checkpoint changed')
    runtime_changes = [{'path': p, 'expected': h, 'actual': sha(p) if Path(p).is_file() else None}
                       for p, h in old['dependencies'].items()
                       if not Path(p).is_file() or sha(p) != h]
    consumed = set(ledger['started'])
    plan = intent(old, consumed)
    rows = []
    for s in nine:
        # Historical criteria include independent raw validation reconstruction,
        # source/suite checks, typed contracts, and original training case order.
        # Passing them is deliberately NOT called current native eligibility.
        subject_preflight(s, s)
        data = load(bound(s['validation'])); train = load(bound(s['training']))
        pref_id = job_id(s['canonical_identity'], 0, 'PREFLIGHT')
        require(ledger['terminal'][pref_id]['status'] == 'VERIFIED_PREFLIGHT', 'Historical truth absent')
        truth = load(root / 'runs' / pref_id / 'preflight_truth.json')
        expected = [r[0] for r in train['cases']]
        require([r['input'] for r in truth['truth']] == expected and
                all(r['outcome'] in {'DEFINED_PASS', 'DEFINED_FAIL'} for r in truth['truth']),
                'Original training truth/order changed')
        failures = [r['input'] for r in truth['truth'] if r['outcome'] == 'DEFINED_FAIL']
        require(failures and set(truth['protected_by_seed']) == {str(seed) for seed in plan['seeds']} and
                all(value in failures for value in truth['protected_by_seed'].values()),
                'Original protected failing selections changed')
        labels = Counter(r['label'] for r in data['validation'])
        require(len(data['validation']) == 64 and labels['PASS'] >= 5 and labels['FAIL'] >= 5,
                'Historical accepted dataset adequacy changed')
        identities = [input_identity(r['input']) for r in data['validation']]
        forbidden = {input_identity(v) for v in expected + list(truth['protected_by_seed'].values())}
        require(len(set(identities)) == 64 and not set(identities) & forbidden,
                'Historical original/training/protected separation changed')
        history = []
        for j in plan['plan']['learning']:
            if j['subject'] != s['canonical_identity'] or j['job_id'] not in ledger['terminal']:
                continue
            terminal = root / 'runs' / j['job_id'] / 'terminal.json'
            saved = load(terminal)
            history.append({'job': j, 'status': saved['status'], 'failure': saved.get('failure'),
                            'evidence': reference(terminal)})
        locations = {}
        for role in ('buggy', 'golden'):
            path = Path(s[role + '_program_path'])
            require(sha(path) == s[role + '_sha256'], 'Pinned candidate source changed')
            locations[role] = {'source': reference(path), 'relevant_lines': [
                {'line': n, 'text': line} for n, line in enumerate(path.read_text().splitlines(), 1)
                if any(k in line for k in ('scanf', 'gets(', 'char ', 'def ', 'return ', 'strcpy'))]}
        if s['source_guards'].get('scanf_s_requires_token'):
            specific = 'Native whitespace-only calls are rejected by the approved token contract; no all-route exclusion proof.'
        elif s['benchmark_family'] == 'Codeflaws':
            specific = 'Native length/transport and C counter definedness proofs absent; approved max length remains 127.'
        else:
            specific = 'Two-input delimiter/arity, full native support and independent validation population require reviewed proof.'
        rows.append({'canonical_identity': s['canonical_identity'], 'family': s['benchmark_family'],
                     'rank': s['rank_in_family'], 'status': 'PENDING',
                     'dataset_accepted': True, 'validation': s['validation'],
                     'validation_acceptance': s['validation_acceptance'],
                     'historical_validation_counts': dict(labels), 'distinct_valid_inputs': 64,
                     'training': s['training'], 'historical_source_truth': reference(root / 'runs' / pref_id / 'preflight_truth.json'),
                     'source_training_truth_verified': True, 'protected_seed_count': len(truth['protected_by_seed']),
                     'original_training_protected_overlap': False, 'historical_learning': history,
                     'source_contract': {k: s[k] for k in ('domain', 'source_guards', 'output_contract')},
                     'source_line_evidence': locations, 'specific_blocker': specific,
                     'all_route_support_verified': False, 'validation_separation_verified': False,
                     'finite_preflight_is_not_full_query_support': True,
                     'actual_validation_contamination_inferred': False})
    ivp = load(FINAL_IVP)
    require(ivp['status'] == 'RQ1_FINAL_EVIDENCE_AUDITED' and
            ivp['final_checkpoint_sha256'] == '16c78df5687a27ba5b929112f0b4b2641ab202e143a029bc08b11afe7e97eb6d',
            'Completed IVP audit binding changed')
    decisions = {k: False for k in ('prospective_nine_scope_approved', 'exact_cohort_frozen',
                                   'phase_resources_approved', 'native_replay_generalized_and_verified')}
    blockers = admission_blockers(rows, plan['original_consumed_learning_ids'], decisions)
    policy = load(bound(old['resource_policy']))
    calibration = policy['c_calibration_receipt']; bound(calibration)
    return {'schema': 'nine-subject-read-only-audit-v1', 'status': 'BLOCKED_SCIENTIFIC_ADMISSION',
            'original_manifest': reference(ORIGINAL), 'original_cohort': reference(COHORT),
            'original_checkpoint_sha256': CHECKPOINT, 'completed_ivp_audit': reference(FINAL_IVP),
            'original_runtime_dependencies': len(old['dependencies']), 'runtime_dependency_changes': runtime_changes,
            'accepted_dataset_count': 9, 'qualified_subject_count': 0, 'admissible_learning_jobs': 0,
            'conditional_learning_jobs': 1080, 'conditional_comparisons': 810,
            'original_consumed_nine_learning_jobs': len(plan['original_consumed_learning_ids']),
            'original_untouched_nine_learning_jobs': len(plan['original_untouched_learning_ids']),
            'rows': rows, 'blockers': blockers, 'intent': plan,
            'proposed_resource_policy': old['resource_policy'], 'calibration': calibration,
            'numerical_limits_changed': False, 'prior_resource_permissions_transferred': False,
            'discrepancies': [
                'Original ten manifest binds the historical IVP 64-input dataset, not the completed length-separated 256-input dataset; IVP is excluded here.',
                'Nine remaining identities match nine accepted 64-input datasets; accepted historical labels do not certify complete native-query separation.',
                'Historical V3 job IDs omit protocol identity: 12 original learning IDs are consumed; a new output root does not authorize repeating them.',
                'Replay V2 model/contract helpers are reusable, but its worker/executor admission is pinned to the completed 80-IVP continuation, not these nine subjects.'],
            'benchmark_source_calls_executed': 0, 'learning_executed': 0,
            'scientific_decisions_recorded': False}


def verify_artifact(path):
    saved = load(path)
    require(saved == reconstruct(), 'Independent read-only reconstruction differs from frozen audit')
    return {'status': 'NINE_SUBJECT_STATIC_EVIDENCE_RECONCILED', 'audit': reference(path),
            'scientific_admission': 'BLOCKED', 'qualified_subjects': 0,
            'learning_execution_authorized': False}
