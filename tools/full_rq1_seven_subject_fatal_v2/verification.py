"""Independent raw reconstruction; no label, learner or source execution."""
import argparse
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, bound, sha, require, new_json, inventory
from tools.full_rq1_stage_c3_v1.verification import verify_event_log, verify_noise, verify_query_accounting
from tools.full_rq1_stage_c3_v1.contract import input_identity
from .admission import SEAL, B, future_jobs, worker_gate
from tools.full_rq1_seven_subject_fatal_v1.fingerprint import CATEGORY, SUBJECT, NATIVE_SHA, GE_SHA, source_proof, validate_core


def capture_bindings(settings_path, overlay_path):
    settings = load(settings_path); i = load(B/'INPUT_BINDINGS.json')
    work, out = Path(settings['working_copy']), Path(settings['output'])
    files = {'settings': Path(settings_path), 'overlay': Path(overlay_path),
             'worker_terminal': out/'worker_terminal.json', 'events': out/'query_events.jsonl',
             'native': Path(i['bindings']['native_characterfuzz']['path']),
             'working_native': work/'Utils/CharacterFuzz.py',
             'original_GE': Path(i['bindings']['native_GE']['path']),
             'working_GE': work/'QuixBugs_GE.py',
             'base_worker': ROOT/'tools/full_rq1_seven_subject_v1/replay_worker.py',
             'capture_worker': Path(__file__).with_name('worker.py')}
    return {name: {'path': str(path.resolve()), 'sha256': sha(path)} for name, path in files.items()}


def candidate(terminal):
    return terminal.get('error_type') == 'ZeroDivisionError'


def verify_capture(run, job, subject, m, *, require_host=True):
    from tools.full_rq1_campaign_v3.verification import raw_pairs
    from tools.full_rq1_seven_subject_v1.admission import verify_replay_worker
    from tools.full_rq1_nine_subject_v3.certificates import contains
    from tools.full_rq1_campaign_v3.manifest import job_id
    from tools.full_rq1_seven_subject_fatal_v1.fingerprint import process_and_terminal
    run = Path(run); settings_path = run/'worker_settings.json'; settings = load(settings_path)
    expected_run = Path(m['output_root'])/'runs'/job['job_id']
    require(run == expected_run and run.resolve() == run and job in future_jobs() and
            subject['canonical_identity'] == SUBJECT, 'Consumed or escaped failure attempt')
    worker_gate(settings_path, SEAL, inflight=False)
    verify_replay_worker(settings)
    truth = load(Path(m['output_root'])/'runs'/job_id(SUBJECT, 0, 'PREFLIGHT')/'preflight_truth.json')
    require(settings['seed'] == job['seed'] and settings['rate'] == job['rate'] and
            settings['noise_seed'] == job['noise_seed'] and settings['f'] == truth['protected_by_seed'][str(job['seed'])],
            'Failure seed/noise/protected input changed')
    out = run/'worker_output'; terminal = load(out/'worker_terminal.json')
    process = load(run/'worker_process_receipt.json')
    require(process['argv'] == [m['python_path'], '-m', 'tools.full_rq1_seven_subject_fatal_v2.worker',
                               str(settings_path), '--overlay', str(SEAL)] and
            process['wall_limit_seconds'] == 900 and
            process['cgroup_path'] == m['host_binding']['leaf_cgroups']['worker'], 'Worker dispatch/resource mismatch')
    for key in ('stderr', 'stdout'):
        path = Path(process[key+'_path'])
        require(path == run/'worker_process'/(key+'.bin') and sha(path) == process[key+'_sha256'], 'Raw process stream changed')
    process_and_terminal(terminal, process, Path(process['stderr_path']).read_text())
    require(not (out/'first_failed_query.json').exists() and
            not any((out/name).exists() for name in ('complete_oracle.json', 'oracle_replay_training.json')) and
            not (run/'held_out_evaluation').exists(), 'Undefined query or oracle export after native failure')
    bindings = capture_bindings(settings_path, SEAL)
    source_proof(bindings['native']['path'])
    require(bindings['working_native']['sha256'] == NATIVE_SHA and
            bindings['working_GE']['sha256'] == GE_SHA and
            terminal['failed_working_source_sha256'] == GE_SHA and terminal['stage'] == 'grammar_extension',
            'Pinned working source or restored stage mismatch')
    from string_isonoise.grammar2fix.baseline_worker import instrument_source
    require(Path(bindings['original_GE']['path']).read_bytes() and
            Path(bindings['working_GE']['path']).read_text() == instrument_source(Path(bindings['original_GE']['path']).read_text()),
            'Native GE instrumentation changed')
    frames = [
        {'filename': str(ROOT/'tools/full_rq1_seven_subject_v1/replay_worker.py'), 'lineno': 160, 'name': 'run'},
        {'filename': str(run/'working_copy/QuixBugs_GE.py'), 'lineno': 233, 'name': '<module>'},
        {'filename': str(ROOT/'tools/full_rq1_seven_subject_v1/replay_worker.py'), 'lineno': 138, 'name': 'wrapped'},
        {'filename': str(run/'working_copy/Utils/CharacterFuzz.py'), 'lineno': 158, 'name': 'get_character_class'}]
    require(terminal['failure_frames'] == frames, 'Worker terminal traceback route mismatch')
    classification = validate_core(load(out/'native_failure_capture.json'),
        {'job_id': job['job_id'], 'allowed_job_ids': [j['job_id'] for j in future_jobs()],
         'bindings': bindings, 'frames': frames})
    log = verify_event_log(out/'query_events.jsonl', set(settings['split']['validation_input_sha256']))
    require(not any(x['event'] == 'BLOCKED_VALIDATION_COLLISION' for x in log['rows']), 'Held-out collision')
    cert = load(bound(m['certificate']))['subjects'][SUBJECT]
    require(all(contains(x['input'], cert) for x in log['rows'] if x['event'] == 'QUERY_INPUT'), 'Support certificate contradiction')
    raw, physical = raw_pairs(run/'source', subject, settings['call_resources'])
    hashes = {sha(p) for p in (run/'source/calls').glob('*/pair_result.json')}
    require(all(x.get('evidence_sha256') in hashes for x in log['rows'] if x['event'] == 'ROLE_REQUEST_FINISHED'), 'Unbound source event')
    for x in log['rows']:
        if x['event'] == 'LOGICAL_HUMAN_QUERY':
            require(raw.get(x['input_sha256']) == 'DEFINED_'+x['true_label'].upper(), 'False source-agreement truth')
    require(any(x['event'] == 'LOGICAL_HUMAN_QUERY' and x['input_sha256'] == input_identity(('', '')) and
                x['stage'] == 'delta_debugging' and x['recorded_label'] == 'Fail' and x['true_label'] == 'Pass'
                for x in log['rows']), 'Delimiter-only minimization lacks defined noisy query evidence')
    noise = verify_noise(log['rows'], protected_id=settings['split']['protected_input_sha256'],
                         rate=job['rate'], noise_seed=job['noise_seed'] or 0)
    accounting = verify_query_accounting(log['rows'])
    require(accounting['invalid_or_blocked'] == 0 and accounting['physical_executions'] == physical,
            'Undefined, unfinished or unaccounted execution')
    if require_host:
        from tools.full_rq1_campaign_v3.host import verify_snapshot
        policy = load(bound(m['resource_policy'])); host = load(run/'host_receipt.json')
        for when in ('before', 'after'):
            verify_snapshot(host[when], m['host_binding'], policy)
            for counters in host[when].get('resource_counters', {}).values():
                events = dict(line.split() for line in counters.get('memory.events', '').splitlines())
                require(not any(int(events.get(k, 0)) for k in ('oom', 'oom_kill', 'oom_group_kill')), 'OOM prevents native classification')
                pids = dict(line.split() for line in counters.get('pids.events', '').splitlines())
                require(not int(pids.get('max', 0)), 'PID resource stop prevents native classification')
    return dict(classification, proof_status='NATIVE_ZERO_ITERATION_INDEPENDENTLY_RECONSTRUCTED',
                host_verified=require_host, noise=noise,
                queries={'role_requests_started': accounting['role_requests'],
                         'role_requests_finished': accounting['role_requests'],
                         'logical_human_queries': accounting['logical_human_queries'], 'invalid_or_blocked': 0},
                bindings=bindings, capture_sha256=sha(out/'native_failure_capture.json'),
                worker_process_sha256=sha(run/'worker_process_receipt.json'),
                stderr_sha256=process['stderr_sha256'],
                host_receipt_sha256=sha(run/'host_receipt.json') if require_host else None)


def verify_local_failure(run, job, s, m):
    from tools.full_rq1_seven_subject_v1.verification import verify_local_failure as original
    path = Path(run)/'worker_output/worker_terminal.json'
    terminal = load(path) if path.exists() else {}
    if not candidate(terminal):
        worker_gate(Path(run)/'worker_settings.json', SEAL, inflight=False)
        return original(run, job, s, m)
    return verify_capture(run, job, s, m, require_host=False)


def finalized_proof(run, job, s, m, *, write=False):
    result = verify_capture(run, job, s, m, require_host=True)
    path = Path(run)/'native_failure_classification.json'
    if write:
        worker_gate(Path(run)/'worker_settings.json', SEAL, inflight=True)
        new_json(path, result)
    else:
        require(load(path) == result, 'Native classification proof changed')
    return result


def verify_job(manifest_path, jid):
    from tools.full_rq1_seven_subject_v1.verification import verify_job as original
    if jid in {j['job_id'] for j in future_jobs()}:
        m = load(manifest_path)
        worker_gate(Path(m['output_root'])/'runs'/jid/'worker_settings.json', SEAL, inflight=False)
    return original(manifest_path, jid)


def reconcile(manifest_path):
    """Read-only merged verifier: historical terminal statuses are never replaced."""
    from tools.full_rq1_seven_subject_v1.admission import verify_replay_manifest
    from tools.full_rq1_campaign_v3.ledger import audit_ledger
    from tools.full_rq1_seven_subject_v1.analysis import completion
    from tools.full_rq1_nine_subject_v1.analysis import analyse
    from tools.full_rq1_seven_subject_v1.verification import verify_local_failure as historical_failure
    m = load(manifest_path); verify_replay_manifest(m); root = Path(m['output_root']); ledger = audit_ledger(m, root)
    terms, counts, datasets = {}, {}, {}
    for s in m['subjects']:
        sid = s['canonical_identity']; data = load(bound(s['validation']))['validation']
        counts[sid] = {k: sum(r['label'] == k for r in data) for k in ('PASS', 'FAIL')}; datasets[sid] = s['validation']['sha256']
    for j in m['plan']['learning']:
        jid = j['job_id']
        if jid not in ledger['started']: continue
        require(jid in ledger['terminal'], 'Stranded identity requires explicit handling')
        run = root/'runs'/jid; t = load(run/'terminal.json'); s = next(s for s in m['subjects'] if s['canonical_identity'] == j['subject'])
        if j in future_jobs(): worker_gate(run/'worker_settings.json', SEAL, inflight=False)
        if t['status'] == 'VERIFIED':
            v = verify_job(manifest_path, jid)
            require(all(v[k] == t[k] for k in ('metrics', 'noise', 'queries')), 'Scientific reconstruction changed')
        elif t.get('failure_category') == CATEGORY:
            require(j in future_jobs(), 'Historical native error was reclassified')
            v = finalized_proof(run, j, s, m)
            require(t['metrics'] is None and t['failure_verification'] == v and
                    t['noise'] == v['noise'] and t['queries'] == v['queries'], 'Native failure terminal mismatch')
        elif t['status'] not in {'CAMPAIGN_FATAL', 'INTERRUPTED_INCOMPLETE', 'INTERRUPTED_UNVERIFIED'}:
            historical_failure(run, j, s, m)
        terms[jid] = t
    result = analyse(m['plan']['learning'], terms, counts, datasets)
    prospective_ids = {j['job_id'] for j in future_jobs()}
    from collections import Counter
    boundary = {'checkpoint_sha256': load(B/'INPUT_BINDINGS.json')['bindings']['checkpoint']['sha256'],
                'original_as_recorded_counts': dict(Counter(t['status'] for jid, t in terms.items() if jid not in prospective_ids)),
                'post_amendment_counts': dict(Counter(t['status'] for jid, t in terms.items() if jid in prospective_ids)),
                'post_amendment_failure_categories': dict(Counter(t.get('failure_category', t['status']) for jid, t in terms.items()
                                                                 if jid in prospective_ids and t['status'] != 'VERIFIED')),
                'historical_fatal_native_origin_annotation': 'rq1-86fa76a1da649c883a430f83 remains CAMPAIGN_FATAL; native CharacterFuzz ZeroDivisionError',
                'not_a_learner_improvement': True, 'historical_reclassification': False}
    return dict(result, status='SEVEN_CLASSIFIER_CONTINUATION_EVIDENCE_RECONCILED',
                completion=completion(m['plan']['learning'], terms), checkpoint_sha256=ledger['checkpoint_sha256'],
                historical_reclassification=False, historical_reuse=False, ivp_pooled=False,
                classification_boundary=boundary, structural_missing_old_cells=8, all_original_consumed_outcomes=12,
                limitations=['Post-PILOT native-error classification boundary', 'Conditional quality is survivor-selected'])


def main():
    p = argparse.ArgumentParser(); p.add_argument('--manifest', required=True); p.add_argument('--job-id', required=True)
    a = p.parse_args(); m = load(a.manifest)
    require(a.job_id in {j['job_id'] for j in future_jobs()}, 'Cannot write verification into a historical attempt')
    worker_gate(Path(m['output_root'])/'runs'/a.job_id/'worker_settings.json', SEAL, inflight=True)
    new_json(Path(m['output_root'])/'runs'/a.job_id/'independent_verification.json', verify_job(a.manifest, a.job_id))


if __name__ == '__main__':
    main()
