"""Sixteen frozen fixture-only cases. No learner, source, compiler or evaluator calls.

Frame locals below are SYNTHETIC proof fixtures, not a historical capture receipt.
These functions are prepared for a separately authorized execution, not run at seal time.
"""
import copy
import json
import random
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3.common import CampaignFatal, load, sha
from tools.full_rq1_seven_subject_fatal_v1 import fingerprint as f
from tools.full_rq1_seven_subject_fatal_v1.admission import B


def _fixture():
    i = load(B/'INPUT_BINDINGS.json'); bindings = i['bindings']
    terminal = load(bindings['fatal:worker_output/worker_terminal.json']['path'])
    future = load(i['future_scope']['path'])['jobs'][0]['job_id']
    capture = {'schema': f.SCHEMA, 'job_id': future, 'subject': f.SUBJECT,
        'bindings': {'SYNTHETIC_FIXTURE': True, 'native': bindings['native_characterfuzz'],
                     'working_GE': bindings['working_GE']},
        'frames': terminal['failure_frames'], 'state': copy.deepcopy(f.STATE),
        'caller_fmin': '_', 'reported_stage': 'grammar_extension',
        'derived_stage': 'character_class_finding'}
    expected = {'job_id': future, 'allowed_job_ids': [future],
                'bindings': copy.deepcopy(capture['bindings']), 'frames': copy.deepcopy(capture['frames'])}
    return capture, expected, i


def test_exact_future_capture():
    capture, expected, i = _fixture()
    f.source_proof(i['bindings']['native_characterfuzz']['path'])
    result = f.validate_core(capture, expected)
    assert result == {'failure_category': f.CATEGORY, 'native_error_type': 'ZeroDivisionError',
                      'metrics': None, 'source_outcome': None, 'status': 'FAILED_LEARNING'}


def test_other_zero_division():
    capture, expected, _ = _fixture()
    capture['frames'][-1]['lineno'] = 157
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)


def test_native_file_hash_change(monkeypatch):
    _, _, i = _fixture()
    monkeypatch.setattr(f, 'sha', lambda _: '0'*64)
    with pytest.raises(CampaignFatal): f.source_proof(i['bindings']['native_characterfuzz']['path'])


def test_GE_or_wrapper_hash_change():
    capture, expected, _ = _fixture()
    capture['bindings']['working_GE']['sha256'] = '0'*64
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)


def test_secondary_characterfuzz_route():
    capture, expected, _ = _fixture()
    capture['frames'][1]['lineno'] = 336
    expected['frames'] = copy.deepcopy(capture['frames'])
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)


def test_stage_disagreement():
    capture, expected, _ = _fixture()
    capture['reported_stage'] = 'character_class_finding'
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)


def test_missing_or_nonzero_iteration_state():
    capture, expected, _ = _fixture()
    capture['state']['completed_iterations'] = 1
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)
    del capture['state']['completed_iterations']
    with pytest.raises((CampaignFatal, KeyError)): f.validate_core(capture, expected)


def test_undefined_or_unfinished_query():
    from tools.full_rq1_stage_c3_v1.verification import verify_query_accounting
    _, _, i = _fixture(); b = i['bindings']
    terminal = load(b['fatal:worker_output/worker_terminal.json']['path'])
    process = load(b['fatal:worker_process_receipt.json']['path'])
    terminal['source_outcome'] = 'INVALID_INPUT'
    with pytest.raises(CampaignFatal): f.process_and_terminal(terminal, process, '')
    with pytest.raises(Exception):
        verify_query_accounting([{'event': 'ROLE_REQUEST_STARTED', 'input_sha256': 'SYNTHETIC', 'role': 'buggy'}])


def test_raw_truth_noise_or_chain_tamper():
    from tools.full_rq1_stage_c3_v1.verification import verify_noise
    _, _, i = _fixture(); settings = load(i['bindings']['fatal:worker_settings.json']['path'])
    rows = [json.loads(x) for x in Path(i['bindings']['fatal:worker_output/query_events.jsonl']['path']).read_text().splitlines()]
    first = next(r for r in rows if r['event'] == 'LOGICAL_HUMAN_QUERY')
    first['recorded_label'] = 'Pass' if first['recorded_label'] == 'Fail' else 'Fail'
    with pytest.raises(Exception):
        verify_noise(rows, protected_id=settings['split']['protected_input_sha256'], rate=settings['rate'], noise_seed=settings['noise_seed'])


def test_collision_or_certificate_contradiction():
    from tools.full_rq1_stage_c3_v1.verification import verify_event_log
    _, _, i = _fixture(); p = Path(i['bindings']['fatal:worker_output/query_events.jsonl']['path'])
    identity = next(json.loads(x)['input_sha256'] for x in p.read_text().splitlines() if json.loads(x)['event'] == 'QUERY_INPUT')
    with pytest.raises(Exception): verify_event_log(p, {identity})


def test_resource_or_cleanup_failure():
    _, _, i = _fixture(); b = i['bindings']
    terminal = load(b['fatal:worker_output/worker_terminal.json']['path']); process = load(b['fatal:worker_process_receipt.json']['path'])
    process.update(timed_out=True, resource_stop='TIMEOUT')
    with pytest.raises(CampaignFatal): f.process_and_terminal(terminal, process, '')


def test_consumed_or_out_of_scope_identity(monkeypatch):
    capture, expected, i = _fixture()
    capture['job_id'] = 'rq1-86fa76a1da649c883a430f83'
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)
    assert load(i['bindings']['fatal:terminal.json']['path'])['status'] == 'CAMPAIGN_FATAL'
    assert load(i['bindings']['timeout:terminal.json']['path'])['status'] == 'FAILED_VERIFICATION'
    import sys
    from tools.full_rq1_seven_subject_fatal_v1 import verification as v
    monkeypatch.setattr(sys, 'argv', ['fixture-only', '--manifest', 'SYNTHETIC',
                                    '--job-id', 'rq1-4ee2986fee9d0d13033cd3d4'])
    monkeypatch.setattr(v, 'load', lambda _: {'output_root': 'SYNTHETIC_NO_WRITES'})
    monkeypatch.setattr(v, 'future_jobs', lambda: [{'job_id': expected['job_id']}])
    monkeypatch.setattr(v, 'new_json', lambda *args: pytest.fail('Historical evidence write attempted'))
    with pytest.raises(CampaignFatal): v.main()


def test_sidecar_bindings_tamper():
    capture, expected, _ = _fixture()
    capture['bindings']['settings_sha256'] = '0'*64
    with pytest.raises(CampaignFatal): f.validate_core(capture, expected)


def test_unknown_wrapper_exception():
    from tools.full_rq1_seven_subject_fatal_v1.executor import shared_worker_failure
    with pytest.raises(CampaignFatal): shared_worker_failure({'error_type': 'TypeError'})


def test_existing_local_failure_routes(monkeypatch):
    from tools.full_rq1_seven_subject_fatal_v1 import verification as v
    from tools.full_rq1_seven_subject_v1 import verification as old
    calls = []
    monkeypatch.setattr(old, 'verify_local_failure', lambda *args: calls.append(args) or {'original_validator': True})
    monkeypatch.setattr(v, 'worker_gate', lambda *args, **kwargs: None)
    # Use an existing read-only fixture path; only classification input is synthetic.
    _, _, i = _fixture(); run = Path(i['bindings']['fatal:terminal.json']['path']).parent
    for terminal in ({'error_type': 'UnlabelledExecution', 'source_outcome': 'INVALID_INPUT'},
                     {'error_type': 'KeyError', 'native_key': '_'}):
        monkeypatch.setattr(v, 'load', lambda _, value=terminal: value)
        assert v.verify_local_failure(run, {}, {}, {}) == {'original_validator': True}
    assert len(calls) == 2


def test_success_and_historical_preservation(monkeypatch):
    from tools.full_rq1_seven_subject_fatal_v1.executor import RealExecutor
    from tools.full_rq1_seven_subject_fatal_v1 import verification as v
    _, _, i = _fixture()
    before = {p: sha(p) for p in i['preservation_fingerprints']}
    result = {'status': 'VERIFIED', 'metrics': {'SYNTHETIC': True}, 'noise': {}, 'queries': {}}
    obj = RealExecutor({'subjects': []}, {}, '.')
    monkeypatch.setattr(obj, '_execute', lambda *args: result)
    monkeypatch.setattr(v, 'finalized_proof', lambda *args, **kwargs: pytest.fail('Success reached failure capture'))
    rng = random.getstate()
    assert obj({}, '.') is result and random.getstate() == rng
    assert all(sha(p) == h for p, h in before.items())
