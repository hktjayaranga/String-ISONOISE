"""Independent replay of raw source/host evidence. Never executes a source or test."""
from pathlib import Path
import xml.etree.ElementTree as ET
from tools.full_rq1_campaign_v3.common import load, sha, inventory, require, ROOT
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_validation_v4.verifier import _role_record, _semantic_from_raw
from tools.full_rq1_validation_v4.execution import _process_state
from tools.full_rq1_stage_c3_v1.contract import input_identity
from .gate import paths, authorize
from .replay import replay_plan


def base(kind):
    m, a, p = authorize(kind, post_execution=True)
    root = Path(m['output_root']); mp, ap = paths(kind)
    require(root.is_dir() and root.resolve() == root and not root.is_symlink(), 'Evidence namespace invalid')
    require(load(root / 'file_inventory.json') == inventory(root), 'Raw file inventory changed')
    require(sum(v.stat().st_size for v in root.rglob('*') if v.is_file()) <= p['maximum_run_evidence_bytes'],
            'Evidence size ceiling exceeded')
    require(sha(root / 'manifest.json') == sha(mp) and sha(root / 'authorization.json') == sha(ap),
            'Executed approval/manifest snapshots changed')
    request = load(root / 'request.json')
    require(request == {'manifest_sha256': sha(mp), 'authorization_sha256': sha(ap),
                        'kind': kind, 'attempt_id': m['attempt_id']}, 'Execution request mismatch')
    h = load(root / 'host_receipt.json')
    require(h['cleanup_verified'] is True, 'Containment/cleanup could not be established')
    for s in (h['before'], h['after']): host.verify_snapshot(s, m['host_binding'], p)
    require(h['before']['controller_pid'] == h['after']['controller_pid'], 'Controller changed')
    r = load(root / 'host_readiness.json')
    require(r['status'] == 'HOST_READY_ONLY' and r['snapshot'] == h['before'] and
            r['workloads_executed'] == 0, 'Fresh same-service readiness mismatch')
    return m, p, root, load(root / 'terminal.json')


def stream_record(rec, root):
    _role_record(rec, root)
    return _process_state(rec)


def verify_synthetic():
    m, p, root, terminal = base('SYNTHETIC')
    require(not (root / 'terminal_finalize_failure.json').exists(), 'Final inventory failed closed')
    from .pytest_artifacts import verify_current_link_cleanup
    artifact = verify_current_link_cleanup(root / 'pytest-temp', m['pytest_current_links'],
                                           m['host_binding']['service_uid'])
    empty = load(root / 'pytest_artifact_cleanup_host.json')
    host.verify_snapshot(empty, m['host_binding'], p)
    require(empty['controller_pid'] == load(root / 'host_receipt.json')['before']['controller_pid'],
            'Artifact cleanup was not in the same empty private service')
    rec = load(root / 'pytest_process.json')
    require(terminal['error'] is None and rec['argv'] == m['command'] and
            stream_record(rec, root) is None and
            rec['cgroup_path'] == m['host_binding']['leaf_cgroups']['worker'] and
            rec['wall_limit_seconds'] == p['run_wall_seconds'], 'Synthetic process failed or not contained')
    versions = load(root / 'versions.json')
    require(versions['test_file_sha256'] == sha(m['test_file']) and versions['pytest'] and
            versions['python_executable_resolved'] == m['python_resolved_path'] and
            versions['thread_environment'] == p['thread_environment'], 'Test interpreter/file/thread identity changed')
    cases = ET.parse(root / 'junit.xml').findall('.//testcase')
    names = [c.attrib['name'] for c in cases]
    require(len(names) == 30 and len(set(names)) == 30 and set(names) == set(m['test_cases']) and
            all(not any(c.find(tag) is not None for tag in ('failure', 'error', 'skipped')) for c in cases),
            'Thirty exact cases, without failure/error/skip, required')
    return {'status': 'FROZEN_256_SYNTHETIC_CASES_RECONCILED', 'passed': 30, 'failed': 0,
            'errored': 0, 'skipped': 0, 'manifest_sha256': sha(paths('SYNTHETIC')[0]),
            'authorization_sha256': sha(paths('SYNTHETIC')[1]),
            'inventory_sha256': sha(root / 'file_inventory.json'),
            'pytest_artifacts': artifact,
            'source_eligibility_or_collection_approved': False}


def reconstruct_pair(event, m, p, source, index):
    raw, row = event['execution'], event['proposal']
    key = input_identity(row['input'])
    require(raw['input'] == row['input'] and raw['input_sha256'] == row['input_sha256'] == key and
            raw['canonical_identity'] == m['subject']['canonical_identity'], 'Wrong source/query identity')
    saved = source / 'calls' / f'{index:03d}' / 'pair_result.json'
    require(load(saved) == {k: v for k, v in raw.items() if k != 'evidence_sha256'} and
            raw['evidence_sha256'] == sha(saved), 'Pair/event evidence changed')
    roles = list(raw['records'])
    require(set(roles) in ({'buggy'}, {'buggy', 'golden'}), 'Unexpected/missing source roles')
    require(raw['physical_execution_count'] == len(roles), 'Physical source-call count differs')
    for role, rec in raw['records'].items():
        expected_result = str(source / 'calls' / f'{index:03d}' / (role + '-result.json'))
        require(rec['argv'] == [m['subject']['python_execution']['interpreter_path'], '-I',
                str(ROOT / 'tools/full_rq1_validation_v4/python_worker.py'), str(source / (role + '.py')),
                'is_valid_parenthesization', str(source / 'calls' / f'{index:03d}' / 'args.json'), expected_result] and
                ('result_path' not in rec or rec['result_path'] == expected_result) and
                rec['cgroup_path'] == m['host_binding']['leaf_cgroups']['call'] and
                0 < rec['wall_limit_seconds'] <= p['source_call_wall_seconds'], 'Source command/resource mismatch')
        stream_record(rec, source)
    require(raw['args_path'] == str(source / 'calls' / f'{index:03d}' / 'args.json') and
            sha(raw['args_path']) == raw['args_sha256'] and
            load_list(raw['args_path']) == row['input'], 'Raw input arguments changed')
    # Reconstruct every undefined prefix instead of manufacturing labels or ignoring it.
    undefined = None
    for role in ('buggy', 'golden'):
        if role not in raw['records']: break
        rec = raw['records'][role]
        state = _process_state(rec)
        if state is not None:
            undefined = state; break
        require('result_path' in rec, 'Normal exit without typed result is infrastructure failure')
        data = load(rec['result_path'])
        if data.get('status') != 'RETURNED' or data.get('type') != 'bool' or type(data.get('value')) is not bool:
            undefined = 'CRASH' if data.get('status') == 'EXCEPTION' else 'INCONCLUSIVE'; break
    if undefined is not None:
        require(raw['outcome'] == undefined and raw.get('values') is None, 'Undefined call became a semantic label')
        return None
    require(set(roles) == {'buggy', 'golden'}, 'Missing trusted reference result')
    truth = _semantic_from_raw({'input': row['input'], 'execution': raw}, m['subject'], source)
    require(raw['outcome'] == truth, 'Saved semantic agreement differs from raw Booleans')
    for role in roles:
        data = load(raw['records'][role]['result_path'])
        require(raw['values'][role] == {'type': 'bool', 'value': data['value']}, 'Saved typed value differs')
    return truth.removeprefix('DEFINED_')


def load_list(path):
    import json
    return json.loads(Path(path).read_text())


def verify_collection():
    m, p, root, terminal = base('COLLECTION')
    if not (root / 'proposal_plan.json').exists():
        require(terminal['result']['status'] == 'INCOMPLETE' and terminal['error'] is not None and
                not (root / 'source').exists(), 'Missing plan or unexplained source execution')
        return {'status': 'INCOMPLETE_COLLECTION_RECONCILED', 'reason': terminal['error'], 'acceptance': False}
    plan = replay_plan(m)
    require(load(root / 'proposal_plan.json') == plan, 'Independent SHA256 proposal/order replay mismatch')
    frozen = load(root / 'plan_frozen.json')
    require(frozen['plan_sha256'] == sha(root / 'proposal_plan.json') and frozen['planned'] == 256 and
            frozen['source_calls_started'] == 0 and type(frozen['monotonic_seconds']) in (int, float),
            'Full pre-label plan commitment missing/changed')
    source = root / 'source'
    for role in ('buggy', 'golden'):
        require(sha(source / (role + '.py')) == m['subject'][role + '_sha256'], 'Private source copy changed')
    events = sorted(root.glob('event-*.json')); labels = []; invalid = False
    require(len(events) <= len(plan['planned']), 'Extra executions or refill')
    for index, path in enumerate(events):
        require(path.name == f'event-{index:03d}.json' and not invalid, 'Missing/retried/post-terminal event')
        event = load(path)
        require(event['proposal'] == plan['planned'][index] and
                event['plan_sha256'] == frozen['plan_sha256'] and
                type(event['call_started_monotonic']) in (int, float) and
                event['call_started_monotonic'] >= frozen['monotonic_seconds'],
                'Observed proposal/order or pre-label freeze differs')
        label = reconstruct_pair(event, m, p, source, index)
        if label is None: invalid = True
        else: labels.append(label)
    calls = sorted((source / 'calls').glob('*'))
    # A controller/transport exception can preserve one partial final call, never an unexplained extra call.
    partial = len(calls) == len(events) + 1 and terminal['error'] is not None
    require(len(calls) <= len(plan['planned']) and (len(calls) == len(events) or partial),
            'Unlogged or excess source calls')
    for i, path in enumerate(calls): require(path.name == f'{i:03d}', 'Call sequence or retry changed')
    # Independent adequacy/status arithmetic; do not trust the collector's shared helper.
    counts = {'PASS': sum(v == 'PASS' for v in labels), 'FAIL': sum(v == 'FAIL' for v in labels)}
    incomplete = invalid or partial or len(labels) != 256
    adequate = len(labels) >= 20 and counts['PASS'] >= 5 and counts['FAIL'] >= 5
    expected = {'status': 'INCOMPLETE' if incomplete or not adequate else 'VALIDATION_VERIFIED_ACCEPTANCE_PENDING',
                'reason': 'UNDEFINED_OR_MISSING_REQUIRED_EXECUTION' if incomplete else
                          'VALIDATION_ADEQUACY' if not adequate else None,
                'defined': len(labels), 'label_counts': counts, 'planned': len(plan['planned']),
                'evaluation_metrics': None, 'researcher_acceptance': 'PENDING'}
    result = terminal['result']
    if terminal['error'] is None and result.get('reason') != 'CLEANUP_REQUIRED_ABORT':
        require(result == expected, 'Complete/incomplete or class-adequacy status differs')
    else: require(result['status'] == 'INCOMPLETE', 'Controller/cleanup error cannot be accepted')
    valid = expected['status'] != 'INCOMPLETE' and terminal['error'] is None and result == expected
    return {'status': 'INDEPENDENT_COLLECTION_RECONCILED' if valid else 'INCOMPLETE_COLLECTION_RECONCILED',
            'reconstruction': expected, 'rows': [dict(row, label=label) for row, label in zip(plan['planned'], labels)],
            'attempted_pairs': len(calls), 'unlabelled_pairs': len(calls) - len(labels),
            'unattempted': plan['planned'][len(calls):],
            'manifest_sha256': sha(paths('COLLECTION')[0]), 'inventory_sha256': sha(root / 'file_inventory.json'),
            'sample_size': 256, 'label_semantics': 'STRICT_BOOLEAN_SOURCE_REFERENCE_AGREEMENT',
            'dataset_acceptance': 'PENDING', 'subject_eligibility': 'PENDING'}
