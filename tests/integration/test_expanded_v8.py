"""Audit previously generated development evidence, never reserved-final units."""
import json
from pathlib import Path

import pytest

from tools.expanded_v7.common import read, sha
from tools.expanded_v7.query_recording import audit_actual_queries
from tools.expanded_v8.audit_run import OUT
from tools.expanded_v8.full_learning import audit
from tools.expanded_v8.verify_integration import verify


@pytest.fixture(scope='module')
def full():
    if not (OUT/'full_grammar2fix_integration_test_report.json').is_file():
        pytest.skip('V8 development integration evidence unavailable')
    return verify()


@pytest.mark.parametrize('name', ['clean', 'clean_repeat', 'noisy', 'noisy_repeat'])
def test_complete_grammar_and_independent_evaluation(full, name):
    row = next(r for r in full['executions'] if r['name']==name)
    assert row['audit']['status']=='PASS'
    assert row['independent_evaluation']['status']=='PASS'
    assert row['independent_evaluation']['complete_grammar_graph_roundtrip_matches_live']
    assert row['independent_evaluation']['pass_support'] > 0
    assert row['independent_evaluation']['fail_support'] > 0


def test_same_seed_full_graph_evidence_and_noise_reproduce(full):
    for a,b in [('clean','clean_repeat'), ('noisy','noisy_repeat')]:
        left,right=[next(r for r in full['executions'] if r['name']==x)['audit'] for x in (a,b)]
        for k in ['grammar_sha256','evidence_sha256','online_events_sha256']:
            assert left[k]==right[k]


def test_online_corruption_and_trusted_seed(full):
    by={r['name']:r['audit'] for r in full['executions']}
    assert by['clean']['injected_mistakes']==0
    assert by['noisy']['injected_mistakes']>0
    assert by['clean']['logical_learning_calls'] != by['noisy']['logical_learning_calls']
    for a in list(by.values())[:4]:
        assert a['protected_failing_seed_unchanged'] and a['zero_validation_overlap']
        assert a['seeded_online_noise_replay_matches']


def test_whole_timeout_is_missing_result(full):
    row=next(r for r in full['executions'] if r['name']=='forced_timeout')
    assert row['audit']=={'status':'TIMEOUT','metrics':None,'complete_grammar_available':False}


def test_forbidden_validation_query_stops_before_label():
    path=OUT/'validation_collision_guard_test.json'
    if not path.is_file():
        pytest.skip('Negative integration fixture unavailable')
    row=read(path)
    assert row['status']=='PASS' and row['no_oracle_call_or_label_supplied']
    assert row['execution']['status']=='BLOCKED_VALIDATION_COLLISION'
    assert row['metrics'] is None


def test_counts_distinguish_labels_from_program_probes(full):
    for r in full['executions'][:4]:
        a=r['audit']
        assert a['actual_learning_program_executions']==2*a['actual_learning_label_queries']+a['auxiliary_buggy_only_program_probes']
        assert a['logical_learning_calls']==a['actual_learning_label_queries']+a['cache_hits']


def test_independent_audit_rejects_changed_noise_event(full, tmp_path):
    import shutil
    from tools.expanded_v8.audit_run import ROOT
    receipt=next(x for x in read(ROOT/'assessments/expanded-experiment-preparation-v7-20261104/provisional_package_manifests_200.json')['subjects'] if x['subject_identifier']=='lcs_length')
    source=Path(next(r for r in full['executions'] if r['name']=='noisy')['output'])
    for name in ['execution_receipt.json','context.json','manifest.json','complete_oracle.json','online_noise.jsonl','actual_oracle_calls.jsonl','evidence.jsonl']:
        shutil.copyfile(source/name,tmp_path/name)
    path=tmp_path/'online_noise.jsonl'
    events=[json.loads(x) for x in path.read_text().splitlines()]
    events[0]['recorded_label']='Fail' if events[0]['recorded_label']=='Pass' else 'Pass'
    path.write_text(''.join(json.dumps(x)+'\n' for x in events))
    with pytest.raises(AssertionError):audit(tmp_path,receipt)


@pytest.fixture(scope='module')
def queries():
    if not (OUT/'query_budget_integration_test_report.json').is_file():
        pytest.skip('V8 development query evidence unavailable')
    return read(OUT/'query_budget_integration_test_report.json')


def test_real_frozen_algorithm_equal_actual_calls(queries):
    a=queries['actual_frozen_algorithm']
    assert a['status']=='PASS' and a['N']==30 and a['D']==22
    s,r=a['actual_sison_calls'],a['actual_rnd_calls']
    assert len(s)==len(r)==a['verified_cache_count']>0
    assert all(x['status']=='LABELLED' for x in s+r)
    assert a['physical_program_executions']==[2*len(s),2*len(r)]
    assert a['same_corrupted_evidence'] and a['protected_seed_unchanged']


def test_real_cached_decisions_do_not_increment_queries(queries):
    a=queries['actual_frozen_algorithm']
    assert a['sison_cache_hit_decisions']>0
    assert len({tuple(x['input']) for x in a['actual_sison_calls']})==len(a['actual_sison_calls'])


def test_zero_budget_and_incomplete_accounting(queries):
    f=queries['accounting_seams']
    assert f['zero']=={'sison_queries':0,'rnd_queries':0,'actual_calls':0}
    assert f['cache']['cache_hits']>0
    assert f['incomplete']['completed_calls']==0
    assert f['incomplete']['reported_QR'] is None
    assert f['incomplete']['paired_metrics'] is None
    assert f['incomplete']['RND']=='NOT_RUN'


def test_mismatched_actual_budget_rejected(queries):
    a=queries['actual_frozen_algorithm']
    with pytest.raises(ValueError):
        audit_actual_queries(a['actual_sison_calls'],a['actual_rnd_calls'][:-1],
            reported_sison=len(a['actual_sison_calls']),reported_rnd=len(a['actual_rnd_calls']),
            eligible=[x['input'] for x in a['actual_sison_calls']+a['actual_rnd_calls']])
