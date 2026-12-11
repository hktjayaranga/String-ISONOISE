"""Reuse V3 schedules without transferring historical scientific permissions.

The resulting intent is deliberately non-executable. A successful historical
preflight, accepted dataset, or lexical scan is not an all-route certificate.
"""
from tools.full_rq1_campaign_v3.common import require, digest, SEEDS, ARMS
from tools.full_rq1_campaign_v3.manifest import schedule

EXCLUDED = 'QuixBugs/is_valid_parenthesization'
COUNTS = {'Codeflaws': 2, 'IntroClass Syllables': 2,
          'IntroClass Checksum': 3, 'QuixBugs': 2}


def original_nine(original):
    subjects = original['subjects']
    require(len(subjects) == 10 and len({s['canonical_identity'] for s in subjects}) == 10,
            'Exact original ten required')
    require(sum(s['canonical_identity'] == EXCLUDED for s in subjects) == 1,
            'Completed IVP identity missing or duplicated')
    nine = [s for s in subjects if s['canonical_identity'] != EXCLUDED]
    require({f: sum(s['benchmark_family'] == f for s in nine) for f in COUNTS} == COUNTS,
            'Original nine family allocation changed')
    return nine


def intent(original, consumed):
    nine = original_nine(original)
    plan = schedule(nine)
    historical = {j['job_id']: j for j in original['plan']['learning']}
    require(len(plan['learning']) == 1080 and
            all(historical.get(j['job_id']) == j for j in plan['learning']),
            'New scientific identity, noise assignment or seed introduced')
    repeated = [j['job_id'] for j in plan['learning'] if j['job_id'] in consumed]
    return {'schema': 'native-rq1-nine-subject-intent-v1',
            'status': 'BLOCKED_SCIENTIFIC_ADMISSION', 'executable': False,
            'researcher_execution_authorized': False, 'subjects': nine,
            'family_counts': COUNTS, 'seeds': list(SEEDS),
            'arms': [list(a) for a in ARMS], 'plan': plan,
            'conditional_learning_runs': 1080, 'conditional_paired_comparisons': 810,
            'original_consumed_learning_ids': repeated,
            'original_untouched_learning_ids': [j['job_id'] for j in plan['learning']
                                                if j['job_id'] not in consumed],
            'pilot_selection': 'EARLIEST_ORIGINAL_RANK_PER_FAMILY_SEED_101_ALL_FOUR_ARMS',
            'concurrency': 1, 'no_automatic_retry': True,
            'cohort_and_dataset_changes_require_explicit_approval': True}


def admission_blockers(rows, repeated_ids, decisions):
    """Assess a proposal; this never grants an execution permission.

    Positive certificate/validation results must come from the separately bound
    native-qualification verifiers, not from the historical alphabet decisions.
    """
    require(len(rows) == 9 and len({r['canonical_identity'] for r in rows}) == 9,
            'All nine subjects must be accounted for')
    blockers = []
    for row in rows:
        for key in ('all_route_support_verified', 'validation_separation_verified',
                    'source_training_truth_verified'):
            if row.get(key) is not True:
                blockers.append({'subject': row['canonical_identity'], 'gate': key})
        if row.get('dataset_accepted') is not True:
            blockers.append({'subject': row['canonical_identity'], 'gate': 'dataset_accepted'})
    for key in ('prospective_nine_scope_approved', 'exact_cohort_frozen',
                'phase_resources_approved', 'native_replay_generalized_and_verified'):
        if decisions.get(key) is not True:
            blockers.append({'subject': None, 'gate': key})
    if repeated_ids and decisions.get('explicit_consumed_identity_decision') != digest(sorted(repeated_ids)):
        blockers.append({'subject': None, 'gate': 'explicit_consumed_identity_decision'})
    return blockers


def untouched_jobs(jobs, started):
    require(len({j['job_id'] for j in jobs}) == len(jobs), 'Duplicate planned job')
    require(set(started) <= {j['job_id'] for j in jobs}, 'Unknown consumed job')
    return [j for j in jobs if j['job_id'] not in started]
