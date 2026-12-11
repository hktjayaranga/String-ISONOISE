"""Bounded full clean/noisy Grammar2Fix integration, confined to V8 or /tmp."""
import json
import os
from pathlib import Path
from random import Random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from tools.expanded_v7.common import create_json, finite_positive, read, sha
from tools.expanded_v7.packaging import verify_mirror
from .audit_run import ROOT, OUT


def export(receipt, destination, *, seed, noise_seed, online_rate, timeout, oracle_timeout):
    from string_isonoise.grammar2fix.dfa_adapter import upstream_root, verify_upstream
    verify_mirror(receipt)
    if not 0 <= online_rate <= 1 or type(seed) is not int or type(noise_seed) is not int:
        raise ValueError('Explicit integer seeds and rate in [0,1] required')
    timeout, oracle_timeout = map(finite_positive, (timeout, oracle_timeout))
    destination = Path(destination).resolve()
    if not destination.is_relative_to(OUT) and not destination.is_relative_to(Path('/tmp')):
        raise ValueError('Disposable integration destination required')
    destination.mkdir(parents=True, exist_ok=False)
    upstream = upstream_root()
    verify_upstream(upstream)
    with tempfile.TemporaryDirectory(prefix='v8-full-learning-') as tmp:
        work = Path(tmp)/'grammar2fix'
        shutil.copytree(upstream, work, ignore=shutil.ignore_patterns('.git', '__pycache__', 'results'))
        settings = dict(subject=receipt['subject_identifier'], benchmark_type='QuixBugs', benchmark=receipt['mirror_root'],
            output=str(destination), seed=seed, run_id='v8-disposable-full-grammar', timeout=timeout,
            oracle_timeout=oracle_timeout, f=receipt['protected_seed'], online_rate=online_rate,
            noise_seed=noise_seed, allowed_characters=None, working_copy=str(work),
            held_out_inputs=receipt['validation_inputs'])
        request = Path(tmp)/'request.json'
        create_json(request, settings)
        create_json(destination/'request.json', {k:v for k,v in settings.items() if k!='working_copy'})
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED=str(seed))
        env['PYTHONPATH'] = str(ROOT/'src')+os.pathsep+str(ROOT)+os.pathsep+env.get('PYTHONPATH','')
        started = time.monotonic()
        with (destination/'worker.log').open('wb') as stream:
            child = subprocess.Popen([sys.executable,'-m','tools.expanded_v8.full_worker',str(request)],
                                     env=env, stdout=stream, stderr=stream, start_new_session=True)
            try:
                child.wait(timeout=timeout)
                status = 'COMPLETED' if child.returncode == 0 else 'WORKER_FAILED'
            except subprocess.TimeoutExpired:
                status = 'TIMEOUT'
            finally:
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                child.wait()
        if (destination/'blocked_validation_query.json').is_file():
            status = 'BLOCKED_VALIDATION_COLLISION'
        report = dict(status=status, scope='DISPOSABLE_NONFINAL_FULL_GRAMMAR', returncode=child.returncode,
            elapsed_seconds=time.monotonic()-started, timeout_seconds=timeout,
            oracle_timeout_seconds=oracle_timeout, metrics=None if status!='COMPLETED' else 'INDEPENDENT_EVALUATION_REQUIRED')
        create_json(destination/'execution_receipt.json', report)
        return report


def audit(directory, receipt):
    from string_isonoise.io import read_jsonl, read_labels
    from string_isonoise.models import Label
    directory = Path(directory)
    execution = read(directory/'execution_receipt.json')
    if execution['status'] != 'COMPLETED':
        return dict(status=execution['status'], metrics=None, complete_grammar_available=False)
    metadata, manifest, graph = [read(directory/name) for name in ('context.json','manifest.json','complete_oracle.json')]
    events = read_jsonl(directory/'online_noise.jsonl')
    physical = read_jsonl(directory/'actual_oracle_calls.jsonl')
    trusted = tuple(receipt['protected_seed'])
    T = read_labels(directory/'evidence.jsonl')
    assert tuple(metadata['f']) == trusted and T[trusted] is Label.FAIL
    assert graph['oracle_kind'] == 'OG_complete_Grammar2Fix' and graph['parsers']
    assert not set(T) & {tuple(x) for x in receipt['validation_inputs']}
    rng, saved, truth = Random(manifest['noise_seed']), {trusted:'Fail'}, {}
    pair_values = {}
    for call in physical:
        if call['event']=='RETURNED' and call['phase']=='learning':
            pair_values.setdefault(tuple(call['input']), {})[call['role']] = call['value']
    for event in events:
        x = tuple(event['input'])
        novel = x not in saved
        corrupt = novel and x != trusted and manifest['online_rate'] > 0 and rng.random() < manifest['online_rate']
        truth.setdefault(x,event['true_label'])
        if x in pair_values and set(pair_values[x])=={'buggy','golden'}:
            expected_truth = 'Pass' if pair_values[x]['buggy']==pair_values[x]['golden'] else 'Fail'
            assert event['true_label']==expected_truth
        expected = saved.get(x, ('Fail' if event['true_label']=='Pass' else 'Pass') if corrupt else event['true_label'])
        assert event['injected_now'] == corrupt and event['recorded_label']==expected
        assert event['returned_mistake'] == (expected != event['true_label'])
        saved[x] = expected
    learning = [x for x in physical if x['event']=='RETURNED' and x['phase']=='learning']
    buggy = [x for x in learning if x['role']=='buggy']
    golden = [x for x in learning if x['role']=='golden']
    # QuixBugs_GE.py additionally executes the buggy program at grammar-extension line 268.
    # These probes are program executions, not extra ask_human label requests.
    assert len(golden)==manifest['new_learning_queries'], 'Golden executions and uncached label requests differ'
    assert len(buggy)>=len(golden), 'A label request lacks its buggy execution'
    assert len(events)==manifest['learning_calls']
    assert sum(e['injected_now'] for e in events)==manifest['injected_mistakes']
    assert all(not e['injected_now'] for e in events if tuple(e['input'])==trusted)
    return dict(status='PASS', complete_grammar_available=True, grammar_sha256=sha(directory/'complete_oracle.json'),
        evidence_sha256=sha(directory/'evidence.jsonl'), online_events_sha256=sha(directory/'online_noise.jsonl'),
        logical_learning_calls=len(events), actual_learning_label_queries=len(golden),
        actual_learning_program_executions=len(learning), cache_hits=len(events)-len(golden),
        auxiliary_buggy_only_program_probes=len(buggy)-len(golden),
        logical_cache_hits=len(events)-len(golden),
        protected_seed_learning_rechecks=sum(tuple(x['input'])==trusted for x in golden),
        unique_nonseed_learning_inputs=manifest['eligible_unique_inputs'],
        pre_scan_program_executions=sum(x['event']=='RETURNED' and x['phase']=='pre_scan' for x in physical),
        injected_mistakes=manifest['injected_mistakes'], eligible_unique_inputs=manifest['eligible_unique_inputs'],
        protected_failing_seed_unchanged=True, zero_validation_overlap=True,
        seeded_online_noise_replay_matches=True)
