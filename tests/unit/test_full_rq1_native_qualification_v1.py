"""Twenty fixed SYNTHETIC cases. Written under implementation-only permission.

No real source modules, canonical inventory, native learner, subprocess, compiler,
cgroup or network are used. Every source/evidence fixture is a temporary text file.
These assertions have NOT been executed at preparation time.
"""
import copy
import json
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3_native_qualification_v1 import core as c
from tools.full_rq1_campaign_v3_native_qualification_v1 import contracts as k
from tools.full_rq1_campaign_v3_native_qualification_v1 import support as s
from tools.full_rq1_campaign_v3_native_qualification_v1 import validation as v
from tools.full_rq1_campaign_v3_native_qualification_v1 import review as r
from tools.full_rq1_campaign_v3_native_qualification_v1 import evidence as e


@pytest.fixture
def tmp_path(tmp_path_factory, request):
    # Avoid pytest's convenience "current" symlinks in immutable evidence.
    return tmp_path_factory.mktemp(request.node.name, numbered=False)


def _ref(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) if not isinstance(value, str) else value)
    return {'path': str(path), 'sha256': c.sha(path)}


def _review(value, status):
    return {'status': status, 'binding_sha256': c.digest(value),
            'researcher_name': 'SYNTHETIC REVIEW FIXTURE', 'review_date': '2000-01-01',
            'confirmation': 'Synthetic fixture only; not real researcher approval.'}


def _fixture(tmp_path):
    buggy = _ref(tmp_path/'buggy.py', '# SYNTHETIC DATA, NEVER IMPORTED\n')
    golden = _ref(tmp_path/'golden.py', '# SYNTHETIC REFERENCE DATA, NEVER IMPORTED\n')
    suite = _ref(tmp_path/'suite.json', [[["aa"], False]])
    upstream = [_ref(tmp_path/'upstream'/name, '# SYNTHETIC ROUTE DATA, NEVER EXECUTED\n')
                for name in s.REQUIRED_NATIVE_FILES]
    deps = _ref(tmp_path/'dependencies.json', {buggy['path']: buggy['sha256'], golden['path']: golden['sha256']})
    execution = _ref(tmp_path/'execution.json', {'upstream_sha256': {x['path']: x['sha256'] for x in upstream},
                    'dependency_inventory': deps, 'original_suite_path': suite['path'],
                    'original_suite_sha256': suite['sha256'], 'exclusions_sha256': c.digest(_exclusions())})
    contract = {'canonical_identity': 'QuixBugs/synthetic', 'family': 'QuixBugs', 'rank': 1,
                'sources': {'buggy': buggy, 'golden': golden}, 'suite': suite,
                'execution_binding': execution, 'output_contract': 'PYTHON_BOOL', 'source_guards': {},
                'domain': {'transport': 'PYTHON_TYPED_JSON', 'components': [
                    {'min_length': 0, 'max_length': 20, 'alphabet': 'abR _-n()', 'first_alphabet': 'abR _-n()'}]}}
    route_map = _ref(tmp_path/'routes.json', {'upstream_sha256': {x['path']: x['sha256'] for x in upstream},
                     'routes': {name: [{'path': upstream[0]['path'], 'line_start': 1, 'line_end': 1}]
                                for name in s.ROUTES}})
    boxes = [[{'alphabet': 'abR', 'min_length': 0, 'max_length': 20}]]
    proof = _ref(tmp_path/'proof.txt', 'SYNTHETIC PROOF PLACEHOLDER; NOT A REAL NATIVE SUPPORT CLAIM')
    cert = {'schema': 'native-query-support-certificate-v1', 'contract_sha256': c.digest(contract),
            'upstream_files': upstream, 'route_map': route_map,
            'routes': {name: copy.deepcopy(boxes) for name in s.ROUTES}, 'language': boxes,
            'scope': {'base_seeds': c.SEEDS, 'arms': c.ARMS, 'seed_basis': 'ALL_ORIGINAL_PERMITTED_FAILING_SEEDS'},
            'proof': proof, 'obligations': {name: 'Synthetic proof scope only' for name in s.OBLIGATIONS}}
    review = _review(cert, 'APPROVED_NATIVE_SUPPORT_CERTIFICATE_ONLY')
    review.update(proof_sha256=proof['sha256'], coverage_is_independently_reviewed=True)
    row = {'canonical_identity': contract['canonical_identity'], 'rank_in_family': 1,
           'buggy_program_path': buggy['path'], 'buggy_sha256': buggy['sha256'],
           'golden_program_path': golden['path'], 'golden_sha256': golden['sha256'],
           'original_test_suite_path': suite['path'], 'original_test_suite_sha256': suite['sha256']}
    return contract, cert, review, row


def _proposals(count=70):
    return [{'proposal_index': i, 'input': ['_' + format(i, '07b').replace('0', 'a').replace('1', 'b')]}
            for i in range(count)]


def _exclusions():
    return {name: [c.input_identity(['aa'])] for name in ('original', 'training', 'prescan', 'protected')}


def _records(tmp_path, plan, contract, pass_count=48):
    records = []
    for index, row in enumerate(plan['planned']):
        raw = _ref(tmp_path/f'raw-{index}.json', {'contract_sha256': c.digest(contract),
                   'input_sha256': row['input_sha256'], 'source_sha256':
                   {name: x['sha256'] for name, x in contract['sources'].items()},
                   'results': {'buggy': {'outcome': 'DEFINED', 'value': index < pass_count},
                               'golden': {'outcome': 'DEFINED', 'value': True}}})
        records.append({'proposal_index': row['proposal_index'], 'input_sha256': row['input_sha256'], 'raw': raw})
    return records


def test_01_ranking_replay():
    rows = [{'canonical_identity': 'QuixBugs/b', 'rank_in_family': 2},
            {'canonical_identity': 'Codeflaws/a', 'rank_in_family': 1}]
    assert [x['canonical_identity'] for x in r.ranked_rows(rows)] == ['Codeflaws/a', 'QuixBugs/b']
    with pytest.raises(c.CampaignFatal):
        r.ranked_rows(rows + [rows[0]])


def test_02_unresolved_predecessor_blocks(tmp_path):
    rows = [{'canonical_identity': 'QuixBugs/a', 'rank_in_family': 1},
            {'canonical_identity': 'QuixBugs/b', 'rank_in_family': 2}]
    decision = {'canonical_identity': 'QuixBugs/b', 'status': 'QUALIFICATION_SUPPORTED',
                'reason': 'Synthetic evidence only', 'canonical_row_sha256': c.digest(rows[1])}
    decision['researcher_review'] = _review(decision, 'APPROVED_RANKED_DISPOSITION_ONLY')
    ref = _ref(tmp_path/'decision.json', decision)
    result = r.frontier(rows, {'QuixBugs/b': {'status': 'QUALIFICATION_SUPPORTED', 'evidence': ref}})
    assert result[1]['lower_rank_blocked'] and not result[1]['may_propose_for_separate_review']
    assert not any(x['cohort_selected'] for x in result)


def test_03_changed_source_rejected(tmp_path):
    contract, _, _, row = _fixture(tmp_path)
    Path(contract['sources']['buggy']['path']).write_text('CHANGED')
    with pytest.raises(c.CampaignFatal):
        r.review_candidate(row)


def test_04_changed_suite_rejected(tmp_path):
    contract, _, _, row = _fixture(tmp_path)
    Path(contract['suite']['path']).write_text('CHANGED')
    with pytest.raises(c.CampaignFatal):
        r.review_candidate(row)


def test_05_whitespace_token_reader_rejected(tmp_path):
    contract, _, _, _ = _fixture(tmp_path)
    contract.update(output_contract='C_FULL_STDOUT_UTF8', source_guards={
        'scanf_s_requires_token': True, 'scanf_s_buffer_bytes': 4})
    contract['domain']['transport'] = 'GNU_ECHO_LITERAL_EQUIVALENT'
    assert not k.source_value_allowed([' '], contract)
    assert not k.source_value_allowed([''], contract)


def test_06_synthetic_line_contract_not_definedness_proof(tmp_path):
    contract, _, _, row = _fixture(tmp_path)
    contract['output_contract'] = 'C_FULL_STDOUT_UTF8'
    contract['family'] = 'Codeflaws'
    contract['canonical_identity'] = 'Codeflaws/synthetic'
    contract['domain']['transport'] = 'GNU_ECHO_LITERAL_EQUIVALENT'
    assert k.source_value_allowed([' '], contract)
    assert k.source_value_allowed([''], contract)
    assert k.verify_contract(contract)['source_definedness_proven'] is False
    assert r.review_candidate(row)['status'] == 'PENDING_EVIDENCE'
    assert r.review_candidate(row)['execution_eligible'] is False


def test_07_echo_option_and_eof_contract(tmp_path):
    contract, _, _, _ = _fixture(tmp_path)
    contract['domain']['transport'] = 'GNU_ECHO_LITERAL_EQUIVALENT'
    assert not k.source_value_allowed(['-n'], contract)
    assert k.source_value_allowed(['a-n'], contract)
    assert not k.source_value_allowed(['a\n'], contract)


def test_08_buffer_length_arithmetic_bounds(tmp_path):
    contract, _, _, _ = _fixture(tmp_path)
    contract['source_guards'] = {'scanf_s_requires_token': True, 'scanf_s_buffer_bytes': 4}
    assert k.source_value_allowed(['aaa'], contract)
    assert not k.source_value_allowed(['aaaa'], contract)
    bad = [[{'alphabet': 'a', 'min_length': 0, 'max_length': 1000001}]]
    with pytest.raises(c.CampaignFatal):
        s.contains(['a'], bad)


def test_09_tuple_underscore_and_arity(tmp_path):
    contract, _, _, _ = _fixture(tmp_path)
    contract['domain']['components'] *= 2
    assert not k.source_value_allowed(['aa'], contract)
    assert not k.source_value_allowed(['a_a', 'b'], contract)
    assert k.source_value_allowed(['aa', 'b'], contract)


def test_10_strict_boolean_not_integer(tmp_path):
    contract, _, _, _ = _fixture(tmp_path)
    pair = {'buggy': {'outcome': 'DEFINED', 'value': 1}, 'golden': {'outcome': 'DEFINED', 'value': True}}
    with pytest.raises(c.CampaignFatal):
        k.label_pair(pair, contract)
    ivp = copy.deepcopy(contract)
    ivp['canonical_identity'] = 'QuixBugs/is_valid_parenthesization'
    ivp['output_contract'] = 'PYTHON_INT'
    with pytest.raises(c.CampaignFatal):
        k.verify_contract(ivp)
    pair['buggy']['value'] = False
    assert k.label_pair(pair, contract) == 'FAIL'
    pair['buggy'] = {'outcome': 'CRASH'}
    assert k.label_pair(pair, contract) is None
    pair['buggy']['label'] = 'FAIL'
    with pytest.raises(c.CampaignFatal):
        k.label_pair(pair, contract)


def test_11_exact_reference_string_and_integer_contract(tmp_path):
    contract, _, _, _ = _fixture(tmp_path)
    contract['output_contract'] = 'PYTHON_STRING'
    assert k.label_pair({'buggy': {'outcome': 'DEFINED', 'value': 'ac'},
                         'golden': {'outcome': 'DEFINED', 'value': 'ab'}}, contract) == 'FAIL'
    contract['output_contract'] = 'PYTHON_INT'
    assert k.label_pair({'buggy': {'outcome': 'DEFINED', 'value': 2},
                         'golden': {'outcome': 'DEFINED', 'value': 2}}, contract) == 'PASS'
    with pytest.raises(c.CampaignFatal):
        k.label_pair({'buggy': {'outcome': 'DEFINED', 'value': True},
                      'golden': {'outcome': 'DEFINED', 'value': 1}}, contract)


def test_12_every_native_route_and_review_required(tmp_path):
    contract, cert, review, _ = _fixture(tmp_path)
    assert s.verify_certificate(cert, contract, review)['status'] == 'REVIEWED_SUPPORT_BOUND'
    with pytest.raises(c.CampaignFatal):
        s.verify_certificate(cert, contract, None)
    del cert['routes']['secondary_minimization']
    with pytest.raises(c.CampaignFatal):
        s.verify_certificate(cert, contract, review)


def test_13_character_fuzz_r_excluded_and_guarded(tmp_path):
    contract, cert, review, _ = _fixture(tmp_path)
    proposals = [{'proposal_index': 0, 'input': ['R']}, {'proposal_index': 1, 'input': ['_a']}]
    plan = v.plan_first64(proposals, contract, cert, review, _exclusions())
    assert plan['decisions'][0]['decision'] == 'NATIVE_QUERY_SUPPORT'
    assert len(plan['planned']) == 1
    with pytest.raises(c.CampaignFatal, match='UNFORESEEN_VALIDATION_COLLISION'):
        v.guard_query(['R'], [c.input_identity(['R'])])


def test_14_multichar_hsc_secondary_support(tmp_path):
    contract, cert, review, _ = _fixture(tmp_path)
    assert s.contains(['aRba'], cert['language'])
    cert['routes']['hsc_concatenation'][0][0]['max_length'] = 21
    with pytest.raises(c.CampaignFatal):
        s.verify_certificate(cert, contract, review)


def test_15_label_blind_plan_and_stale_certificate(tmp_path):
    contract, cert, review, _ = _fixture(tmp_path)
    p = _proposals(2)
    p[0]['label'] = 'PASS'
    with pytest.raises(c.CampaignFatal):
        v.plan_first64(p, contract, cert, review, _exclusions())
    contract['domain']['components'][0]['max_length'] = 19
    with pytest.raises(c.CampaignFatal):
        s.verify_certificate(cert, contract, review)


def test_16_identical_validation_all_arms_seeds(tmp_path):
    contract, cert, review, _ = _fixture(tmp_path)
    plan = v.plan_first64(_proposals(), contract, cert, review, _exclusions())
    records = _records(tmp_path, plan, contract)
    freeze = v.reconcile_records(plan, records, contract)
    bindings = {(arm, seed): copy.deepcopy(freeze) for arm in c.ARMS for seed in c.SEEDS}
    opaque = v.paired_validation_binding(bindings)
    assert len(opaque['validation_input_sha256']) == 64
    assert 'rows' not in opaque and 'label' not in opaque
    bindings[('NOISY_20', 101)]['rows'][0]['label'] = 'FAIL'
    with pytest.raises(c.CampaignFatal):
        v.paired_validation_binding(bindings)


def test_17_first64_adequacy_no_refill_and_raw_reconstruction(tmp_path):
    contract, cert, review, _ = _fixture(tmp_path)
    proposals = _proposals()
    proposals[0]['input'] = ['aa']
    ex = _exclusions()
    plan = v.plan_first64(proposals, contract, cert, review, ex)
    assert len(plan['planned']) == 64 and plan['planned'][0]['proposal_index'] == 1
    records = _records(tmp_path, plan, contract, pass_count=62)
    freeze = v.reconcile_records(plan, records, contract)
    assert freeze['status'] == 'FAILED_VALIDATION_ADEQUACY' and freeze['label_counts'] == {'PASS': 62, 'FAIL': 2}
    assert v.verify_freeze(plan, records, contract, freeze, proposals, cert, review, ex)['physical_execution_verified'] is False
    with pytest.raises(c.CampaignFatal):
        v.reconcile_records(plan, records + [records[-1]], contract)
    altered = copy.deepcopy(freeze); altered['label_counts']['FAIL'] = 5
    with pytest.raises(c.CampaignFatal):
        v.verify_freeze(plan, records, contract, altered, proposals, cert, review, ex)


def test_18_queries_cache_noise_invalid_protected():
    key = c.input_identity(['synthetic'])
    first = dict(input_sha256=key, outcome='DEFINED', cached=False, truth='PASS', answer='FAIL',
                 noise_flipped=True, protected=False)
    cached = dict(first, cached=True, noise_flipped=False)
    invalid = dict(first, input_sha256=c.input_identity(['invalid']), outcome='TIMEOUT', truth=None,
                   answer=None, noise_flipped=False)
    counts = e.query_accounting([first, cached, invalid])
    assert counts == {'logical_queries': 3, 'cached_queries': 1, 'new_trusted_labels': 1,
                      'new_noise_flips': 1, 'unlabelled': 1}
    with pytest.raises(c.CampaignFatal):
        e.query_accounting([dict(first, protected=True)])
    with pytest.raises(c.CampaignFatal):
        e.query_accounting([first, dict(cached, answer='PASS')])


def test_19_immutable_evidence_checkpoint_no_retry(tmp_path, monkeypatch):
    manifest = _ref(tmp_path/'manifest.json', {'synthetic': True})
    output = tmp_path/'new-only'
    e.seal_report(output, manifest, {'status': 'FAILED'})
    assert e.verify_report(output, manifest)['result']['status'] == 'FAILED'
    with pytest.raises(FileExistsError):
        e.seal_report(output, manifest, {})
    (output/'result.json').write_text('{}')
    with pytest.raises(c.CampaignFatal):
        e.verify_report(output, manifest)
    cp = {'a': 'FAILED', 'b': 'VERIFIED'}
    with pytest.raises(c.CampaignFatal):
        e.remaining_after_checkpoint(['a', 'b', 'c'], cp)
    review = _review(cp, 'APPROVED_CHECKPOINT_RESUME_ONLY'); review['remaining_job_ids'] = ['c']
    assert e.remaining_after_checkpoint(['a', 'b', 'c'], cp, review) == ['c']
    # Host controls are mocked: no real systemctl, resource changes or cgroup access.
    from tools.full_rq1_campaign_v3_native_qualification_v1 import synthetic_runner as runner
    pending = _ref(tmp_path/'pending-auth.json', {'manifest': manifest, 'status': 'PENDING'})
    with pytest.raises(c.CampaignFatal):
        runner.authorize(pending['path'])
    group = '/system.slice/synthetic.service'
    policy = {'aggregate_memory_bytes': 2147483648, 'aggregate_swap_bytes': 0,
              'maximum_processes': 32, 'address_space_bytes': 1610612736,
              'cpu_soft_seconds': 900, 'cpu_hard_seconds': 901, 'file_cap_bytes': 67108864}
    props = dict(ControlGroup=group, User='12345', MemoryMax='2147483648', MemorySwapMax='0',
                 TasksMax='32', KillMode='control-group', SendSIGKILL='yes',
                 ProtectControlGroups='yes', NoNewPrivileges='yes')
    contents = {'/proc/self/cgroup': '0::'+group, '/sys/fs/cgroup'+group+'/memory.max': '2147483648',
                '/sys/fs/cgroup'+group+'/memory.swap.max': '0',
                '/sys/fs/cgroup'+group+'/pids.max': '32',
                '/sys/fs/cgroup'+group+'/cgroup.procs': str(runner.os.getpid()),
                '/sys/fs/cgroup'+group+'/cgroup.events': 'populated 1'}
    class FakePath:
        def __init__(self, value): self.value = value
        def __truediv__(self, value): return FakePath(self.value+'/'+value)
        def read_text(self): return contents[self.value]
    limits = {runner.resource.RLIMIT_AS: (1610612736, 1610612736),
              runner.resource.RLIMIT_CPU: (900, 901), runner.resource.RLIMIT_FSIZE: (67108864, 67108864)}
    with monkeypatch.context() as patch:
        patch.setattr(runner, 'Path', FakePath)
        patch.setattr(runner.os, 'getuid', lambda: 12345)
        patch.setattr(runner.resource, 'getrlimit', lambda name: limits[name])
        patch.setattr(runner.subprocess, 'check_output', lambda *a, **kw:
                      '\n'.join(k+'='+v for k, v in props.items()))
        manifest = dict(uid=12345, user='SYNTHETIC', service_unit='synthetic.service')
        assert runner.host_readback(manifest, policy)['control_group'] == group
        contents['/sys/fs/cgroup'+group+'/memory.swap.max'] = '1'
        with pytest.raises(c.CampaignFatal):
            runner.host_readback(manifest, policy)


def test_20_historical_equivalence_and_pilot_no_go():
    fields = ('canonical_identity', 'configuration_sha256', 'protected_input_sha256',
              'source_reference_execution_sha256', 'training_sha256', 'validation_sha256',
              'learner_and_imports_sha256', 'noise_and_rng_sha256', 'arm', 'seed',
              'resource_policy_sha256', 'metrics_and_evaluator_sha256')
    original = {key: 'SYNTHETIC' for key in fields}
    assert r.historical_equivalence(original, original)['historical_reuse_authorized'] is False
    changed = dict(original, validation_sha256='CHANGED')
    assert r.historical_equivalence(original, changed)['differences'] == ['validation_sha256']
    runs = [{'family': 'QuixBugs', 'arm': arm, 'status': 'VERIFIED'} for arm in c.ARMS]
    assert e.pilot_coverage(runs, ['QuixBugs'])['pilot_go_authorized'] is False
    runs[0]['status'] = 'FAILED'
    assert e.pilot_coverage(runs, ['QuixBugs'])['status'] == 'NO_GO'
