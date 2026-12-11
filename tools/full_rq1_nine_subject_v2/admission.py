"""General multi-family replay admission, with no authority for the current draft.

Full certificate/data checks run in controllers/verifiers. The learner boundary
checks only its hash contract; it never loads the manifest or held-out labels.
"""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.manifest import schedule, phase_authority, validate_policy
from tools.full_rq1_campaign_v3.ledger import replay
from .qualification import original_scope, compile_subset, extension

SCHEMA = 'native-nine-qualified-replay-batch-v2'
MODE = 'NATIVE_ORDER_AND_CAPTURED_POST_LEARNING_RNG_V2'


def replay_files():
    folder = ROOT / 'tools/full_rq1_oracle_replay_v2'
    return {str(folder / name): sha(folder / name) for name in ('model.py', 'contract.py', 'evaluation.py')}


def verify_replay_manifest(m):
    old, roster = original_scope()
    require(m.get('schema') == SCHEMA and m.get('status') == 'RELEASED_QUALIFIED_SUBSET_PENDING_PHASE_APPROVAL',
            'No eligible scientific release exists')
    require(m['original_scope_sha256'] == digest(list(roster.values())) and
            m['implementation_sha256'] == old['implementation_sha256'] == implementation() and
            m['extension_sha256'] == extension() and m['oracle_replay_files'] == replay_files(),
            'Source scope/kernel/replay implementation changed')
    subjects = m['subjects']; ids = [s['canonical_identity'] for s in subjects]
    require(ids and len(ids) == len(set(ids)) and all(s == roster.get(s['canonical_identity']) for s in subjects),
            'Subject/data/contract substitution')
    require(set(m['qualification_bindings']) == set(ids), 'Certificate coverage mismatch')
    compile_subset(m['qualification_bindings'])
    expected = schedule(subjects)
    require(m['plan'] == expected and m['planned_learning_runs'] == len(subjects) * 120,
            'Native seeds, arms, noise, ranking or pilot changed')
    # Preserve the existing four-family representative-pilot gate. A reduced
    # family scope needs its own reviewed gate, not an implicit smaller pilot.
    require(len(expected['pilot_job_ids']) == 16, 'Reduced-family pilot amendment required')
    consumed = {r['job_id'] for r in replay(Path(old['output_root']) / 'outcomes.jsonl') if r['event'] == 'START'}
    require(not consumed.intersection(j['job_id'] for j in expected['learning']),
            'Consumed original learning identity: reuse/repeat is not authorized by this bridge')
    p = load(bound(m['resource_policy'])); validate_policy(p)
    bound(p['c_calibration_receipt'])
    require(m['resource_policy'] == old['resource_policy'] and m['concurrency'] == 1 and
            m['no_automatic_retry'] is True, 'Unapproved resource/concurrency change')
    deps = dict(old['dependencies'], **extension(), **replay_files())
    require(m['dependencies'] == deps and m['python_path'] == old['python_path'] and
            m['upstream_root'] == old['upstream_root'], 'Complete dependency/interpreter binding changed')
    for path, fingerprint in deps.items(): require(sha(path) == fingerprint, 'Dependency changed: ' + path)
    root = Path(m['output_root'])
    require(root.parent == ROOT / 'data' and root.name.startswith('full-rq1-campaign-nine-qualified-') and
            root.resolve() == root and not root.is_symlink(), 'Fresh dedicated namespace required')
    require(m['host_readiness_root'] == str(root.parent / (root.name + '-readiness')) and
            Path(m['host_readiness_root']).resolve() == Path(m['host_readiness_root']),
            'Readiness cannot escape the dedicated create-only namespace')
    unit = 'string-isonoise-nine-qualified-v2.service'; cg = '/system.slice/' + unit; base = '/sys/fs/cgroup' + cg
    require(m['host_binding'] == {'service_unit': unit, 'control_group': cg, 'service_cgroup': base,
            'controller_cgroup': base + '/controller', 'fixture_cgroup': base + '/fixture', 'service_uid': 1000,
            'leaf_cgroups': {k: base + '/fixture/' + k for k in ('worker', 'call', 'evaluation')}},
            'Private service scope changed')
    review = load(bound(m['cohort_review']))
    require(review.get('status') == 'APPROVED_EXACT_NATIVE_QUALIFIED_SUBSET_ONLY' and
            review.get('researcher_name') and review.get('review_date') and
            review.get('confirmation') == m['required_cohort_confirmation'] and
            review.get('subject_bindings_sha256') == digest([subjects, m['qualification_bindings']]) and
            review.get('execution_authorized') is False, 'New subset admission approval pending')
    require(m['required_cohort_confirmation'] ==
            f"I approve only the exact native-qualified original-subject subset bound to {digest([subjects, m['qualification_bindings']])}, preserving source contracts, datasets, seeds, consumed outcomes and the sixteen-run pilot GO gate; no learning or historical reuse is authorized.",
            'Cohort confirmation does not bind exact scientific subset')
    omitted = review.get('omitted_original_subjects', {})
    require(set(omitted) == set(roster) - set(ids), 'Every omitted original subject needs an explicit scope decision')
    for sid, decision in omitted.items():
        require(decision.get('reason') and decision.get('disposition') in {
                'BLOCKED_RECORDED_NATIVE_COUNTEREXAMPLE', 'UNRESOLVED_PROOF_NOT_ADMITTED'} and
                decision.get('source_sha256') == {r: roster[sid][r + '_sha256'] for r in ('buggy', 'golden')},
                'No silent exclusion or candidate-frontier substitution')
        bound(decision['evidence'])
    from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
    from tools.full_rq1_stage_c3_v1.contract import input_identity
    for s in subjects:
        sid = s['canonical_identity']; c = m['worker_contracts'][sid]
        data, training = load(bound(s['validation'])), load(bound(s['training']))
        expected_contract = dict(old['worker_contracts'][sid], dependencies=deps, host_binding=m['host_binding'],
            qualification_sha256=digest(m['qualification_bindings'][sid]), oracle_replay_mode=MODE,
            replay_extension=extension())
        require(c == expected_contract and c['source'] == {k: v for k, v in s.items() if k in SOURCE_KEYS} and
                c['validation_input_sha256'] == sorted(input_identity(r['input']) for r in data['validation']) and
                c['training_input_sha256'] == [input_identity(r[0]) for r in training['cases']],
                'Worker contract must contain exact identities, not validation labels')
    require(set(m['worker_contracts']) == set(ids), 'Extra worker subject')
    return True


def authorize(manifest_path, auth_path, phase):
    m, a = load(manifest_path), load(auth_path); verify_replay_manifest(m)
    p = load(bound(m['resource_policy'])); phase_authority(m, a, sha(manifest_path), phase, p)
    require(a.get('resource_confirmation') == f"I approve the exact resource policy {m['resource_policy']['sha256']} for {phase} only." and
            a.get('host_setup_authorized') is True and a.get('no_automatic_retry') is True and
            a.get('extension_sha256') == extension() and a.get('metadata_import_only_approved') is True,
            'Separate resource, additive replay and zero-call metadata permission absent')
    if phase == 'FULL':
        from tools.full_rq1_campaign_v3.ledger import audit_ledger
        from tools.full_rq1_campaign_v3.pilot_gate import require_pilot_go
        ledger = audit_ledger(m, m['output_root'])
        require_pilot_go(m, a, ledger['terminal'], sha(manifest_path))
    return m, a, p


def verify_execution_authority(m, job):
    require(m.get('_manifest_path') and m.get('_authorization_path'), 'Draft is not executable')
    a = load(m['_authorization_path'])
    raw, _, _ = authorize(m['_manifest_path'], m['_authorization_path'], a['phase'])
    require(raw == {k: v for k, v in m.items() if not k.startswith('_')} and
            job['phase'] == 'LEARNING' and job in raw['plan']['learning'] and
            job['job_id'] in a['permitted_job_ids'], 'Only exact new learning calls are admitted')
    rows = replay(Path(m['output_root']) / 'outcomes.jsonl')
    require(sum(r['event'] == 'START' and r['job_id'] == job['job_id'] for r in rows) == 1 and
            not any(r['event'] == 'TERMINAL' and r['job_id'] == job['job_id'] for r in rows),
            'Consumed or missing in-flight job')


def verify_replay_worker(settings):
    # No manifest/certificate/dataset parsing in this learner process.
    c = settings['authorization_context']['contract']
    a = load(settings['authorization_context']['authorization_path'])
    require(c.get('oracle_replay_mode') == MODE and c.get('replay_extension') == extension() and
            a.get('extension_sha256') == extension() and
            a.get('worker_contracts_sha256', {}).get(settings['source']['canonical_identity']) == digest(c),
            'Worker-level generic replay contract not separately approved')
    require(not {'validation', 'validation_path', 'validation_labels'}.intersection(c), 'Held-out labels in worker contract')
    return True
