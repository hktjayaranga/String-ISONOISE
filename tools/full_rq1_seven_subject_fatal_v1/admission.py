"""A second admission gate; original cohort/worker/phase authority stays intact."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, bound, sha, require

B = ROOT / 'assessments/full-rq1-seven-subject-fatal-classifier-amendment-v1-20261121'
SCOPE_SHA = 'ac5563eedc1bc2cd6225b5a63d268b44d4f7439c165762b038435e7033f08e99'
INPUT_SHA = '8914025d3c36e1241c9dc1361534a569203e332b7a8a002e5a407c2324c97264'
SCI_SHA = '1391e1ab0fd3b62036e7bf294e38e887c20d90d4fc37881fa0708265555ae3e5'
IMPL_SHA = '900444ededaa4d4de5ea3d68e8a51a55d9cf55d53c7bebedc982eee1fe0a7add'
CHECKPOINT = '0a50c9cd7923c050801761dc547033093f4bc8b116a2eb783c6c419c0bdadfb8'
MANIFEST_SHA = '0ea17c11e37dffd82f1adf4037345274b10bcae036c937b9b8692dd085894ce8'
SEAL = B / 'CLASSIFIER_IMPLEMENTATION_SEAL.json'


def approved_inputs():
    scope = load(bound({'path': str(B/'IMPLEMENTATION_SCOPE_PENDING.json'), 'sha256': SCOPE_SHA}))
    i = load(bound(scope['inputs'])); require(scope['inputs']['sha256'] == INPUT_SHA, 'Input scope changed')
    for name, h, status in (
        ('RESEARCHER_SCIENTIFIC_DECISION_PENDING.json', SCI_SHA, 'APPROVED_PROSPECTIVE_CLASSIFICATION_AMENDMENT_ONLY'),
        ('IMPLEMENTATION_AUTHORIZATION_PENDING.json', IMPL_SHA, 'APPROVED_ADDITIVE_IMPLEMENTATION_AND_STATIC_INSPECTION_ONLY')):
        a = load(bound({'path': str(B/name), 'sha256': h}))
        require(a['status'] == status and a['confirmation'] == a['required_confirmation'] and
                a['researcher_name'] and a['review_date'], 'Exact separate approval missing')
    a = load(B/'IMPLEMENTATION_AUTHORIZATION_PENDING.json')
    require(a['approved_scientific_decision_sha256'] == SCI_SHA and
            a['implementation_authorized'] is True and a['static_inspection_authorized'] is True and
            all(a[k] is False for k in ('tests_authorized', 'source_calls_authorized',
                                       'learning_authorized', 'services_authorized')), 'Approval boundary changed')
    return i, scope


def inspect_overlay(path=SEAL):
    import hashlib
    require(Path(path).resolve() == SEAL and not Path(path).is_symlink(), 'Unknown classifier overlay')
    i, scope = approved_inputs(); seal = load(path)
    require(seal['schema'] == 'seven-native-zero-iteration-implementation-seal-v1' and
            seal['scope_sha256'] == SCOPE_SHA and seal['inputs_sha256'] == INPUT_SHA and
            seal['scientific_decision_sha256'] == SCI_SHA and seal['implementation_authorization_sha256'] == IMPL_SHA,
            'Classifier seal/approval mismatch')
    require(set(seal['source_sha256']) == set(scope['new_file_allowlist']), 'Unapproved additive file')
    require(load(bound(seal['source_inventory'])) == seal['source_sha256'], 'Classifier source inventory changed')
    for p, h in seal['source_sha256'].items():
        require(not Path(p).is_symlink() and sha(p) == h, 'Classifier source/test changed: '+p)
    for p, h in i['preservation_fingerprints'].items():
        if p != i['bindings']['checkpoint']['path']:
            require(sha(p) == h, 'Historical input/source changed: '+p)
    for p, h in seal['dependencies'].items():
        require(sha(p) == h, 'Classifier dependency changed: '+p)
    prefix = hashlib.sha256(); found = False
    for line in Path(i['bindings']['checkpoint']['path']).read_bytes().splitlines(keepends=True):
        prefix.update(line)
        if prefix.hexdigest() == CHECKPOINT:
            found = True; break
    require(found, 'Original 718-outcome checkpoint is not an immutable journal prefix')
    return seal


def future_jobs():
    i, _ = approved_inputs()
    # The exact list is an input-bound metadata reference, not execution authority.
    return load(bound(i['future_scope']))['jobs']


def correction_confirmation(h):
    return ('I approve only the verified native zero-iteration classifier overlay '+h+
            ' for the exact 114 untouched jobs at checkpoint '+CHECKPOINT+
            '; preserve all consumed outcomes, native learning and no-retry controls.')


def authorize(manifest_path, auth_path, phase='FULL'):
    from tools.full_rq1_seven_subject_v1.admission import authorize as base_authorize
    require(phase == 'FULL' and sha(manifest_path) == MANIFEST_SHA, 'Wrong original campaign/phase')
    m, a, p = base_authorize(manifest_path, auth_path, phase)
    overlay = a.get('classifier_overlay', {})
    require(overlay.get('path') == str(SEAL) and overlay.get('sha256') == sha(SEAL), 'Classifier authority absent')
    inspect_overlay(bound(overlay))
    require(a.get('classifier_confirmation') == correction_confirmation(sha(SEAL)) and
            a.get('classifier_checkpoint_sha256') == CHECKPOINT and
            a.get('classifier_permitted_job_ids') == [j['job_id'] for j in future_jobs()] and
            a.get('classifier_session_wall_seconds') == 4500*114 and
            a.get('classifier_session_resource_confirmation') ==
            f"I approve a 513000-second private ceiling, at most 114 untouched learning jobs, zero metadata imports and concurrency 1 for classifier overlay {sha(SEAL)} and session {a['session_id']} only.",
            'Separate bounded classifier/session approval absent')
    require(a['session_id'] not in {'session-seven-pilot-v1-001', 'session-seven-full-v1-001',
                                   'session-seven-full-v1-002'}, 'Consumed session identity')
    from .controller import regression_verify
    receipt = load(bound(a.get('classifier_regression_receipt', {})))
    require(receipt == regression_verify() and receipt['all_passed'] is True and
            receipt['implementation_seal_sha256'] == sha(SEAL), 'Independent focused regression gate not passed')
    return m, a, p


def verify_execution_authority(m, job):
    from tools.full_rq1_seven_subject_v1.admission import verify_execution_authority as base_gate
    authorize(m['_manifest_path'], m['_authorization_path'])
    require(job in future_jobs(), 'Consumed, substituted or unsupported classifier job')
    base_gate(m, job)


def worker_gate(settings_path, overlay_path, *, inflight=True):
    from tools.full_rq1_campaign_v3.worker_gate import verify_worker_gate
    settings = load(settings_path); a = load(settings['authorization_context']['authorization_path'])
    inspect_overlay(overlay_path)
    require(a.get('classifier_overlay') == {'path': str(SEAL), 'sha256': sha(SEAL)}, 'Worker overlay authority mismatch')
    # Do NOT call full manifest/subject admission here: it parses held-out labels.
    # Full admission remains controller-only. This gate handles metadata and the
    # original training-only worker contract, as in the frozen worker boundary.
    require(a.get('manifest_sha256') == MANIFEST_SHA and a.get('phase') == 'FULL' and
            a.get('classifier_confirmation') == correction_confirmation(sha(SEAL)) and
            a.get('classifier_checkpoint_sha256') == CHECKPOINT and
            a.get('classifier_permitted_job_ids') == [j['job_id'] for j in future_jobs()] and
            a.get('classifier_session_wall_seconds') == 513000 and
            a.get('classifier_session_resource_confirmation') ==
            f"I approve a 513000-second private ceiling, at most 114 untouched learning jobs, zero metadata imports and concurrency 1 for classifier overlay {sha(SEAL)} and session {a['session_id']} only." and
            a.get('host_setup_authorized') is True and a.get('no_automatic_retry') is True and
            a.get('concurrency') == 1 and a.get('session_id') not in
            {'session-seven-pilot-v1-001', 'session-seven-full-v1-001', 'session-seven-full-v1-002'},
            'Worker classifier correction/scope approval missing')
    from .controller import regression_verify
    receipt = load(bound(a.get('classifier_regression_receipt', {})))
    require(receipt == regression_verify() and receipt['all_passed'] is True,
            'Worker independent classifier regression gate missing')
    j = next((j for j in future_jobs() if j['job_id'] == settings['run_id']), None)
    require(j is not None and settings['source']['canonical_identity'] == j['subject'],
            'Worker identity outside exact future scope')
    verify_worker_gate(settings, settings_path, require_inflight=inflight)
    return j
