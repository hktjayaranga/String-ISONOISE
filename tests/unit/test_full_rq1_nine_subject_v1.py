"""Non-scientific fixtures only: no candidate imports, sources or model execution."""
from copy import deepcopy
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3.common import CampaignFatal, digest, load
from tools.full_rq1_campaign_v3.manifest import schedule
from tools.full_rq1_campaign_v3.runner import run_core
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_nine_subject_v1.planning import (
    COUNTS, EXCLUDED, original_nine, intent, admission_blockers, untouched_jobs)
from tools.full_rq1_nine_subject_v1.analysis import analyse


def original():
    subjects = [{'canonical_identity': f'{family}/synthetic-{n}', 'benchmark_family': family,
                 'rank_in_family': n} for family, count in COUNTS.items() for n in range(1, count + 1)]
    subjects.append({'canonical_identity': EXCLUDED, 'benchmark_family': 'QuixBugs', 'rank_in_family': 3})
    return {'subjects': subjects, 'plan': schedule(subjects)}


def positive_rows():
    return [{'canonical_identity': s['canonical_identity'], 'all_route_support_verified': True,
             'validation_separation_verified': True, 'source_training_truth_verified': True,
             'dataset_accepted': True} for s in original_nine(original())]


def decisions():
    return dict.fromkeys(('prospective_nine_scope_approved', 'exact_cohort_frozen',
                          'phase_resources_approved', 'native_replay_generalized_and_verified'), True)


def test_exact_nine_grid_and_noise_assignments():
    old = original(); result = intent(old, set())
    assert len(result['plan']['learning']) == 1080
    assert result['conditional_paired_comparisons'] == 810
    assert len(result['plan']['pilot_job_ids']) == 16
    assert not result['executable'] and not result['researcher_execution_authorized']
    assert result == intent(old, set())
    by_id = {j['job_id']: j for j in old['plan']['learning']}
    assert all(by_id[j['job_id']] == j for j in result['plan']['learning'])


@pytest.mark.parametrize('defect', ['missing_ivp', 'duplicate', 'family_substitution'])
def test_roster_changes_rejected(defect):
    m = original()
    if defect == 'missing_ivp': m['subjects'][-1]['canonical_identity'] = 'QuixBugs/other'
    elif defect == 'duplicate': m['subjects'][0] = deepcopy(m['subjects'][1])
    else: m['subjects'][0]['benchmark_family'] = 'QuixBugs'
    with pytest.raises(CampaignFatal): original_nine(m)


def test_changed_scientific_schedule_rejected():
    m = original(); m['plan']['learning'][0]['noise_seed'] = 123
    with pytest.raises(CampaignFatal): intent(m, set())


def test_consumed_ids_never_become_new_runs():
    m = original(); ids = {j['job_id'] for j in schedule(original_nine(m))['learning'][:12]}
    r = intent(m, ids)
    assert len(r['original_consumed_learning_ids']) == 12
    assert len(r['original_untouched_learning_ids']) == 1068
    assert not ids.intersection(r['original_untouched_learning_ids'])


@pytest.mark.parametrize('key', ['all_route_support_verified', 'validation_separation_verified',
                                'source_training_truth_verified', 'dataset_accepted'])
def test_single_missing_subject_gate_blocks_whole_batch(key):
    rows = positive_rows(); rows[8][key] = False
    assert {'subject': rows[8]['canonical_identity'], 'gate': key} in admission_blockers(rows, [], decisions())


def test_reuse_and_phase_permissions_not_transferred():
    repeated = ['consumed-one']; d = decisions()
    assert admission_blockers(positive_rows(), repeated, d)
    d['explicit_consumed_identity_decision'] = digest(sorted(repeated))
    assert admission_blockers(positive_rows(), repeated, d) == []
    d['phase_resources_approved'] = False
    assert admission_blockers(positive_rows(), repeated, d)


def test_untouched_reconciliation_rejects_unknown_or_duplicate():
    jobs = [{'job_id': 'a'}, {'job_id': 'b'}]
    assert untouched_jobs(jobs, {'a'}) == [{'job_id': 'b'}]
    with pytest.raises(CampaignFatal): untouched_jobs(jobs, {'unknown'})
    with pytest.raises(CampaignFatal): untouched_jobs(jobs + jobs, set())


def metrics(accuracy):
    return {'n': 64, 'accuracy': accuracy, 'fail_recall': 0., 'fail_precision': None, 'fail_f1': None}


def measured(job, accuracy=.75):
    return {'job': job, 'status': 'VERIFIED', 'metrics': metrics(accuracy), 'dataset_sha256': 'd' * 64,
            'noise': {'realized_noise_rate_defined': True, 'realized_noise_rate': .1},
            'queries': {'logical_human_queries': 20, 'cached_pair_role_requests': 3,
                        'invalid_or_blocked': 0, 'new_unique_active_labels': 17, 'physical_executions': 34},
            'runtime': {'worker': .01}}


def test_analysis_keeps_failures_missing_pairs_and_distinct_populations():
    jobs = intent(original(), set())['plan']['learning']
    selected = jobs[:4]; sid = selected[0]['subject']
    terminals = {j['job_id']: measured(j) for j in selected[:2]}
    terminals[selected[2]['job_id']] = {'job': selected[2], 'status': 'FAILED_LEARNING', 'metrics': None}
    counts = {j['subject']: {'PASS': 59, 'FAIL': 5} for j in jobs}
    r = analyse(jobs, terminals, counts, {j['subject']: 'd' * 64 for j in jobs})
    assert r['intended'] == 1080 and r['unattempted'] == 1077
    assert r['terminal_counts']['FAILED_LEARNING'] == 1
    assert r['subjects'][sid]['pairs']['NOISY_05']['missing'] == 29
    assert r['subjects'][sid]['pairs']['NOISY_10']['missing'] == 30
    assert r['subjects'][sid]['arms']['CLEAN']['metrics']['fail_precision']['n'] == 0
    assert r['subjects'][sid]['arms']['CLEAN']['metrics']['queries']['mean'] == 20
    assert r['subjects'][sid]['arms']['CLEAN']['metrics']['realized_noise']['mean'] == .1
    assert r['cross_subject_descriptive_only']['NOISY_05']['not_pooled_input_accuracy']


def test_failed_run_cannot_supply_metrics():
    jobs = intent(original(), set())['plan']['learning']; j = jobs[0]
    with pytest.raises(CampaignFatal):
        analyse(jobs, {j['job_id']: {'job': j, 'status': 'FAILED_LEARNING', 'metrics': metrics(.9)}}, {}, {})


@pytest.mark.parametrize('defect', ['dataset', 'denominator'])
def test_incomparable_dataset_or_denominator_rejected(defect):
    jobs = intent(original(), set())['plan']['learning']; j = jobs[0]; row = measured(j)
    if defect == 'dataset': row['dataset_sha256'] = 'another-dataset'
    else: row['metrics']['n'] = 20
    with pytest.raises(CampaignFatal):
        analyse(jobs, {j['job_id']: row}, {j['subject']: {'PASS': 59, 'FAIL': 5}}, {j['subject']: 'd' * 64})


def test_v3_batch_engine_records_scientific_failure_and_stops_on_global_failure(tmp_path):
    # Exercise the unchanged real journal/scheduler with an in-memory executor.
    subjects = original()['subjects'][:1]; plan = schedule(subjects)
    plan['learning'] = plan['learning'][:4]
    m = {'plan': plan, '_manifest_sha256': 'a' * 64}
    allowed = [j['job_id'] for j in plan['preflight'] + plan['learning']]
    auth = {'session_id': 'synthetic-001', 'phase': 'PILOT', 'permitted_job_ids': allowed,
            'session_job_limit': 5, 'session_wall_seconds': 60, '_authorization_sha256': 'b' * 64}
    policy = {'run_wall_seconds': 1, 'minimum_free_disk_bytes': 0}
    seen = []
    def executor(job, folder):
        seen.append(job['job_id'])
        if job['phase'] == 'PREFLIGHT': return {'status': 'VERIFIED_PREFLIGHT', 'metrics': None}
        if job['arm'] == 'CLEAN': return {'status': 'FAILED_LEARNING', 'metrics': None,
                                        'failure': {'source_outcome': 'INVALID_INPUT'}}
        if job['arm'] == 'NOISY_10': raise CampaignFatal('synthetic shared containment violation')
        return {'status': 'VERIFIED', 'metrics': metrics(.75)}
    root = tmp_path / 'campaign'
    r = run_core(m, auth, policy, root, executor)
    assert r['status'] == 'STOPPED_FATAL' and r['processed'] == 4
    audited = audit_ledger(m, root)
    assert len(audited['started']) == 4 and len(audited['terminal']) == 4
    assert [r['status'] for r in audited['terminal'].values()] == [
        'VERIFIED_PREFLIGHT', 'FAILED_LEARNING', 'VERIFIED', 'CAMPAIGN_FATAL']
    assert len(untouched_jobs(plan['preflight'] + plan['learning'], set(audited['started']))) == 1
    # No exact checkpoint-bound new authorization => refusal before any new job.
    with pytest.raises(CampaignFatal): run_core(m, auth, policy, root, executor)
    assert len(seen) == 4


def test_cli_has_no_source_or_learning_entrypoint():
    import ast
    p = Path(__file__).resolve().parents[2] / 'tools/full_rq1_nine_subject_v1/__main__.py'
    tree = ast.parse(p.read_text())
    commands = [c.args[0].value for c in ast.walk(tree) if isinstance(c, ast.Call) and
                isinstance(c.func, ast.Attribute) and c.func.attr == 'add_parser']
    assert commands == ['inspect', 'verify']
