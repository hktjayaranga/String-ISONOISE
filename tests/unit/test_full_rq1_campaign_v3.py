"""Synthetic-only reproductions and V3 campaign gate regressions. No real subjects."""
import copy
import importlib
import json
from pathlib import Path
import pytest


def module(version, name):
    return importlib.import_module(f'tools.full_rq1_campaign_v{version}.{name}')


def policy():
    # Actual schema, with finite short synthetic scheduling allowances. Never executed as OS limits.
    from test_full_rq1_campaign_v2 import policy as original
    return original()


def ref(c, path, value):
    c.new_json(path, value)
    return {'path': str(path), 'sha256': c.sha(path)}


def source_fixture(version, tmp_path, monkeypatch):
    c = module(version, 'common'); mf = module(version, 'manifest')
    domain = {'transport': 'PYTHON_TYPED_JSON', 'components': [
        {'alphabet': '()', 'first_alphabet': '()', 'min_length': 0, 'max_length': 30}]}
    cases = [[['(('], False]]
    suite = ref(c, tmp_path/'suite.json', {'cases': cases})
    s = {'canonical_identity': 'QuixBugs/synthetic', 'benchmark_family': 'QuixBugs',
         'rank_in_family': 1, 'subject_identifier': 'synthetic', 'python_function': 'synthetic',
         'python_return_type': 'bool', 'python_execution': {'interpreter_path': str(c.ROOT/'.venv/bin/python'),
         'interpreter_sha256': c.sha(c.ROOT/'.venv/bin/python')}, 'domain': domain,
         'output_contract': 'PYTHON_BOOL', 'source_guards': {}, 'maximum_prescan_inputs': 3,
         'allowed_characters': '()', 'original_test_suite_path': suite['path'],
         'original_test_suite_sha256': suite['sha256']}
    for role in ('buggy', 'golden'):
        path = tmp_path/(role+'.py'); path.write_text('# SYNTHETIC NEVER EXECUTED\n')
        s[role+'_program_path'] = str(path); s[role+'_sha256'] = c.sha(path)
    s['configuration_identity'] = c.digest([s['buggy_sha256'], s['golden_sha256'], suite['sha256']])
    s['training'] = ref(c, tmp_path/'training.json', {'cases': cases, 'original_suite_sha256': suite['sha256']})
    # Toy identities, not real subject proposals or program outputs.
    vals = [{'input': ['('+format(i, '05b').replace('0', '(').replace('1', ')')+')'],
             'label': 'PASS' if i < 10 else 'FAIL'} for i in range(20)]
    source_hashes = {r: s[r+'_sha256'] for r in ('buggy', 'golden')}
    s['validation'] = ref(c, tmp_path/'validation.json', {'validation': vals,
                         'source_sha256': source_hashes, 'output_contract': 'PYTHON_BOOL'})
    s['validation_acceptance'] = ref(c, tmp_path/'acceptance.json', {
        'status': 'ACCEPTED_VALIDATION', 'dataset_sha256': s['validation']['sha256'],
        'researcher_name': 'SYNTHETIC ONLY', 'review_date': '2000-01-01', 'confirmation': 'synthetic'})
    config = {'canonical_subject': s['canonical_identity'], 'output_contract': s['output_contract'],
              'source_sha256': source_hashes, 'training_inputs': [['((']], 'original_suite_inputs': [['((']],
              'planned_prescan_inputs': [['((']], 'protected_seed_candidates': [['((']]}
    s['envelope_config'] = ref(c, tmp_path/'envelope.json', config)
    native = module(version, 'domain').POLICY
    s['query_policy_approval'] = ref(c, tmp_path/'query_policy.json', {
        'status': 'APPROVED_NATIVE_QUERY_POLICY', 'policy': native, 'researcher_name': 'SYNTHETIC ONLY',
        'review_date': '2000-01-01', 'confirmation': 'synthetic', 'upstream_semantics_unchanged': True,
        'unlabelled_invalid_execution': True})
    s['domain_approval'] = ref(c, tmp_path/'source_approval.json', {
        'status': 'APPROVED_RQ1_SOURCE_CONTRACT', 'canonical_identity': s['canonical_identity'],
        'domain': domain, 'validation_domain': domain, 'native_query_policy': native,
        'defined_reference_agreement_acknowledged': True, 'output_contract': s['output_contract'],
        'source_sha256': source_hashes, 'training_sha256': s['training']['sha256'], 'source_guards': {},
        'execution': s['python_execution'], 'envelope_config_sha256': s['envelope_config']['sha256'],
        'researcher_name': 'SYNTHETIC ONLY', 'review_date': '2000-01-01', 'confirmation': 'synthetic'})
    # Isolate the gate under review; source executions are neither needed nor permitted here.
    monkeypatch.setattr(module(version, 'compatibility'), 'suite_sha256', lambda _: suite['sha256'])
    monkeypatch.setattr(module(version, 'training'), 'original_cases', lambda _: cases)
    monkeypatch.setattr(module(version, 'verification'), 'verify_validation', lambda *_: True)
    monkeypatch.setattr(importlib.import_module('tools.full_rq1_collision_v2.envelope'),
                        'derive_exclusions', lambda *_: {'excluded': []})
    return s, dict(s)


def campaign_fixture(version, tmp_path):
    c = module(version, 'common'); mf = module(version, 'manifest')
    subjects = [{'canonical_identity': f'{family}/synthetic-{i}', 'benchmark_family': family,
                 'rank_in_family': i} for family in c.FAMILIES for i in (1, 2, 3)]
    p = policy(); p['c_sanitizer_resource_contract'] = 'APPROVED_CALIBRATED'
    m = {'schema': f'complete-rq1-campaign-v{version}', 'subjects': subjects, 'plan': mf.schedule(subjects),
         'candidate_frame_sha256': c.UNIVERSE_SHA, 'ranked_metadata_sha256': c.RANKED_SHA,
         'planned_learning_runs': 1440, 'planned_comparisons': 1080,
         'family_counts': {f: 3 for f in c.FAMILIES}, 'output_root': str(tmp_path/'campaign'),
         'resource_policy': ref(c, tmp_path/'policy.json', p),
         'dependencies': {str(c.ROOT/'.venv/bin/python'): c.sha(c.ROOT/'.venv/bin/python')}, 'worker_contracts': {},
         'upstream_root': '/SYNTHETIC', 'host_binding': {}, 'python_path': str(c.ROOT/'.venv/bin/python'),
         'host_readiness_root': str(tmp_path/'readiness'), 'implementation_sha256': c.implementation()}
    mp = tmp_path/'manifest.json'; c.new_json(mp, m)
    return dict(m, _manifest_sha256=c.sha(mp), _manifest_path=str(mp)), mp, p


def campaign_auth(version, m, phase, session):
    c = module(version, 'common')
    ids = ([j['job_id'] for j in m['plan']['preflight']] if phase == 'PREFLIGHT' else
           m['plan']['pilot_job_ids'] if phase == 'PILOT' else [j['job_id'] for j in m['plan']['learning']])
    return {'status': 'APPROVED_CAMPAIGN_PHASE', 'phase': phase, 'researcher_name': 'SYNTHETIC ONLY',
            'review_date': '2000-01-01', 'manifest_sha256': m['_manifest_sha256'],
            'implementation_list_sha256': c.digest(m['implementation_sha256']),
            'resource_policy_sha256': m['resource_policy']['sha256'], 'output_root': m['output_root'],
            'worker_contracts_sha256': {}, 'permitted_job_ids': ids, 'session_id': session,
            'session_job_limit': len(ids), 'session_wall_seconds': len(ids)*10,
            'confirmation': f"I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {m['_manifest_sha256']}; no automatic retry or scientific changes."}


def resume_record(version, m, a):
    c = module(version, 'common'); runner = module(version, 'runner'); ledger = module(version, 'ledger')
    root = Path(m['output_root']); checkpoint = c.sha(root/'outcomes.jsonl')
    started = {r['job_id'] for r in ledger.replay(root/'outcomes.jsonl') if r['event'] == 'START'}
    return {'status': 'APPROVED_CAMPAIGN_RESUME', 'manifest_sha256': m['_manifest_sha256'],
            'checkpoint_sha256': checkpoint, 'session_id': a['session_id'], 'researcher_name': 'SYNTHETIC ONLY',
            'review_date': '2000-01-01', 'confirmation': f"I authorize resume session {a['session_id']} from exact checkpoint {checkpoint}, without retrying any started or terminal job.",
            'permitted_remaining_job_ids': [j['job_id'] for j in runner.remaining_jobs(m, a['permitted_job_ids'], started)]}


def complete_synthetic_pilot(version, m, p, status):
    c = module(version, 'common'); runner = module(version, 'runner')
    for phase, result in [('PREFLIGHT', 'VERIFIED_PREFLIGHT'), ('PILOT', status)]:
        a = campaign_auth(version, m, phase, 'session-'+phase.lower())
        a['_authorization_sha256'] = c.digest(a)
        runner.run_core(m, a, p, m['output_root'], lambda *_: {'status': result, 'metrics': None},
                        resume_record=resume_record(version, m, a) if phase == 'PILOT' else None)


def test_reproduce_v2_known_alphabet_conflict_enters_subject_preflight(tmp_path, monkeypatch):
    s, canonical = source_fixture(2, tmp_path, monkeypatch)
    assert module(2, 'compatibility').query_support(s['domain'])['status'] == 'KNOWN_ALPHABET_CONFLICT'
    assert module(2, 'manifest').subject_preflight(s, canonical) is not None


def test_reproduce_v2_reviewed_all_failed_pilot_allows_full(tmp_path, monkeypatch):
    c = module(2, 'common'); mf = module(2, 'manifest')
    m, mp, p = campaign_fixture(2, tmp_path)
    complete_synthetic_pilot(2, m, p, 'FAILED_LEARNING')
    terminals = module(2, 'ledger').audit_ledger(m, m['output_root'])['terminal']
    a = campaign_auth(2, m, 'FULL', 'session-full')
    a['reviewed_pilot_outcomes_sha256'] = c.digest([terminals[j] for j in m['plan']['pilot_job_ids']])
    ap = tmp_path/'authorization.json'; c.new_json(ap, a)
    # Only shared source/dependency/hardware reconstruction is substituted. The actual V2 FULL
    # authorization and pilot-outcome checks run against a real hash-chained synthetic journal.
    monkeypatch.setattr(mf, 'create', lambda *_, **kw: m)
    monkeypatch.setattr(module(2, 'calibration'), 'verify_compilers', lambda *_: True)
    monkeypatch.setattr(module(2, 'verification'), 'verify_campaign', lambda *_: True)
    assert mf.authorize(mp, ap, 'FULL')[1]['status'] == 'APPROVED_CAMPAIGN_PHASE'
    assert all(terminals[j]['status'] == 'FAILED_LEARNING' for j in m['plan']['pilot_job_ids'])


def test_reproduce_v2_partial_preparation_host_session_resume_rejected(tmp_path, monkeypatch, capsys):
    c = module(2, 'common'); prep = module(2, 'preparation'); session = module(2, 'host_session')
    root = tmp_path/'partial'; root.mkdir()
    mp = tmp_path/'manifest.json'; ap = tmp_path/'auth.json'; rp = tmp_path/'resume.json'
    c.new_json(mp, {'phase': 'VALIDATION'}); c.new_json(ap, {}); c.new_json(rp, {})
    m = {'phase': 'VALIDATION', 'output_root': str(root), 'host_readiness_root': str(tmp_path/'readiness')}
    monkeypatch.setattr(prep, 'authorize', lambda *_: (m, {'session_id': 'session-new'}, policy()))
    monkeypatch.setattr(session, 'controller_limit', lambda *_: None)
    monkeypatch.setattr(module(2, 'host'), 'prepare', lambda *_: pytest.fail('Rejected before host changes'))
    for k, v in dict(policy()['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C').items():
        monkeypatch.setenv(k, v)
    assert session.main(['--kind', 'preparation', '--mode', 'check-and-resume', '--manifest', str(mp),
                         '--authorization', str(ap), '--resume-authorization', str(rp)]) == 2
    assert 'Preparation already attempted' in capsys.readouterr().out


@pytest.mark.parametrize('family', ['Codeflaws', 'IntroClass Syllables', 'IntroClass Checksum', 'QuixBugs'])
def test_v3_subject_preflight_blocks_native_conflict_before_any_execution(tmp_path, monkeypatch, family):
    s, canonical = source_fixture(3, tmp_path, monkeypatch)
    s['benchmark_family'] = canonical['benchmark_family'] = family
    c = module(3, 'common')
    with pytest.raises(c.CampaignFatal, match='Native-query executable eligibility BLOCKED'):
        module(3, 'manifest').subject_preflight(s, canonical)


def test_v3_create_enforces_native_gate_independently_of_preflight(monkeypatch):
    c = module(3, 'common'); mf = module(3, 'manifest')
    proposed = c.load(c.ROOT/'assessments/full-rq1-campaign-readiness-v2-20261110/COHORT_BINDINGS_CONDITIONAL_NOT_FROZEN.json')['subjects']
    proposed.sort(key=lambda s: s['benchmark_family'] != 'QuixBugs')
    # In-memory narrow-domain variant only. Existing proposals contain broader learning
    # domains that are still awaiting approval; no source or proposal file is changed.
    for component in proposed[0]['domain']['components']:
        component.update(alphabet='()', first_alphabet='()')
    # Even a later accidental removal of the preflight gate cannot restore advisory-only behavior.
    monkeypatch.setattr(mf, 'subject_preflight', lambda *_: pytest.fail('Compatibility must be gated first'))
    with pytest.raises(c.CampaignFatal, match='Native-query executable eligibility BLOCKED'):
        mf.create(proposed, str(c.ROOT/'data/full-rq1-campaign-not-executed-v3'), {}, {}, '/SYNTHETIC')


def compatible_fixture(tmp_path):
    c = module(3, 'common'); eligibility = module(3, 'eligibility')
    alphabet = module(3, 'compatibility').CHAR_ALPHABET
    s = {'canonical_identity': 'QuixBugs/synthetic', 'buggy_sha256': 'a'*64, 'golden_sha256': 'b'*64,
         'training': {'sha256': 'c'*64}, 'source_guards': {}, 'output_contract': 'PYTHON_BOOL',
         'python_execution': {'synthetic': True}, 'domain': {'transport': 'PYTHON_TYPED_JSON',
         'components': [{'alphabet': alphabet, 'first_alphabet': alphabet, 'min_length': 0, 'max_length': 100}]}}
    decision = {'status': 'APPROVED_EXECUTABLE_COMPATIBILITY', 'policy': eligibility.POLICY,
                'researcher_name': 'SYNTHETIC ONLY', 'review_date': '2000-01-01', 'confirmation': eligibility.CONFIRMATION,
                'subjects': {s['canonical_identity']: {'decision': 'ELIGIBLE_FOR_GUARDED_EXECUTION',
                'binding': copy.deepcopy(eligibility.compatibility_binding(s)), 'source_domain_justification': 'SYNTHETIC ONLY',
                'residual_length_arity_and_transport_guards_acknowledged': True,
                'alphabet_coverage_is_not_complete_query_closure': True}}}
    return s, decision


def test_v3_alphabet_coverage_alone_is_not_approval(tmp_path):
    s, decision = compatible_fixture(tmp_path)
    with pytest.raises(module(3, 'common').CampaignFatal): module(3, 'eligibility').executable_eligibility(s)
    c = module(3, 'common'); s['executable_compatibility_approval'] = ref(c, tmp_path/'approval.json', decision)
    assert module(3, 'eligibility').executable_eligibility(s)['covers_all_adaptive_queries'] is False


@pytest.mark.parametrize('change', ['pending', 'generic_approval', 'source', 'domain', 'training',
                                   'native_source', 'residual_guard', 'output_contract'])
def test_v3_compatibility_rejects_unresolved_or_stale_decisions(tmp_path, change):
    c = module(3, 'common'); s, decision = compatible_fixture(tmp_path)
    row = decision['subjects'][s['canonical_identity']]
    if change == 'pending': decision['status'] = 'PENDING'
    elif change == 'generic_approval': decision['status'] = 'APPROVED_RQ1_SOURCE_CONTRACTS'
    elif change == 'residual_guard': row['residual_length_arity_and_transport_guards_acknowledged'] = False
    elif change == 'source': row['binding']['source_sha256']['buggy'] = '0'*64
    elif change == 'domain': row['binding']['domain']['components'][0]['max_length'] = 99
    elif change == 'training': row['binding']['training_sha256'] = '0'*64
    elif change == 'native_source': row['binding']['upstream_sha256']['Utils/HSCFuzzer.py'] = '0'*64
    else: row['binding']['output_contract'] = 'OTHER'
    s['executable_compatibility_approval'] = ref(c, tmp_path/'approval.json', decision)
    with pytest.raises(c.CampaignFatal): module(3, 'eligibility').executable_eligibility(s)


def pilot_record(tmp_path, m, terminals, *, name='go.json', exception=None):
    c = module(3, 'common'); gate = module(3, 'pilot_gate')
    decision = {'status': 'APPROVED_PILOT_GO_NO_GO', 'decision': 'GO', 'policy': gate.POLICY,
                'researcher_name': 'SYNTHETIC ONLY', 'review_date': '2000-01-01',
                'confirmation': gate.GO_CONFIRMATION, 'binding': gate.binding(m, m['_manifest_sha256'], terminals)}
    if exception is not None: decision['timeout_exception'] = exception
    return ref(c, tmp_path/name, decision)


def full_fixture(tmp_path, monkeypatch, status):
    c = module(3, 'common'); mf = module(3, 'manifest')
    m, mp, p = campaign_fixture(3, tmp_path)
    complete_synthetic_pilot(3, m, p, status)
    terminals = module(3, 'ledger').audit_ledger(m, m['output_root'])['terminal']
    a = campaign_auth(3, m, 'FULL', 'session-full')
    a['reviewed_pilot_outcomes_sha256'] = c.digest([terminals[j] for j in m['plan']['pilot_job_ids']])
    monkeypatch.setattr(mf, 'create', lambda *_, **kw: m)
    monkeypatch.setattr(module(3, 'calibration'), 'verify_compilers', lambda *_: True)
    monkeypatch.setattr(module(3, 'verification'), 'verify_campaign', lambda *_: True)
    return m, mp, a, terminals


@pytest.mark.parametrize('status', ['FAILED_LEARNING', 'FAILED_TIMEOUT', 'FAILED_COMPILATION', 'FAILED_VERIFICATION'])
def test_v3_full_rejects_reviewed_all_failed_pilot_even_with_go(tmp_path, monkeypatch, status):
    c = module(3, 'common'); m, mp, a, terminals = full_fixture(tmp_path, monkeypatch, status)
    a['pilot_go_no_go'] = pilot_record(tmp_path, m, terminals)
    ap = tmp_path/'full.json'; c.new_json(ap, a)
    with pytest.raises(c.CampaignFatal, match='Pilot NO_GO'):
        module(3, 'manifest').authorize(mp, ap, 'FULL')


def test_v3_full_success_requires_separate_explicit_go(tmp_path, monkeypatch):
    c = module(3, 'common'); m, mp, a, terminals = full_fixture(tmp_path, monkeypatch, 'VERIFIED')
    ap = tmp_path/'full-no-go.json'; c.new_json(ap, a)
    with pytest.raises(c.CampaignFatal, match='Pilot GO decision pending'): module(3, 'manifest').authorize(mp, ap, 'FULL')
    a['pilot_go_no_go'] = pilot_record(tmp_path, m, terminals)
    ap = tmp_path/'full-with-go.json'; c.new_json(ap, a)
    assert module(3, 'manifest').authorize(mp, ap, 'FULL')[1]['pilot_go_no_go'] == a['pilot_go_no_go']
    # A successful process flag alone cannot bypass independent reconstruction.
    monkeypatch.setattr(module(3, 'verification'), 'verify_campaign',
                        lambda *_: (_ for _ in ()).throw(c.CampaignFatal('Raw verification rejected')))
    with pytest.raises(c.CampaignFatal, match='Raw verification'): module(3, 'manifest').authorize(mp, ap, 'FULL')


@pytest.mark.parametrize('change', ['pending', 'NO_GO', 'outcomes', 'implementation', 'manifest', 'policy', 'signature'])
def test_v3_go_decision_exact_binding_rejections(tmp_path, change):
    c = module(3, 'common'); gate = module(3, 'pilot_gate'); m, _, _ = campaign_fixture(3, tmp_path)
    terminals = {j: {'status': 'VERIFIED', 'metrics': {'accuracy': 0.0}} for j in m['plan']['pilot_job_ids']}
    a = {'reviewed_pilot_outcomes_sha256': c.digest([terminals[j] for j in m['plan']['pilot_job_ids']])}
    r = c.load(pilot_record(tmp_path, m, terminals)['path'])
    if change == 'pending': r['status'] = 'PENDING'
    elif change == 'NO_GO': r['decision'] = 'NO_GO'
    elif change == 'signature': r['confirmation'] = 'not approved'
    else:
        key = {'outcomes': 'pilot_outcomes_sha256', 'implementation': 'implementation_list_sha256',
               'manifest': 'manifest_sha256', 'policy': 'resource_policy_sha256'}[change]
        r['binding'][key] = '0'*64
    a['pilot_go_no_go'] = ref(c, tmp_path/'modified-go.json', r)
    with pytest.raises(c.CampaignFatal): gate.require_pilot_go(m, a, terminals, m['_manifest_sha256'])


def test_v3_timeout_exception_is_separate_exact_finite_and_not_a_performance_threshold(tmp_path):
    c = module(3, 'common'); gate = module(3, 'pilot_gate'); m, _, _ = campaign_fixture(3, tmp_path)
    terminals = {j: {'status': 'VERIFIED', 'metrics': {'accuracy': 0.0}} for j in m['plan']['pilot_job_ids']}
    # One non-CLEAN timeout leaves successful CLEAN/NOISY pairs in all four families.
    failed = m['plan']['pilot_job_ids'][1]; terminals[failed] = {'status': 'FAILED_TIMEOUT', 'metrics': None}
    a = {'reviewed_pilot_outcomes_sha256': c.digest([terminals[j] for j in m['plan']['pilot_job_ids']])}
    a['pilot_go_no_go'] = pilot_record(tmp_path, m, terminals, name='no-exception.json')
    with pytest.raises(c.CampaignFatal, match='exception pending'): gate.require_pilot_go(m, a, terminals, m['_manifest_sha256'])
    exception = {'status': 'APPROVED_PILOT_TIMEOUT_EXCEPTION', 'researcher_name': 'SYNTHETIC ONLY',
                 'review_date': '2000-01-01', 'confirmation': gate.EXCEPTION_CONFIRMATION,
                 'binding': gate.binding(m, m['_manifest_sha256'], terminals), 'failed_job_ids': [failed],
                 'permitted_full_job_ids': [j['job_id'] for j in m['plan']['learning']],
                 'scientific_attrition_justification': 'SYNTHETIC ONLY',
                 'missing_metrics_and_complete_pair_denominators_acknowledged': True, 'no_retry': True}
    e = ref(c, tmp_path/'exception.json', exception)
    a['pilot_go_no_go'] = pilot_record(tmp_path, m, terminals, name='with-exception.json', exception=e)
    assert gate.require_pilot_go(m, a, terminals, m['_manifest_sha256'])['timeout_exceptions'] == 1
    exception['failed_job_ids'] = []
    e = ref(c, tmp_path/'bad-exception.json', exception)
    a['pilot_go_no_go'] = pilot_record(tmp_path, m, terminals, name='bad-go.json', exception=e)
    with pytest.raises(c.CampaignFatal): gate.require_pilot_go(m, a, terminals, m['_manifest_sha256'])


def preparation_fixture(tmp_path, monkeypatch):
    """Real preparation authority, journal and host-session CLI; no actual source or OS operations."""
    c = module(3, 'common'); prep = module(3, 'preparation'); mf = module(3, 'manifest')
    subjects = [{'canonical_identity': 'QuixBugs/synthetic-'+str(i), 'benchmark_family': 'QuixBugs',
                 'rank_in_family': i} for i in (1, 2)]
    frame = ref(c, tmp_path/'ranked.json', {'ranked_candidates': {'QuixBugs': subjects}})
    universe = ref(c, tmp_path/'universe.json', {'SYNTHETIC_ONLY': True})
    for mod in (prep, mf):
        monkeypatch.setattr(mod, 'RANKED', Path(frame['path'])); monkeypatch.setattr(mod, 'RANKED_SHA', frame['sha256'])
    monkeypatch.setattr(prep, 'UNIVERSE', Path(universe['path'])); monkeypatch.setattr(prep, 'UNIVERSE_SHA', universe['sha256'])
    monkeypatch.setattr(prep, 'ROOT', tmp_path)
    # Only real source proof is replaced. The rest of authorize(), including personal approvals,
    # implementation, frame, ranks, resources, namespace and session scope, remains active.
    monkeypatch.setattr(prep, 'source_gate', lambda *_: True)
    p = policy(); python = str(c.ROOT/'.venv/bin/python'); (tmp_path/'data').mkdir()
    m = {'schema': 'full-rq1-preparation-batch-v3', 'phase': 'VALIDATION', 'subjects': subjects,
         'candidate_frame_sha256': universe['sha256'], 'ranked_metadata_sha256': frame['sha256'],
         'plan': prep.make_plan('VALIDATION', subjects), 'python_path': python, 'dependencies': {python: c.sha(python)},
         'implementation_sha256': c.implementation(), 'resource_policy': ref(c, tmp_path/'policy.json', p),
         'output_root': str(tmp_path/'data/full-rq1-campaign-preparation-synthetic-v3'),
         'host_readiness_root': str(tmp_path/'readiness'), 'host_binding': prep.host_binding()}
    mp = tmp_path/'manifest.json'; c.new_json(mp, m)
    m = dict(m, _manifest_path=str(mp), _manifest_sha256=c.sha(mp))
    calls = []; host_calls = []
    from test_full_rq1_campaign_v2 import fake_host_snapshot
    host = module(3, 'host'); session = module(3, 'host_session')
    def snapshot(*_):
        host_calls.append('fresh-readback')
        snap = fake_host_snapshot(m['host_binding'], p)
        for k in ('uid', 'service_owner_uid', 'fixture_owner_uid'): snap[k] = m['host_binding']['service_uid']
        return snap
    monkeypatch.setattr(host, 'prepare', snapshot)
    monkeypatch.setattr(host, 'finish', lambda *_: host_calls.append('empty-cleanup'))
    monkeypatch.setattr(host.checked, '_service_only', lambda *_: host_calls.append('live-service-checked'))
    monkeypatch.setattr(session, 'controller_limit', lambda *_: host_calls.append('controller-limit'))
    for k, v in dict(p['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C').items():
        monkeypatch.setenv(k, v)
    class SyntheticExecutor:
        def __init__(self, *_): pass
        def __call__(self, job, folder):
            calls.append(job['job_id']); c.new_json(folder/'synthetic_raw.json', {'not_scientific': True, 'job': job})
            return {'status': 'FAILED_COLLECTION', 'metrics': None, 'failure': {'source_outcome': 'INVALID_INPUT', 'stage': 'SYNTHETIC_ONLY'}}
    monkeypatch.setattr(prep, 'PreparationExecutor', SyntheticExecutor)
    def authorize_session(name, limit=1):
        a = module(3, 'builder').authorization_template(c.load(mp), mp)
        a.update(status='APPROVED_PREPARATION_BATCH', researcher_name='SYNTHETIC ONLY', review_date='2000-01-01',
                 confirmation=a['required_confirmation'], host_setup_authorized=True, session_id=name,
                 session_job_limit=limit, session_wall_seconds=limit*10)
        path = tmp_path/(name+'.json'); c.new_json(path, a)
        return a, path
    def invoke(ap, rp=None, mode=None):
        argv = ['--kind', 'preparation', '--mode', mode or ('check-and-resume' if rp else 'check-and-run'),
                '--manifest', str(mp), '--authorization', str(ap)]
        if rp: argv += ['--resume-authorization', str(rp)]
        return session.main(argv)
    return c, prep, m, mp, p, calls, host_calls, authorize_session, invoke


def test_v3_partial_preparation_resumes_through_real_host_session_without_retry(tmp_path, monkeypatch):
    c, prep, m, mp, p, calls, host_calls, approve, invoke = preparation_fixture(tmp_path, monkeypatch)
    a1, ap1 = approve('session-first')
    assert invoke(ap1) == 0 and len(calls) == 1
    root = Path(m['output_root']); first = root/'runs'/calls[0]; before = c.inventory(first)
    prior_receipt = c.sha(Path(m['host_readiness_root'])/'session-first.json')
    a2, ap2 = approve('session-resume'); record = resume_record(3, m, a2)
    rp = tmp_path/'resume.json'; c.new_json(rp, record)
    assert invoke(ap2, rp) == 0
    assert len(calls) == len(set(calls)) == 2 and c.inventory(first) == before
    assert c.sha(Path(m['host_readiness_root'])/'session-first.json') == prior_receipt
    new_receipt = c.load(Path(m['host_readiness_root'])/'session-resume.json')
    assert new_receipt['resume_authorization_sha256'] == c.sha(rp)
    assert host_calls.count('fresh-readback') == host_calls.count('empty-cleanup') == 2
    assert host_calls.count('live-service-checked') == 2
    assert len(module(3, 'ledger').audit_ledger(m, root)['terminal']) == 2
    # Independent failure reconciliation uses the actual preparation verifier and raw inventory.
    assert prep.verify_batch(mp, ap2)['outcomes'] == {'FAILED_COLLECTION': 2}
    after = c.inventory(root)
    assert invoke(ap2, rp) == 2 and c.inventory(root) == after  # session/namespace never overwritten


@pytest.mark.parametrize('change', ['checkpoint', 'manifest', 'retries', 'session', 'personal', 'missing', 'damaged_raw', 'active_writer'])
def test_v3_preparation_resume_rejections_precede_host_or_workload(tmp_path, monkeypatch, change):
    c, prep, m, mp, p, calls, host_calls, approve, invoke = preparation_fixture(tmp_path, monkeypatch)
    _, ap1 = approve('session-first'); assert invoke(ap1) == 0
    a2, ap2 = approve('session-second'); record = resume_record(3, m, a2)
    held = None
    if change == 'checkpoint': record['checkpoint_sha256'] = '0'*64
    elif change == 'manifest': record['manifest_sha256'] = '0'*64
    elif change == 'retries': record['permitted_remaining_job_ids'].insert(0, calls[0])
    elif change == 'session': record['session_id'] = 'session-first'
    elif change == 'personal': record['researcher_name'] = 'OTHER'
    elif change == 'damaged_raw': (Path(m['output_root'])/'runs'/calls[0]/'synthetic_raw.json').write_text('{}')
    elif change == 'active_writer': held = module(3, 'ledger').Ledger(Path(m['output_root'])/'outcomes.jsonl')
    rp = tmp_path/'resume.json'; c.new_json(rp, record)
    before = c.inventory(Path(m['output_root'])); old_hosts = list(host_calls)
    try:
        assert invoke(ap2, None if change == 'missing' else rp, mode='check-and-resume') == 2
        assert host_calls == old_hosts and len(calls) == 1 and c.inventory(Path(m['output_root'])) == before
    finally:
        if held: held.close()


@pytest.mark.parametrize('failure', ['exception', 'wrong_limits'])
def test_v3_resume_readback_failure_does_not_launch_next_job(tmp_path, monkeypatch, failure):
    c, prep, m, mp, p, calls, host_calls, approve, invoke = preparation_fixture(tmp_path, monkeypatch)
    _, ap1 = approve('session-first'); assert invoke(ap1) == 0
    a2, ap2 = approve('session-second'); rp = tmp_path/'resume.json'; c.new_json(rp, resume_record(3, m, a2))
    host = module(3, 'host')
    if failure == 'exception':
        monkeypatch.setattr(host, 'prepare', lambda *_: (_ for _ in ()).throw(c.CampaignFatal('SYNTHETIC isolation rejected')))
    else:
        good = host.prepare
        def bad(*args):
            snap = good(*args); snap['fixture_pids_max'] = 31; return snap
        monkeypatch.setattr(host, 'prepare', bad)
    before = c.inventory(Path(m['output_root']))
    assert invoke(ap2, rp) == 2 and len(calls) == 1 and c.inventory(Path(m['output_root'])) == before
    assert not (Path(m['host_readiness_root'])/'session-second.json').exists()


def test_v3_resume_checkpoint_is_rechecked_after_fresh_host_readiness(tmp_path, monkeypatch):
    c, prep, m, mp, p, calls, host_calls, approve, invoke = preparation_fixture(tmp_path, monkeypatch)
    _, ap1 = approve('session-first'); assert invoke(ap1) == 0
    a2, ap2 = approve('session-second'); rp = tmp_path/'resume.json'; c.new_json(rp, resume_record(3, m, a2))
    root = Path(m['output_root']); host = module(3, 'host')
    def checkpoint_changed(*_):
        ledger = module(3, 'ledger').Ledger(root/'outcomes.jsonl')
        ledger.append('SYNTHETIC_EXTERNAL_CHANGE', reason='test checkpoint recheck'); ledger.close()
    monkeypatch.setattr(host, 'finish', checkpoint_changed)
    assert invoke(ap2, rp) == 2 and len(calls) == 1
    assert not (root/'sessions'/'session-second').exists()


def test_v3_stranded_started_job_is_not_retried_on_authorized_resume(tmp_path, monkeypatch):
    c, prep, m, mp, p, calls, host_calls, approve, invoke = preparation_fixture(tmp_path, monkeypatch)
    a1, ap1 = approve('session-first'); root = Path(m['output_root']); root.mkdir()
    c.new_json(root/'campaign.json', {'manifest_sha256': c.sha(mp), 'initial_authorization_sha256': c.sha(ap1)})
    first = m['plan']['preparation'][0]; folder = root/'runs'/first['job_id']; folder.mkdir(parents=True)
    c.new_json(folder/'partial.json', {'external_interruption': True})
    ledger = module(3, 'ledger').Ledger(root/'outcomes.jsonl')
    ledger.append('START', job_id=first['job_id'], job=first, session_id='session-first'); ledger.close()
    before = c.inventory(folder)
    a2, ap2 = approve('session-new'); rp = tmp_path/'resume.json'; c.new_json(rp, resume_record(3, m, a2))
    assert invoke(ap2, rp) == 0
    assert calls == [m['plan']['preparation'][1]['job_id']] and c.inventory(folder) == before
    check = module(3, 'ledger').audit_ledger(m, root)
    assert check['terminal'][first['job_id']]['status'] == 'INTERRUPTED_UNVERIFIED'


def test_v3_execution_paths_do_not_dispatch_v2_and_old_bindings_cannot_authorize(tmp_path):
    import ast
    c = module(3, 'common')
    for path in c.PACKAGE.glob('*.py'):
        text = path.read_text(); ast.parse(text)
        assert 'tools.full_rq1_campaign_v2' not in text
    old = c.load(c.ROOT/'assessments/full-rq1-campaign-readiness-v2-20261110/VALIDATION_BATCH_MANIFEST_PENDING.json')
    assert old['schema'] != 'full-rq1-preparation-batch-v3' and old['implementation_sha256'] != c.implementation()
    with pytest.raises(c.CampaignFatal, match='implementation/phase'):
        module(3, 'preparation').verify_authority(old, {}, '0'*64, 'VALIDATION', policy())
