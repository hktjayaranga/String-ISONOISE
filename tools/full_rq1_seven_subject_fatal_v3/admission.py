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
    from tools.full_rq1_seven_subject_fatal_v1.admission import inspect_overlay as original_inspect
    original = original_inspect(path)
    inspect_integration()
    inspect_recovery()
    return original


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
    verify_integration_authority(a, controller=True)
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
    verify_integration_authority(a, controller=False)
    j = select_future_job(settings['run_id'], settings['source']['canonical_identity'], future_jobs())
    verify_worker_gate(settings, settings_path, require_inflight=inflight)
    return j


C = ROOT/'assessments/full-rq1-final-114-continuation-gate-review-v1-20261121'
INTEGRATION_SEAL = C/'V2_GATE_IMPLEMENTATION_SEAL.json'
REGRESSION_CERTIFICATE = C/'V2_REGRESSION_EVIDENCE_CERTIFICATE.json'
PROPOSAL_SHA = '4f84d73b9ac9932e188791b847ccbffde192d12329e4f85f32e7ecf91b5b2714'
INPUT_BINDINGS_SHA = '481d86e864e4a3f1346f58ce0bcdf2bfa430ccb42b5745b7d4e0dd32aea23907'
IMPLEMENTATION_APPROVAL_SHA = 'a9e22628afba7af2f3da43006f0b7bcae054c0192c0185c65d9d88dd1033e968'
SESSION_ID = 'session-seven-full-classifier-v3-001'


def inspect_integration():
    require(sha(C/'MINIMAL_REGRESSION_GATE_BRIDGE_PROPOSAL.json') == PROPOSAL_SHA and
            sha(C/'INPUT_BINDINGS.json') == INPUT_BINDINGS_SHA and
            sha(C/'IMPLEMENTATION_AUTHORIZATION_PENDING.json') == IMPLEMENTATION_APPROVAL_SHA,
            'V2 implementation approval/input mismatch')
    approval = load(C/'IMPLEMENTATION_AUTHORIZATION_PENDING.json')
    require(approval['implementation_authorized'] is True and approval['static_inspection_authorized'] is True and
            approval['confirmation'] == approval['required_confirmation'] and
            not any(approval[k] for k in ('test_execution_authorized','source_execution_authorized','services_authorized','learning_authorized')),
            'V2 implementation boundary mismatch')
    scope = load(C/'MINIMAL_REGRESSION_GATE_BRIDGE_PROPOSAL.json'); seal = load(INTEGRATION_SEAL)
    require(seal['proposal_sha256'] == PROPOSAL_SHA and seal['inputs_sha256'] == INPUT_BINDINGS_SHA and
            set(seal['files']) == set(scope['new_file_allowlist']), 'V2 source allowlist/seal mismatch')
    for p,h in seal['files'].items():
        path = ROOT/p
        require(path.resolve() == path and not path.is_symlink() and sha(path) == h, 'V2 source mismatch: '+p)
    require(seal['regression_certificate_sha256'] == sha(REGRESSION_CERTIFICATE), 'Regression certificate changed')
    cert = load(REGRESSION_CERTIFICATE)
    require(cert['classifier_seal_sha256'] == sha(SEAL), 'Scientific classifier seal changed')
    # Metadata-only worker checks: hashes and regression observations, never dataset JSON parsing.
    for p,h in cert['frozen_files'].items():
        require(not Path(p).is_symlink() and sha(p) == h, 'Regression proof/code/receipt hash mismatch: '+p)
    return seal,cert


def validate_regression_result(cert, observed):
    require(observed == cert['result'] and observed['status'] == 'V2_LAUNCHER_AND_SIXTEEN_CLASSIFIER_REGRESSIONS_RECONCILED' and
            observed['all_passed'] is True and observed['classifier_passed'] == 16 and observed['launcher_passed'] == 8 and
            all(observed[k] == 0 for k in ('failed','errors','skipped','source_calls','learning_runs')) and
            observed['authorization_sha256'] == 'd05437fc66d2fcb27ac13d7c2a897f0e83acf7690060b01bae6cfb0d9904d45b' and
            observed['file_inventory_sha256'] == '190d8a4e126e1eeac9936c23f39c9eb1ba451494a8b19e0750df7029c7cf7ce6',
            'V2 regression evidence missing, failed or contradictory')
    return observed


def regression_gate(*, controller):
    seal,cert = inspect_integration()
    receipt = load(bound(cert['verification_receipt']))
    validate_regression_result(cert,receipt)
    if controller:
        # Full read-only proof reconstruction, in the controller/evaluator only.
        from tools.full_rq1_fatal_regression_launcher_v2.controller import authorize as regression_authorize
        from tools.full_rq1_fatal_regression_launcher_v2.verification import reconcile as regression_reconcile
        raw = regression_reconcile(*regression_authorize(existing=True))
        validate_regression_result(cert,raw)
    else:
        # Do not import learner admission, deserialize validation, or rerun a verifier in training.
        require(load(bound(cert['launch_receipt']))['exit_code'] == 0, 'Regression service failed')
        inv = load(bound(cert['inventory']))
        expected = cert['evidence_files']
        require(inv == expected, 'Worker/controller regression inventory disagreement')
        for relative,h in expected.items():
            require(sha(Path(cert['output_root'])/relative) == h, 'Regression raw evidence mismatch')
    return cert['result']


def verify_integration_authority(a, *, controller):
    require(a.get('classifier_integration') == {'path':str(INTEGRATION_SEAL),'sha256':sha(INTEGRATION_SEAL)} and
            a.get('classifier_regression_certificate') == {'path':str(REGRESSION_CERTIFICATE),'sha256':sha(REGRESSION_CERTIFICATE)} and
            a.get('classifier_regression_receipt') == load(REGRESSION_CERTIFICATE)['verification_receipt'] and
            a.get('session_id') == SESSION_ID and
            a.get('classifier_integration_confirmation') ==
            f'I approve the V2 regression-gate integration {sha(INTEGRATION_SEAL)} and verified regression evidence certificate {sha(REGRESSION_CERTIFICATE)} for exactly the 114 untouched jobs at checkpoint {CHECKPOINT}; no historical retry or scientific change.',
            'Separate V2 integration/session authority missing')
    verify_recovery_authority(a)
    regression_gate(controller=controller)


def select_future_job(run_id, subject, allowed):
    matches = [j for j in allowed if j['job_id'] == run_id]
    require(len(matches) == 1 and matches[0]['subject'] == subject, 'Consumed, substituted or unknown future identity')
    return matches[0]


R=ROOT/'assessments/full-rq1-final-114-cli-launch-recovery-v1-20261122'
RECOVERY_SEAL=R/'V3_IMPLEMENTATION_SEAL.json'
RECOVERY_SCOPE_SHA='e9363b10d9809edb601c538b531bf783bc0bb32404aab9b4ca6f6d5a5127b332'
RECOVERY_INPUT_SHA='c095405a2f76ff570d0bbdf2e398b73bfc21ed937d647b44fa8ac137b10575d1'
RECOVERY_IMPLEMENTATION_SHA='3e8514a7ead03b2cc37fa89d2f5cc580cb2db3426c4c6dd95f3851a561823f9e'


def inspect_recovery():
    require(sha(R/'MINIMAL_ADDITIVE_LAUNCH_CORRECTION_SCOPE.json')==RECOVERY_SCOPE_SHA and
            sha(R/'LAUNCH_CORRECTION_INPUT_BINDINGS.json')==RECOVERY_INPUT_SHA and
            sha(R/'IMPLEMENTATION_AUTHORIZATION_PENDING.json')==RECOVERY_IMPLEMENTATION_SHA,'Recovery implementation authority/input changed')
    approved=load(R/'IMPLEMENTATION_AUTHORIZATION_PENDING.json')
    require(approved['implementation_authorized'] is True and approved['static_inspection_authorized'] is True and
            approved['parser_only_static_checks_authorized'] is True and approved['confirmation']==approved['required_confirmation'] and
            not any(approved[k] for k in ('tests_authorized','sources_authorized','services_authorized','reservations_authorized','learning_authorized')),
            'Recovery implementation scope exceeded')
    scope=load(R/'MINIMAL_ADDITIVE_LAUNCH_CORRECTION_SCOPE.json');inputs=load(R/'LAUNCH_CORRECTION_INPUT_BINDINGS.json');seal=load(RECOVERY_SEAL)
    require(seal['scope_sha256']==RECOVERY_SCOPE_SHA and seal['inputs_sha256']==RECOVERY_INPUT_SHA and
            set(seal['files'])==set(scope['new_file_allowlist']),'Recovery source seal/allowlist mismatch')
    for path,h in seal['files'].items():
        p=ROOT/path;require(p.resolve()==p and not p.is_symlink() and sha(p)==h,'Recovery source changed: '+path)
    for key,binding in inputs['bindings'].items():
        if key!='checkpoint':bound(binding)
    for path,h in inputs['frozen_v2_sources'].items():require(sha(path)==h,'Frozen V2 source changed')
    import hashlib
    prefix=hashlib.sha256();found=False
    for line in Path(inputs['bindings']['checkpoint']['path']).read_bytes().splitlines(keepends=True):
        prefix.update(line)
        if prefix.hexdigest()==CHECKPOINT:found=True;break
    require(found,'Original consumed checkpoint is not an immutable prefix')
    # This metadata-only evidence proof is suitable for both controller and training gate.
    fixture=load(bound(inputs['bindings']['successful_four_fixture_receipt']))
    require(fixture['all_passed'] is True and fixture['fixture_groups_passed']==4 and
            fixture['status']=='FOUR_HARDENED_V2_GATE_FIXTURE_GROUPS_RECONCILED' and
            all(fixture[k]==0 for k in ('failed','errors','skipped','source_calls','learning_runs')),
            'Successful hardened admission fixture gate missing')
    for path,h in seal['fixture_evidence_files'].items():require(sha(path)==h,'Hardened fixture evidence changed')
    return seal


def verify_recovery_authority(a):
    inspect_recovery()
    require(a.get('launch_recovery_overlay')=={'path':str(RECOVERY_SEAL),'sha256':sha(RECOVERY_SEAL)} and
            a.get('launch_recovery_scope_sha256')==RECOVERY_SCOPE_SHA and a.get('session_id')==SESSION_ID and
            a.get('launch_recovery_confirmation')==
            f'I approve the additive V3 CLI launch recovery {sha(RECOVERY_SEAL)} in session {SESSION_ID} for exactly the 114 untouched jobs at checkpoint {CHECKPOINT}; preserve the consumed V2 launch and all historical outcomes, with no retries or scientific changes.',
            'Separate fresh CLI recovery authority missing')

    policy=load(bound(a['session_policy']))
    require(policy['session_id']==SESSION_ID and policy['checkpoint_sha256']==CHECKPOINT and
            policy['service_wall_seconds']==513000 and policy['new_learning_jobs_max']==114 and
            policy['metadata_imports']==0 and policy['concurrency']==1 and policy['no_automatic_retry'] is True and
            a.get('session_policy_confirmation')==
            f"I approve session policy {a['session_policy']['sha256']} for {SESSION_ID} at checkpoint {CHECKPOINT} only.",
            'Fresh recovery session policy approval missing')
    require(a.get('fixture_confirmation')==
            'I accept the four independently verified hardened integration fixture groups bound to receipt d0c60b945d57c837a3197dbb9dea917c52ab1468df6c439cf9f4c1e5e2cc7be4 for this continuation\'s technical admission only; no new source qualification or metadata import is authorized.',
            'Hardened fixture technical acceptance missing')
