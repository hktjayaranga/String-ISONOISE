"""Independent static intent checks; does not trust producer admission flags.

Reconstruct the identity grid directly from the pinned original manifest and
ledger. This certifies a BLOCKED intent, never an executable scientific release.
Existing family verifiers reconstruct the historical datasets from raw evidence.
"""
from pathlib import Path
from collections import Counter
from tools.full_rq1_campaign_v3.common import load, bound, require, digest, sha, SEEDS, ARMS
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_campaign_v3.verification import verify_validation
from tools.full_rq1_stage_c3_v1.contract import input_identity


def verify(intent_path, audit_path):
    m, audit = load(intent_path), load(audit_path)
    old = load(bound(m['original_manifest']))
    require(m['original_manifest']['sha256'] ==
            'b6bef398c985f4c8c3971f7c10d8b69977b7ff3ca084094b0e0c2002c25e7bab',
            'Wrong historical roster')
    bound(m['original_cohort'])
    expected = [s for s in old['subjects'] if s['canonical_identity'] != 'QuixBugs/is_valid_parenthesization']
    require(len(expected) == 9 and m['subjects'] == expected, 'Original identities/contracts substituted')
    require(m['executable'] is False and m['researcher_execution_authorized'] is False and
            m['status'] == 'BLOCKED_SCIENTIFIC_ADMISSION' and m['admissible_learning_jobs'] == 0 and
            m['qualified_subject_count'] == 0 and m['concurrency'] == 1 and m['no_automatic_retry'] is True,
            'Blocked intent cannot authorize scientific execution')
    rows = m['plan']['learning']
    keys = {(s['canonical_identity'], seed, arm): rate for s in expected for seed in SEEDS for arm, rate in ARMS}
    require(len(rows) == 1080 and len({j['job_id'] for j in rows}) == 1080 and
            {(j['subject'], j['seed'], j['arm']) for j in rows} == set(keys), 'Scientific grid mismatch')
    previous = {j['job_id']: j for j in old['plan']['learning']}
    for j in rows:
        require(j['job_id'] == 'rq1-' + digest([j['subject'], j['seed'], j['arm']])[:24] and
                previous.get(j['job_id']) == j and j['rate'] == keys[j['subject'], j['seed'], j['arm']],
                'Original job/noise assignment changed')
    accounting = audit_ledger(old, Path(old['output_root']))
    consumed = [j['job_id'] for j in rows if j['job_id'] in accounting['started']]
    require(accounting['checkpoint_sha256'] == audit['original_checkpoint_sha256'] and len(consumed) == 12 and
            consumed == m['original_consumed_learning_ids'] and
            m['original_untouched_learning_ids'] == [j['job_id'] for j in rows if j['job_id'] not in consumed],
            'Consumed job reconciliation changed')
    pilot = [j['job_id'] for j in rows if j['seed'] == 101 and j['subject'] in {
        min((s for s in expected if s['benchmark_family'] == family), key=lambda s: s['rank_in_family'])['canonical_identity']
        for family in {s['benchmark_family'] for s in expected}}]
    require(len(pilot) == 16 and m['plan']['pilot_job_ids'] == pilot, 'Representative pilot changed')
    by_id = {r['canonical_identity']: r for r in audit['rows']}
    require(set(by_id) == {s['canonical_identity'] for s in expected} and len(audit['rows']) == 9,
            'Audit roster changed')
    verified = []
    for s in expected:
        for role in ('buggy', 'golden'):
            require(sha(s[role + '_program_path']) == s[role + '_sha256'], 'Pinned source changed')
        data = load(bound(s['validation'])); training = load(bound(s['training']))
        verify_validation(s, data)
        labels = Counter(r['label'] for r in data['validation'])
        require(set(labels) == {'PASS', 'FAIL'} and len(data['validation']) == 64 and min(labels.values()) >= 5,
                'Dataset adequacy failed')
        ids = [input_identity(r['input']) for r in data['validation']]
        require(len(set(ids)) == 64 and not set(ids) & {input_identity(r[0]) for r in training['cases']},
                'Historical training/dataset overlap')
        acceptance = load(bound(s['validation_acceptance']))
        row = acceptance.get('datasets', {}).get(s['canonical_identity'], acceptance)
        require(row['dataset_sha256'] == s['validation']['sha256'] and
                row['status'] in {'ACCEPTED_VALIDATION', 'APPROVED_VALIDATION_DATASET_ACCEPTANCE'} and
                acceptance.get('researcher_name') and acceptance.get('confirmation'), 'Acceptance binding changed')
        a = by_id[s['canonical_identity']]
        require(a['historical_validation_counts'] == dict(labels) and a['validation'] == s['validation'] and
                a['all_route_support_verified'] is False and a['validation_separation_verified'] is False and
                a['status'] == 'PENDING', 'Historical adequacy promoted to native eligibility')
        verified.append({'canonical_identity': s['canonical_identity'], 'counts': dict(labels),
                         'historical_raw_validation_reconstructed': True,
                         'new_native_eligibility': 'PENDING'})
    bound(m['resource_policy'])
    require(m['resource_policy'] == old['resource_policy'], 'Numerical resource policy changed')
    changed = [path for path, expected_sha in old['dependencies'].items() if sha(path) != expected_sha]
    require(changed == audit['runtime_dependency_changes'] == [], 'Runtime dependency changed')
    return {'status': 'NINE_SUBJECT_INTENT_AND_HISTORICAL_DATA_RECONCILED',
            'intent_sha256': sha(intent_path), 'audit_sha256': sha(audit_path),
            'subjects': verified, 'conditional_jobs': 1080, 'consumed_original_ids': len(consumed),
            'untouched_original_ids': 1068, 'admissible_jobs': 0,
            'execution_release': 'BLOCKED_SCIENTIFIC_ADMISSION', 'new_source_calls': 0, 'new_learning_runs': 0}
