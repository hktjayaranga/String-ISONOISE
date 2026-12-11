"""Disposable fixtures only; no reserved-final unit execution."""
import copy
import json
import os
from pathlib import Path
import time

import pytest

from tools.expanded_v7.common import InvalidEvidence, sha
from tools.expanded_v7.metrics import (detection, from_counts, matched_queries, query_yield,
                                       recovery, report_unit)
from tools.expanded_v7.bounded_quix import run_python, probe
from tools.expanded_v7.packaging import prepare_subject, verify_split, verify_mirror
from tools.expanded_v7.readiness import inspect
from tools.expanded_v7.analysis import subject_summaries, aggregate, cluster_interval


@pytest.mark.parametrize('pred,truth,expected', [
    (['a'], ['a'], (1, 1, 1)),
    (['a'], ['b'], (0, 0, 0)),
    ([], ['a'], (None, 0, 0)),
    ([], [], (None, None, None)),
    (['a'], [], (0, None, None)),
    (['a'], ['a', 'b'], (1, .5, 2/3)),
])
def test_metric_hand_calculations(pred, truth, expected):
    m = detection(pred, truth, universe=['a', 'b'])
    assert (m['precision'], m['recall'], m['f1']) == expected


@pytest.mark.parametrize('args', [(-1, 0, 0, 0, 0), (True, 0, 0, 1, 1),
                                  (1, 0, 0, 2, 1), (0, 1, 0, 0, 0)])
def test_malformed_counts_rejected(args):
    with pytest.raises(InvalidEvidence):
        from_counts(*args[:3], support=args[3], predicted_count=args[4])


def test_inconsistent_total_rejected():
    with pytest.raises(InvalidEvidence):
        from_counts(1, 1, 1, support=2, predicted_count=2, total=2)


@pytest.mark.parametrize('pred,truth', [(['a', 'a'], ['a']), (['a'], ['a', 'a']), (['c'], ['a'])])
def test_duplicate_or_unknown_observations_rejected(pred, truth):
    with pytest.raises(InvalidEvidence):
        detection(pred, truth, universe=['a', 'b'])


def test_query_zero_and_malformed():
    assert query_yield(0, 0)['yield'] is None
    assert query_yield(4, 1)['yield'] == .25
    for q, c in [(0, 1), (-1, 0), (True, 0)]:
        with pytest.raises(InvalidEvidence):
            query_yield(q, c)


def test_recovery_zero_fail_predictions():
    truth = [{'input': ['a'], 'label': 'FAIL'}, {'input': ['b'], 'label': 'PASS'}]
    pred = [{'input': ['a'], 'label': 'PASS'}, {'input': ['b'], 'label': 'PASS'}]
    result = recovery(pred, truth)
    assert result['FAIL']['precision'] is None and result['FAIL']['f1'] == 0
    for damaged in [pred[:1], pred + [pred[0]], [{'input': ['a'], 'label': None}]]:
        with pytest.raises(InvalidEvidence):
            recovery(damaged, truth)


@pytest.mark.parametrize('status', ['TIMEOUT', 'EXCEPTION', 'INCOMPLETE', 'FAILED'])
def test_incomplete_unit_never_has_metrics(status):
    assert report_unit({'status': status})['metrics'] is None


def test_query_budget_is_actual_distinct_and_equal():
    assert matched_queries([], [], eligible=['a'])['SISON'] == 0
    assert matched_queries(['a'], ['b'], eligible=['a', 'b'])['RND'] == 1
    for s, r in [(['a'], []), (['a', 'a'], ['b', 'a']), (['z'], ['b'])]:
        with pytest.raises(InvalidEvidence):
            matched_queries(s, r, eligible=['a', 'b'])


def program(tmp, body, subject='levenshtein'):
    p = tmp / (subject + '.py')
    p.write_text('def ' + subject + '(a, b):\n' + '\n'.join('    ' + x for x in body.splitlines()))
    return p


def test_bounded_normal_multi_component_and_repeat(tmp_path):
    p = program(tmp_path, 'return a + "|" + b')
    rows = [run_python(p, 'levenshtein', ('ab', 'cd'), timeout=2) for _ in range(2)]
    assert all(x['status'] == 'RETURNED' and x['value'] == 'ab|cd' for x in rows)


@pytest.mark.parametrize('body,status', [('raise ValueError("bad")', 'EXCEPTION'),
                                        ('import os\nos._exit(7)', 'CRASH'),
                                        ('import time\ntime.sleep(20)', 'TIMEOUT')])
def test_bounded_execution_outcomes(tmp_path, body, status):
    row = run_python(program(tmp_path, body), 'levenshtein', ('a', 'b'), timeout=2)
    assert row['status'] == status and 'label' not in row
    with pytest.raises(ProcessLookupError):
        os.kill(row['pid'], 0)


def test_bounded_slow_success_and_invalid_limits(tmp_path):
    p = program(tmp_path, 'import time\ntime.sleep(.2)\nreturn 1')
    assert run_python(p, 'levenshtein', ('a', 'b'), timeout=2)['status'] == 'RETURNED'
    for timeout in [None, 0, True, float('inf')]:
        with pytest.raises(InvalidEvidence):
            run_python(p, 'levenshtein', ('a', 'b'), timeout=timeout)
    with pytest.raises(InvalidEvidence):
        run_python(p, 'levenshtein', ('a', 2), timeout=2)
    with pytest.raises(ValueError):
        run_python(p, 'levenshtein', ('a',), timeout=2)


def test_bounded_descendants_terminated(tmp_path):
    pidfile = tmp_path / 'descendant.pid'
    body = ('import subprocess, time, signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n'
            'child = subprocess.Popen(["sleep", "60"])\n'
            f'open({str(pidfile)!r}, "w").write(str(child.pid))\ntime.sleep(60)')
    result = run_python(program(tmp_path, body), 'levenshtein', ('a', 'b'), timeout=2)
    assert result['status'] == 'TIMEOUT'
    pid = int(pidfile.read_text())
    proc = Path(f'/proc/{pid}/stat')
    assert not proc.exists() or proc.read_text().split()[2] == 'Z'


@pytest.fixture
def bench(tmp_path):
    root = tmp_path / 'original'
    for folder in ('python_programs', 'correct_python_programs', 'json_testcases'):
        (root / folder).mkdir(parents=True)
    sid = 'levenshtein'
    for folder, body in [('python_programs', 'return 3 if a in ("a", "e") else 2'),
                         ('correct_python_programs', 'return 2')]:
        program(root / folder, body, sid)
    values = [('a', 'b'), ('x', 'y'), ('c', 'd'), ('e', 'f')]
    suite = root / 'json_testcases' / (sid + '.json')
    suite.write_text(''.join(json.dumps([x, 2]) + '\n' for x in values))
    def row(index, value):
        return {'input_components': list(values[index]), 'input_path': str(suite) + '#' + str(index), 'label': value}
    subject = {'benchmark_family': 'QuixBugs', 'subject_identifier': sid,
               'buggy_program_path': str(root / 'python_programs' / (sid + '.py')),
               'golden_program_path': str(root / 'correct_python_programs' / (sid + '.py')),
               'original_test_suite_path': str(suite)}
    for p, h in [('buggy_program_path', 'buggy_sha256'), ('golden_program_path', 'golden_sha256')]:
        subject[h] = sha(subject[p])
    split = {'benchmark_family': 'QuixBugs', 'subject_identifier': sid,
             'training': [row(0, 'FAIL'), row(1, 'PASS')],
             'validation': [row(2, 'PASS'), row(3, 'FAIL')], 'protected_failing_input': row(0, 'FAIL')}
    return subject, split


def test_package_reproducible_and_separated(tmp_path, bench):
    subject, split = bench
    one = prepare_subject(subject, split, tmp_path / 'mirror1')
    two = prepare_subject(subject, split, tmp_path / 'mirror2')
    assert one['content_sha256'] == two['content_sha256']
    assert verify_mirror(one)['actual_training_count'] == 2
    with pytest.raises(FileExistsError):
        prepare_subject(subject, split, tmp_path / 'mirror1')
    p = Path(one['mirror_root']) / 'json_testcases/levenshtein.json'
    p.write_text(p.read_text() + json.dumps([['c', 'd'], 2]) + '\n')
    with pytest.raises(InvalidEvidence):
        verify_mirror(one)


@pytest.mark.parametrize('defect', ['overlap', 'duplicate', 'source', 'protected', 'label', 'original'])
def test_package_invalid_evidence(tmp_path, bench, defect):
    subject, split = copy.deepcopy(bench)
    if defect == 'overlap': split['validation'].append(split['training'][0])
    if defect == 'duplicate': split['validation'].append(split['validation'][0])
    if defect == 'source': subject['buggy_sha256'] = 'wrong'
    if defect == 'protected': split['protected_failing_input'] = split['validation'][0]
    if defect == 'label': split['validation'][0]['label'] = None
    if defect == 'original': split['training'][0]['input_components'] = ['wrong', 'b']
    with pytest.raises(InvalidEvidence):
        verify_split(subject, split)


def test_probe_exception_is_unlabelled(tmp_path, bench):
    subject, split = bench
    root = Path(subject['buggy_program_path']).parents[1]
    assert probe(root, 'levenshtein', ('a', 'b'), timeout=2)['label'] == 'FAIL'
    program(root / 'python_programs', 'raise ValueError("broken")')
    result = probe(root, 'levenshtein', ('a', 'b'), timeout=2)
    assert result['status'] == 'UNLABELLED_EXECUTION' and result['label'] is None


def test_readiness_valid_fixture_and_pending_real(tmp_path, bench):
    subject, split = bench
    package = prepare_subject(subject, split, tmp_path / 'mirror')
    result = inspect({'subjects': [subject]}, {'subjects': [split]},
                     {'scope': 'DISPOSABLE_FIXTURE'}, fixture=True, packages=[package])
    assert result['status'] == 'PASS' and result['production_ready'] is False
    assert inspect({'subjects': [subject, subject]}, {'subjects': [split]},
                   {'scope': 'DISPOSABLE_FIXTURE'}, fixture=True)['status'] == 'FAIL'
    bad = copy.deepcopy(split)
    bad['validation'].append(bad['training'][0])
    assert inspect({'subjects': [subject]}, {'subjects': [bad]},
                   {'scope': 'DISPOSABLE_FIXTURE'}, fixture=True)['status'] == 'FAIL'
    assert inspect({'subjects': [subject]}, {'subjects': [split]}, {}, fixture=True)['status'] == 'FAIL'


def test_analysis_repeated_seed_and_content_weighting():
    rows = [{'family': 'F', 'configuration': 'C', 'subject': s, 'rate': r,
             'seed': seed, 'realized_dose': .1, 'status': 'COMPLETED', 'difference': value}
            for s, value in [('s1', 1), ('s2', 1)] for seed in [1, 2] for r in [.05, .1]]
    rows.append({'family': 'F', 'configuration': 'D', 'subject': 's3', 'rate': .1,
                 'seed': 1, 'realized_dose': .1, 'status': 'COMPLETED', 'difference': 0})
    summaries = subject_summaries(rows)
    assert len(summaries) == 3
    assert aggregate(summaries)['family_balanced_mean'] == 2/3
    assert aggregate(summaries, configuration_weighted=True)['family_balanced_mean'] == .5
    assert cluster_interval(summaries, seed=17, resamples=100) == cluster_interval(summaries, seed=17, resamples=100)
    with pytest.raises(InvalidEvidence):
        subject_summaries(rows + [rows[0]])


def test_analysis_missing_does_not_become_zero():
    rows = [{'family': 'F', 'configuration': 'C', 'subject': 's', 'rate': .1,
             'seed': 1, 'realized_dose': .1, 'status': 'TIMEOUT', 'difference': None}]
    assert subject_summaries(rows) == []
    assert aggregate([])['family_balanced_mean'] is None


def saved_bundle():
    training = [{'input': ['f'], 'label': 'FAIL'}, {'input': ['a'], 'label': 'PASS'}]
    noisy = [{'input': ['f'], 'label': 'FAIL'}, {'input': ['a'], 'label': 'FAIL'}]
    validation = [{'input': ['v'], 'label': 'FAIL'}, {'input': ['w'], 'label': 'PASS'}]
    return {'status': 'COMPLETED', 'clean_training': training, 'validation': validation,
            'corruption_manifest': {'number_applied': 1, 'selected': [
                {'input': ['a'], 'old': 'PASS', 'new': 'FAIL'}]},
            'queries': {'SISON': [['a']], 'RND': [['a']]}, 'eligible': [['a']],
            'conditions': {'NC': noisy, 'RND': training, 'SISON': training, 'FULL': training},
            'predicted_noisy': [['a']], 'validation_predictions': {
                name: validation for name in ['NC', 'RND', 'SISON', 'FULL']}}


def test_saved_metric_adapter_does_not_modify_inputs():
    bundle = saved_bundle()
    before = copy.deepcopy(bundle)
    result = report_unit(bundle)
    assert result['detection']['f1'] == 1
    assert result['recovery']['SISON']['FAIL']['f1'] == 1
    assert bundle == before


@pytest.mark.parametrize('defect', ['manifest', 'nc', 'full', 'queries', 'missing_prediction', 'overlap', 'protected', 'counts'])
def test_saved_metric_adapter_fails_closed(defect):
    bundle = copy.deepcopy(saved_bundle())
    if defect == 'manifest': bundle['corruption_manifest']['number_applied'] = 2
    if defect == 'nc': bundle['conditions']['NC'] = bundle['clean_training']
    if defect == 'full': bundle['conditions']['FULL'] = bundle['conditions']['NC']
    if defect == 'queries': bundle['queries']['RND'] = []
    if defect == 'missing_prediction': bundle['validation_predictions']['NC'] = []
    if defect == 'overlap': bundle['validation'].append(bundle['clean_training'][0])
    if defect == 'protected': bundle['eligible'] = [['f']]
    if defect == 'counts': bundle['reported_counts'] = {'tp': 0, 'fp': 0, 'fn': 1, 'support': 1, 'predicted_count': 0}
    with pytest.raises(InvalidEvidence):
        report_unit(bundle)


def test_query_wrapper_observes_actual_frozen_random_calls():
    from random import Random
    from string_isonoise.models import Label
    from string_isonoise.core.context import Grammar2FixContext
    from string_isonoise.experiment.random_relabelling import random_relabelling
    from tools.expanded_v7.query_recording import RecordingOracle, audit_actual_queries
    context = Grammar2FixContext.from_input(('ff',), 'f')
    t = {('ff',): Label.FAIL, ('f',): Label.FAIL, ('a',): Label.PASS, ('b',): Label.PASS}
    sison = RecordingOracle(lambda x: Label.PASS)
    rnd = RecordingOracle(lambda x: Label.PASS)
    sison(('a',))
    result = random_relabelling(t, context, rnd, 1, Random(101))
    assert result.QR == 1
    assert audit_actual_queries(sison.calls, rnd.calls, reported_sison=1, reported_rnd=1,
                                eligible=[['a'], ['b']])['status'] == 'PASS'
    with pytest.raises(InvalidEvidence):
        audit_actual_queries(sison.calls, rnd.calls, reported_sison=2, reported_rnd=1,
                             eligible=[['a'], ['b']])


def test_noise_replay_all_requested_seeds():
    from types import SimpleNamespace
    from string_isonoise.models import Label
    from string_isonoise.core.context import Grammar2FixContext
    from tools.expanded_v7.noise import audit_evidence
    context = Grammar2FixContext.from_input(('ff',), 'f')
    t = {('ff',): Label.FAIL, ('f',): Label.FAIL, ('a',): Label.PASS, ('b',): Label.PASS}
    result = audit_evidence(SimpleNamespace(T=t, context=context, metadata={'run_id': 'fixture'}),
                            subject='fixture', seeds=[101 * i for i in range(1, 31)])
    assert result['units_checked'] == 90 and result['alias_repetitions'] == 30
    with pytest.raises(InvalidEvidence):
        audit_evidence(SimpleNamespace(T=t, context=context), subject='fixture', seeds=[1, 1])


def test_historical_output_namespaces_are_rejected():
    from tools.expanded_v7.common import disposable_destination
    with pytest.raises(InvalidEvidence):
        disposable_destination(Path.cwd() / 'results/stage5/g2f600/revised-reserved-final-execution/new')


def test_strict_quix_oracle_deadline_and_exception(tmp_path, bench):
    from tools.expanded_v7.bounded_quix import StrictQuixOracle, UnlabelledExecution
    from string_isonoise.oracle.trusted_oracle import UnitDeadline
    from string_isonoise.models import Label
    subject, _ = bench
    root = Path(subject['buggy_program_path']).parents[1]
    oracle = StrictQuixOracle(root, 'levenshtein', timeout_seconds=2)
    assert oracle(('a', 'b')) is Label.FAIL
    deadline_oracle = StrictQuixOracle(root, 'levenshtein', timeout_seconds=None,
                                      unit_deadline=UnitDeadline(time.monotonic() + 5))
    assert deadline_oracle(('x', 'y')) is Label.PASS
    with pytest.raises(ValueError):
        StrictQuixOracle(root, 'levenshtein', timeout_seconds=None)
    program(root / 'python_programs', 'raise RuntimeError("bad")')
    with pytest.raises(UnlabelledExecution) as exc:
        oracle(('a', 'b'))
    assert exc.value.record['status'] == 'EXCEPTION'


def test_actual_proposal_gate_pending_and_forged_approval_rejected():
    root = Path(__file__).resolve().parents[2]
    v5 = root / 'assessments/grammar2fix-methodological-closure-v5-20261104'
    v4 = root / 'assessments/grammar2fix-final-cohort-readiness-v4-20261103'
    cohort = json.loads((v5 / 'exact_proposed_cohort_manifest_200.json').read_text())
    cohort['provenance'] = 'ARCHIVE_DERIVED'
    splits = json.loads((v4 / 'validated_training_heldout_split_plan_200.json').read_text())
    approvals = {'decisions': [{'id': f'D{i}', 'researcher_approval_status': 'PENDING_RESEARCHER_APPROVAL'}
                               for i in range(1, 8)]}
    result = inspect(cohort, splits, approvals)
    assert result['status'] == 'BLOCKED_PENDING_APPROVAL'
    assert result['checks']['cohort_sources_split_labels'] == 'PASS'
    approvals['decisions'][0]['researcher_approval_status'] = 'APPROVED'
    assert inspect(cohort, splits, approvals)['status'] == 'FAIL'


def test_package_serialization_ambiguity_rejected(bench):
    subject, split = copy.deepcopy(bench)
    # Generated validation candidates can have components but no original row; codec must still reject ambiguity.
    split['validation'][0] = {'input_components': ['with_underscore', 'b'], 'label': 'PASS'}
    with pytest.raises(Exception, match='Underscore'):
        verify_split(subject, split)


def test_production_preparation_stops_before_writing_when_approval_missing(tmp_path):
    from tools.expanded_v7.production import prepare_candidates
    from tools.expanded_v7.approval import PendingApproval
    approval = tmp_path / 'pending.json'
    approval.write_text(json.dumps({'decisions': []}))
    output = tmp_path / 'must-not-exist'
    with pytest.raises(PendingApproval):
        prepare_candidates(cohort_path=tmp_path/'missing_cohort', split_path=tmp_path/'missing_split',
                           protocol_path=tmp_path/'missing_protocol', approval_path=approval, output=output)
    assert not output.exists()
