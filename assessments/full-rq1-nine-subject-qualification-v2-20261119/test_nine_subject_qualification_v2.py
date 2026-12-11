"""Twenty frozen non-scientific groups. PREPARED; NOT EXECUTED.

No candidate imports, source calls, compilers, validation generators or learning.
"""
import copy
import json
import random
from pathlib import Path
import numpy as np
import pytest
from tools.full_rq1_campaign_v3.common import ROOT, load, new_json, sha, CampaignFatal
from tools.full_rq1_nine_subject_v2.qualification import original_scope, box_contract, compile_subset, verify_subject
from tools.full_rq1_campaign_v3_native_qualification_v1.contracts import label_pair
from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
from tools.full_rq1_oracle_replay_v2.contract import capture_rng, replay_predictions, order_binding, restore_order

B = ROOT / 'assessments/full-rq1-nine-subject-qualification-v2-20261119'


@pytest.fixture(autouse=True)
def no_source_or_learning(request, monkeypatch):
    import subprocess, os
    from tools.full_rq1_nine_subject_v2 import replay_worker, replay_executor
    from tools.full_rq1_campaign_v3 import adapters, worker
    m = load(B / 'REGRESSION_MANIFEST_PENDING.json'); root = Path(m['output_root'])
    assert root.exists() and load(root / 'request.json')['manifest_sha256'] == sha(B / 'REGRESSION_MANIFEST_PENDING.json')
    calls = []
    def forbidden(*a, **k):
        calls.append('FORBIDDEN_SOURCE_PROCESS_OR_LEARNING'); raise AssertionError('Non-scientific test scope')
    for obj, key in ((subprocess, 'Popen'), (subprocess, 'run'), (os, 'system'),
                     (replay_worker, 'run'), (worker, 'run'), (replay_executor.RealExecutor, '__call__'),
                     (adapters.SourcePair, '__call__'), (adapters, 'compile_sources')):
        monkeypatch.setattr(obj, key, forbidden)
    yield
    new_json(root / ('scope-' + request.node.name + '.json'), {
        'test_id': request.node.name, 'source_and_learning_entrypoints_blocked': True,
        'blocked_requests': calls, 'source_executions': 0, 'learning_runs': 0})


def domain(arity=1, maximum=10, alphabet='ab'):
    return {'transport': 'PYTHON_TYPED_JSON', 'components': [
        {'min_length': 0, 'max_length': maximum, 'alphabet': alphabet, 'first_alphabet': alphabet}
        for _ in range(arity)]}


def box(minimum=0, maximum=10, alphabet='ab'):
    return {'min_length': minimum, 'max_length': maximum, 'alphabet': alphabet}


def test_01_exact_original_seven_scope():
    _, roster = original_scope()
    seven = [s for s in roster.values() if (s['benchmark_family'], s['rank_in_family']) not in
             {('IntroClass Syllables', 1), ('IntroClass Checksum', 4)}]
    assert len(roster) == 9 and len(seven) == 7
    assert not any(s['canonical_identity'].endswith('/is_valid_parenthesization') for s in seven)


def test_02_box_within_contract():
    assert box_contract([box()], domain(), {})


def test_03_length_contract_escape():
    with pytest.raises(CampaignFatal): box_contract([box(maximum=11)], domain(), {})


def test_04_whitespace_token_guard():
    d = domain(alphabet='a '); d['transport'] = 'GNU_ECHO_LITERAL_EQUIVALENT'
    with pytest.raises(CampaignFatal):
        box_contract([box(1, 10, 'a ')], d, {'scanf_s_requires_token': True, 'scanf_s_buffer_bytes': 11})


def test_05_echo_option_only_operand():
    d = domain(alphabet='-e'); d['transport'] = 'GNU_ECHO_LITERAL_EQUIVALENT'
    with pytest.raises(CampaignFatal): box_contract([box(1, 10, '-e')], d, {})


def test_06_two_input_delimiter_contract():
    with pytest.raises(CampaignFatal): box_contract([box(alphabet='a_'), box()], domain(2, alphabet='ab_'), {})


def test_07_strict_integer_not_boolean():
    with pytest.raises(RuntimeError):
        label_pair({'buggy': {'outcome': 'DEFINED', 'value': True},
                    'golden': {'outcome': 'DEFINED', 'value': 1}}, {'output_contract': 'PYTHON_INT'})


def test_08_undefined_never_labels():
    for outcome in ('INVALID_INPUT', 'UNDEFINED_EXECUTION', 'CRASH', 'TIMEOUT', 'INCONCLUSIVE', 'INFRASTRUCTURE_ERROR'):
        assert label_pair({'buggy': {'outcome': outcome}, 'golden': {'outcome': 'DEFINED', 'value': 1}},
                          {'output_contract': 'PYTHON_INT'}) is None


def test_09_empty_positive_sample_not_certificate():
    with pytest.raises(CampaignFatal): compile_subset({})


def test_10_recorded_counterexamples_not_overturned():
    _, roster = original_scope()
    for s in roster.values():
        if (s['benchmark_family'], s['rank_in_family']) in {('IntroClass Syllables', 1), ('IntroClass Checksum', 4)}:
            with pytest.raises(CampaignFatal): verify_subject(s, {})


def test_11_label_blind_overlap_membership():
    language = [[box(0, 10, 'ab')]]
    assert contains(['ab'], language)
    assert not contains(['ab_'], language)


def test_12_source_contract_substitution_rejected():
    _, roster = original_scope(); s = copy.deepcopy(next(iter(roster.values())))
    s['domain']['components'][0]['max_length'] += 1
    with pytest.raises(CampaignFatal): verify_subject(s, {})


def test_13_two_input_replay_exact_rng_sequence():
    before = capture_rng(); inputs = [('a', 'b'), ('ab', ''), ('', 'ba')]
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    graph = {'schema_version': 1, 'oracle_kind': 'OG_complete_Grammar2Fix', 'multiple_inputs': True,
             'parsers': [{'fmin': 'a_b', 'assignment': [['a', 'b']], 'negative_assignment': None, 'start': 'S',
                'states': {'S': {'start': True, 'final': False, 'transitions': {'all_fmin1': 'q1'}},
                           'q1': {'start': False, 'final': False, 'transitions': {'_': 'q2'}},
                           'q2': {'start': False, 'final': False, 'transitions': {'all_fmin2': 'F'}},
                           'F': {'start': False, 'final': True, 'transitions': None}}}]}
    oracle = CompleteOracle(graph, Serialization(2, 'ab'))
    f = lambda pair: (oracle(pair), float(np.random.random()), random.random())
    assert replay_predictions(f, inputs, before) == replay_predictions(f, inputs, before)
    assert capture_rng() == before


def test_14_transition_order_preserved():
    graph = {'parsers': [{'states': {'S': {'transitions': {'z': 'q', 'a': 'q'}}, 'q': {'transitions': None}}}]}
    binding = order_binding(graph)
    restored = restore_order(json.loads(json.dumps(graph, sort_keys=True)), binding)
    assert list(restored['parsers'][0]['states']['S']['transitions']) == ['z', 'a']
    bad = copy.deepcopy(binding); bad['branches'][0]['transitions']['S'] = ['a', 'a']
    with pytest.raises(CampaignFatal): restore_order(graph, bad)


def test_15_native_learning_body_unchanged():
    old = (ROOT / 'tools/full_rq1_oracle_replay_v2/worker.py').read_text()
    new = (ROOT / 'tools/full_rq1_nine_subject_v2/replay_worker.py').read_text()
    start = "    subject = settings['source']"
    assert old[old.index(start):old.index('        from .model import finish_export')] == new[
        new.index(start):new.index('        from tools.full_rq1_oracle_replay_v2.model import finish_export')]


def test_16_new_generic_worker_and_verifier_routes():
    source = (ROOT / 'tools/full_rq1_nine_subject_v2/replay_executor.py').read_text()
    assert 'tools.full_rq1_nine_subject_v2.replay_worker' in source
    assert 'tools.full_rq1_nine_subject_v2.verify_run' in source
    assert 'tools.full_rq1_oracle_replay_v2.worker' not in source
    assert 'tools.full_rq1_oracle_replay_v2.evaluation' in source


def test_17_draft_cannot_reach_host_or_source():
    from tools.full_rq1_nine_subject_v2.admission import verify_replay_manifest
    with pytest.raises(CampaignFatal): verify_replay_manifest({'schema': 'pending'})


def test_18_consumed_and_untouched_accounting():
    from tools.full_rq1_nine_subject_v1.planning import untouched_jobs
    jobs = [{'job_id': 'one'}, {'job_id': 'two'}]
    assert untouched_jobs(jobs, {'one'}) == [jobs[1]]
    with pytest.raises(CampaignFatal): untouched_jobs(jobs, {'unknown'})


def test_19_native_error_provenance_not_a_wrapper_waiver():
    import ast
    from tools.full_rq1_nine_subject_v2.failure import native_delimiter_failure
    from string_isonoise.grammar2fix.baseline_worker import instrument_source
    original = ROOT.parent / 'grammar2fix/QuixBugs_GE.py'
    root = Path(load(B / 'REGRESSION_MANIFEST_PENDING.json')['output_root']) / 'synthetic-failure-fixture'
    root.mkdir(exist_ok=False); working = root / 'QuixBugs_GE.py'
    working.write_text(instrument_source(original.read_text()))
    node = next(n for n in ast.walk(ast.parse(working.read_text())) if isinstance(n, ast.Delete) and
                any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and
                    t.value.id == 'fmin_freq_list' for t in n.targets))
    settings = {'source': {'benchmark_family': 'QuixBugs', 'domain': domain(2)},
                'working_copy': str(root), 'upstream_sha256': {'QuixBugs_GE.py': sha(original)}}
    failure = {'error_type': 'KeyError', 'native_key': '_', 'source_outcome': None,
               'backend_error_type': None, 'failed_working_source_sha256': sha(working),
               'failure_frames': [{'filename': str(working), 'lineno': node.lineno, 'name': '<module>'}]}
    assert native_delimiter_failure(failure, settings, ROOT.parent / 'grammar2fix')
    bad = copy.deepcopy(failure); bad['failure_frames'][0]['filename'] = 'wrapper.py'
    assert not native_delimiter_failure(bad, settings, ROOT.parent / 'grammar2fix')
    bad = copy.deepcopy(failure); bad['source_outcome'] = 'INVALID_INPUT'
    assert not native_delimiter_failure(bad, settings, ROOT.parent / 'grammar2fix')


def test_20_all_route_bounds_and_arity_fallback():
    from tools.full_rq1_nine_subject_v2.routes import inspect_all
    report = inspect_all()
    assert len(report['rows']) == 9
    assert sum(r['status'] == 'UNRESOLVED' for r in report['rows']) == 7
    assert all(r['validation_inside_conservative_envelope'] == 64 for r in report['rows'])
    for r in report['rows']:
        assert r['support_certified'] is False and r['separation_proven'] is False
    def decode(text):
        parts = text.split('_')
        if len(parts) == 1: parts.append('')
        return parts
    assert decode('ab') == ['ab', ''] and decode('a_b') == ['a', 'b']
