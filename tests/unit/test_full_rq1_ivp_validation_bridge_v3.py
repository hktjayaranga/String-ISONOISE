"""Thirty frozen synthetic cases, unexecuted at implementation freeze.

No benchmark import/call, real generator replay, shell, compiler or cgroup mutation.
Synthetic strings are fixtures, never prospective IVP proposal records.
"""
import sys
from pathlib import Path
import copy
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
import pytest
from tools.full_rq1_campaign_v3.common import CampaignFatal, new_json
from tools.full_rq1_ivp_validation_bridge_v3 import gate, planning, collection, verify
from tools.full_rq1_campaign_v3_native_qualification_v1.contracts import label_pair
from tools.full_rq1_stage_c3_v1.contract import input_identity
from tools.full_rq1_validation_v4.contract import ContractError


def fixtures(count=256):
    # Synthetic indexed fixture family, not the committed SHA proposal generator.
    return [['(' + ''.join('(' if (i >> k) & 1 else ')' for k in range(9)) + '(' * 185]
            for i in range(count)]


def empty_exclusions():
    return {k: [] for k in ('original', 'training', 'prescan', 'protected')}


def language():
    return [[{'alphabet': '()', 'min_length': 0, 'max_length': 194}]]


def phase_fixture():
    m = {'kind': 'SYNTHETIC', 'output_root': '/tmp/synthetic-only'}
    a = dict(status='APPROVED_SYNTHETIC_VERIFICATION_ONLY', kind='SYNTHETIC',
             manifest_sha256='a'*64, resource_policy_sha256='b'*64,
             confirmation=gate.confirmation('SYNTHETIC', 'a'*64),
             resource_confirmation='I approve resource policy ' + 'b'*64 + ' for IVP SYNTHETIC V3 only.',
             researcher_name='SYNTHETIC FIXTURE', review_date='2000-01-01',
             host_setup_authorized=True, no_automatic_retry=True, output_root=m['output_root'])
    return m, a


def test_manifest_mismatch():
    m, a = phase_fixture()
    with pytest.raises(CampaignFatal): gate.check_approval(a, m, 'c'*64, 'b'*64)


def test_pending_authorization():
    m, a = phase_fixture(); a['status'] = 'PENDING'
    with pytest.raises(CampaignFatal): gate.check_approval(a, m, 'a'*64, 'b'*64)


def test_phase_permission_separation():
    m, a = phase_fixture()
    assert gate.check_approval(a, m, 'a'*64, 'b'*64) is None
    m['kind'] = 'COLLECTION'
    with pytest.raises(CampaignFatal): gate.check_approval(a, m, 'a'*64, 'b'*64)


def test_missing_certificate_review(monkeypatch):
    cert = {'proof': {'sha256': 'd'*64}}
    records = {'certificate': cert, 'contract': {}, 'review': {'confirmation': None}}
    monkeypatch.setattr(gate, 'bound', lambda r: r['path'])
    review = gate.PROOF_PACKAGE / 'SUPPORT_CERTIFICATE_REVIEW_PENDING.json'
    monkeypatch.setattr(gate, 'load', lambda p: records['review'] if p == str(review) else records[p])
    with pytest.raises(CampaignFatal):
        gate.accepted_certificate({'certificate': {'path': 'certificate'}, 'source_contract': {'path': 'contract'},
                                   'certificate_review_path': str(review)})


def test_certificate_file_mismatch(tmp_path):
    f = tmp_path / 'certificate.json'; f.write_text('{}')
    with pytest.raises(CampaignFatal): gate.bound({'path': str(f), 'sha256': '0'*64})


def test_certificate_confirmation_not_self_asserted(monkeypatch):
    records = {'certificate': {'proof': {'sha256': 'd'*64}}, 'contract': {},
               'review': {'confirmation': 'invented', 'proposed_confirmation': 'invented'}}
    monkeypatch.setattr(gate, 'bound', lambda r: r['path'])
    review = gate.PROOF_PACKAGE / 'SUPPORT_CERTIFICATE_REVIEW_PENDING.json'
    monkeypatch.setattr(gate, 'load', lambda p: records['review'] if p == str(review) else records[p])
    with pytest.raises(CampaignFatal):
        gate.accepted_certificate({'certificate': {'path': 'certificate'}, 'source_contract': {'path': 'contract'},
                                   'certificate_review_path': str(review)})


def test_length_boundaries():
    from tools.full_rq1_campaign_v3.domain import valid_input
    assert gate.SOURCE_GUARDS == {}
    assert valid_input(['(' * 195], gate.DOMAIN, gate.SOURCE_GUARDS)
    assert valid_input(['(' * 255], gate.DOMAIN, gate.SOURCE_GUARDS)
    assert not valid_input(['(' * 194], gate.DOMAIN, gate.SOURCE_GUARDS)
    assert not valid_input(['(' * 256], gate.DOMAIN, gate.SOURCE_GUARDS)


def test_alphabet_and_first_character():
    pool = [fixtures()[0]] * 500
    for bad in ([')' * 195], ['(' * 194 + 'R'], ['(' * 194 + '\n']):
        pool[0] = bad
        with pytest.raises(CampaignFatal): planning.select(pool, empty_exclusions(), language())


def test_training_overlap():
    pool = (fixtures() * 2)[:500]; ex = empty_exclusions()
    ex['training'] = [input_identity(pool[0])]
    with pytest.raises(CampaignFatal): planning.select(pool, ex, language())


def test_native_support_overlap():
    pool = (fixtures() * 2)[:500]
    with pytest.raises(CampaignFatal):
        planning.select(pool, empty_exclusions(), [[{'alphabet': '()', 'min_length': 0, 'max_length': 255}]])


def test_deterministic_first256():
    pool = (fixtures() * 2)[:500]
    a = planning.select(pool, empty_exclusions(), language())
    assert a == planning.select(pool, empty_exclusions(), language())
    assert [r['input'] for r in a['planned']] == fixtures()
    assert a['labels_used'] is False and len(a['planned']) == 256


def test_no_class_refill():
    pool = (fixtures() * 2)[:500]
    p = planning.select(pool, empty_exclusions(), language())
    before = copy.deepcopy(p)
    result = planning.outcome(p['planned'], ['PASS'] * 256)
    assert result['status'] == 'INCOMPLETE' and result['reason'] == 'VALIDATION_ADEQUACY'
    assert p == before and result['planned'] == 256


def test_defined_adequacy():
    result = planning.outcome([None] * 256, ['PASS'] * 251 + ['FAIL'] * 5)
    assert result['status'] == 'VALIDATION_VERIFIED_ACCEPTANCE_PENDING'
    assert result['researcher_acceptance'] == 'PENDING'


def test_undefined_after_adequate():
    r = planning.outcome([None] * 256, ['PASS'] * 250 + ['FAIL'] * 5, True)
    assert r['status'] == 'INCOMPLETE' and r['evaluation_metrics'] is None


def test_missing_required_observation():
    r = planning.outcome([None] * 256, ['PASS'] * 20 + ['FAIL'] * 5)
    assert r['status'] == 'INCOMPLETE' and r['defined'] == 25


def test_strict_boolean_raw_contract():
    good = {'outcome': 'DEFINED', 'value': True}
    assert label_pair({'buggy': good, 'golden': dict(good)}, {'output_contract': 'PYTHON_BOOL'}) == 'PASS'
    with pytest.raises(CampaignFatal):
        label_pair({'buggy': dict(good, value=1), 'golden': good}, {'output_contract': 'PYTHON_BOOL'})
    assert label_pair({'buggy': {'outcome': 'TIMEOUT'}, 'golden': good}, {'output_contract': 'PYTHON_BOOL'}) is None


def test_raw_stream_tamper_rejected(tmp_path):
    f = tmp_path / 'stdout.bin'; f.write_bytes(b'x')
    e = tmp_path / 'stderr.bin'; e.write_bytes(b'')
    rec = {'stdout_path': str(f), 'stdout_sha256': '0'*64, 'stdout_bytes': 1,
           'stderr_path': str(e), 'stderr_sha256': hashlib.sha256(b'').hexdigest(), 'stderr_bytes': 0,
           'returncode': 0, 'timed_out': False, 'output_cap_hit': False}
    with pytest.raises(ContractError): verify.stream_record(rec, tmp_path)
    from tools.full_rq1_ivp_validation_bridge_v3.pytest_artifacts import remove_current_links
    scratch = tmp_path / 'unexpected-link-fixture'; scratch.mkdir()
    outside = tmp_path / 'outside-fixture'; outside.mkdir()
    link = scratch / 'unexpectedcurrent'; link.symlink_to(outside)
    try:
        with pytest.raises(CampaignFatal):
            remove_current_links(scratch, {'fixturecurrent': 'fixture0'}, os.getuid())
        assert link.is_symlink() and outside.is_dir()
        assert not (tmp_path / 'pytest_artifacts_before.json').exists()
    finally: link.unlink()  # Test-owned synthetic link only, never historical evidence.


def test_create_only_records(tmp_path):
    path = tmp_path / 'immutable.json'; new_json(path, {'synthetic': True})
    before = path.read_bytes()
    with pytest.raises(FileExistsError): new_json(path, {'synthetic': False})
    assert path.read_bytes() == before
    from tools.full_rq1_ivp_validation_bridge_v3.pytest_artifacts import remove_current_links, verify_current_link_cleanup
    scratch = tmp_path / 'known-link-fixture'; scratch.mkdir()
    target = scratch / 'fixture0'; target.mkdir(); raw = target / 'raw.txt'; raw.write_bytes(b'preserved')
    link = scratch / 'fixturecurrent'; link.symlink_to(target)
    remove_current_links(scratch, {'fixturecurrent': 'fixture0'}, os.getuid())
    checked = verify_current_link_cleanup(scratch, {'fixturecurrent': 'fixture0'}, os.getuid())
    assert checked['links_removed'] == 1 and checked['final_symlinks'] == 0
    assert not link.exists() and raw.read_bytes() == b'preserved' and target.is_dir()


def test_first_undefined_stops_calls():
    seen = []
    def pair(value):
        seen.append(value)
        return {'outcome': 'TIMEOUT'}
    planned = [{'input': ['SYNTHETIC']} for _ in range(256)]
    labels, failed = collection.bounded_pairs(planned, pair, lambda *args: None, float('inf'), lambda: None)
    assert seen == [('SYNTHETIC',)] and labels == [] and failed


def test_mocked_host_session_failure_and_cleanup(tmp_path, monkeypatch):
    m = {'output_root': str(tmp_path / 'attempt'), 'repository_root': str(ROOT),
         'attempt_id': 'SYNTHETIC_ONLY', 'host_binding': {}, 'command': ['SYNTHETIC_ONLY']}
    policy = {'minimum_free_disk_bytes': 0, 'run_wall_seconds': 1, 'maximum_run_evidence_bytes': 1048576}
    mp = tmp_path / 'manifest.json'; ap = tmp_path / 'authorization.json'
    mp.write_text('{}'); ap.write_text('{}')
    monkeypatch.setattr(collection, 'authorize', lambda kind: (m, {}, policy))
    monkeypatch.setattr(collection, 'prepare_controller', lambda *args: None)
    monkeypatch.setattr(collection, 'paths', lambda kind: (mp, ap))
    calls = []
    monkeypatch.setattr(collection.host, 'prepare', lambda *args: {'synthetic': True})
    monkeypatch.setattr(collection.host, 'verify_snapshot', lambda *args: None)
    monkeypatch.setattr(collection.host, 'readback', lambda *args, **kw: {'synthetic': True})
    monkeypatch.setattr(collection.host, 'finish', lambda *args: calls.append('cleaned'))
    monkeypatch.setattr(collection, 'resources', lambda *args: {})
    def never_run(*args): raise RuntimeError('synthetic injected transport failure')
    monkeypatch.setattr(collection, 'run_process', never_run)
    result = collection.execute('SYNTHETIC')
    assert result['status'] == 'INCOMPLETE' and calls == ['cleaned']
    assert json.loads((Path(m['output_root']) / 'host_receipt.json').read_text())['cleanup_verified'] is True
    assert (Path(m['output_root']) / 'file_inventory.json').is_file()


def test_seeded_synthetic_replay():
    from tools.full_rq1_ivp_validation_bridge_v3.replay import proposal
    for index in (0, 31, 499):
        assert planning.generate('0' * 64, index, identity='SYNTHETIC_ONLY') == proposal('0' * 64, index, 'SYNTHETIC_ONLY')


def test_seed_changes_stream():
    assert planning.generate('0' * 64, 0, identity='SYNTHETIC_ONLY') != planning.generate('1' * 64, 0, identity='SYNTHETIC_ONLY')


def test_exact_byte_mapping():
    identity, seed = 'SYNTHETIC_ONLY', '0' * 64
    raw = b''.join(hashlib.sha256(('full-rq1-ivp-validation-256-v1\n' + seed + '\n' + identity + '\n0\n' + str(i)).encode()).digest() for i in range(8))
    n = 195 + raw[0] % 61
    expected = '(' + ''.join('()'[b % 2] for b in raw[2:n + 1])
    assert planning.generate(seed, 0, identity=identity) == [expected]
    # Complete byte range: lengths195..206 have5 preimages, remaining lengths4.
    assert [sum(195 + b % 61 == n for b in range(256)) for n in range(195, 256)] == [5] * 12 + [4] * 49


def test_previous_observation_exclusion():
    pool = fixtures(500); ex = empty_exclusions()
    ex['previously_observed_validation'] = [input_identity(pool[0])]
    p = planning.select(pool, ex, language())
    assert p['decisions'][0]['decision'] == 'EXCLUDED_IDENTITY'
    assert len(p['planned']) == 256 and p['planned'][0]['proposal_index'] == 1
    assert p['planned'][-1]['proposal_index'] == 256 and not p['labels_used']


def test_fixed256_rejects255_defined():
    r = planning.outcome([None] * 256, ['PASS'] * 250 + ['FAIL'] * 5)
    assert r['status'] == 'INCOMPLETE' and r['reason'] == 'UNDEFINED_OR_MISSING_REQUIRED_EXECUTION'


def test_fixed256_four_fail_incomplete():
    r = planning.outcome([None] * 256, ['PASS'] * 252 + ['FAIL'] * 4)
    assert r['status'] == 'INCOMPLETE' and r['reason'] == 'VALIDATION_ADEQUACY'
    assert r['planned'] == r['defined'] == 256


def test_independent_replay_does_not_call_planner(monkeypatch):
    from tools.full_rq1_ivp_validation_bridge_v3 import replay
    seed, identity = '0' * 64, 'SYNTHETIC_ONLY'
    proposals = [planning.generate(seed, i, identity=identity) for i in range(500)]
    ex = dict(empty_exclusions(), previously_observed_validation=[input_identity(proposals[0])])
    expected = dict(planning.select(proposals, ex, language()), seed_hex=seed,
                    generator='full-rq1-ivp-validation-256-v1')
    monkeypatch.setattr(replay, 'accepted_certificate', lambda m: ({'language': language()}, {}, {}, {}))
    monkeypatch.setattr(replay, 'bound', lambda ref: ref['path'])
    monkeypatch.setattr(replay, 'load', lambda path: ex)
    def forbidden(*args, **kwargs): raise AssertionError('Collector generator imported by independent replay')
    monkeypatch.setattr(planning, 'generate', forbidden)
    assert replay.replay_plan({'seed_hex': seed, 'subject': {'canonical_identity': identity},
                              'exclusions': {'path': 'SYNTHETIC_ONLY'}}) == expected


def test_wrong_seed_format():
    for seed in ('', '0' * 63, 'A' * 64, 'x' * 64):
        with pytest.raises(CampaignFatal): planning.generate(seed, 0, identity='SYNTHETIC_ONLY')
    with pytest.raises(CampaignFatal): planning.generate('0' * 64, 500, identity='SYNTHETIC_ONLY')


def test_incomplete_plan_never_calls_sources(tmp_path, monkeypatch):
    m = {'output_root': str(tmp_path / 'attempt'), 'repository_root': str(ROOT),
         'attempt_id': 'SYNTHETIC_ONLY', 'host_binding': {}}
    policy = {'minimum_free_disk_bytes': 0, 'run_wall_seconds': 1, 'maximum_run_evidence_bytes': 1048576}
    mp = tmp_path / 'manifest.json'; ap = tmp_path / 'authorization.json'
    mp.write_text('{}'); ap.write_text('{}')
    monkeypatch.setattr(collection, 'authorize', lambda kind: (m, {}, policy))
    monkeypatch.setattr(collection, 'prepare_controller', lambda *args: None)
    monkeypatch.setattr(collection, 'paths', lambda kind: (mp, ap))
    monkeypatch.setattr(collection.host, 'prepare', lambda *args: {'synthetic': True})
    monkeypatch.setattr(collection.host, 'verify_snapshot', lambda *args: None)
    monkeypatch.setattr(collection.host, 'readback', lambda *args, **kw: {'synthetic': True})
    monkeypatch.setattr(collection.host, 'finish', lambda *args: None)
    def bad_plan(*args): return planning.select((fixtures() * 2)[:500],
        dict(empty_exclusions(), previously_observed_validation=[input_identity(fixtures()[0])]), language())
    def forbidden(*args): raise AssertionError('Source pair constructed after incomplete plan')
    monkeypatch.setattr(collection, 'make_plan', bad_plan)
    monkeypatch.setattr(collection, 'SourcePair', forbidden)
    r = collection.execute('COLLECTION')
    assert r['status'] == 'INCOMPLETE'
    assert not (Path(m['output_root']) / 'source').exists()
    assert (Path(m['output_root']) / 'file_inventory.json').is_file()


def test_plan_commitment_tamper_rejected(tmp_path, monkeypatch):
    root = tmp_path / 'evidence'; root.mkdir()
    (root / 'proposal_plan.json').write_text('{}')
    (root / 'plan_frozen.json').write_text(json.dumps({'plan_sha256': '0' * 64, 'planned': 256,
        'source_calls_started': 0, 'monotonic_seconds': 1.0}))
    monkeypatch.setattr(verify, 'base', lambda kind: ({}, {}, root, {'error': None}))
    monkeypatch.setattr(verify, 'replay_plan', lambda m: {})
    with pytest.raises(CampaignFatal): verify.verify_collection()
