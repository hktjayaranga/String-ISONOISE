"""Disposable-only authorization dispatch tests; no production generation."""
import ast
import json
import subprocess
import tempfile
from pathlib import Path

import pytest

import engineering_v2
import production_v2


def fixture_request(tmp_path, monkeypatch):
    cfg = production_v2.read(production_v2.OUT / 'AUTH_V2_APPROVAL_CONFIGURATION.json')
    decisions = production_v2.read(production_v2.OUT / 'AUTH_V2_APPROVAL_DECISIONS.json')
    approval = {
        'schema_version': '1.0',
        'configuration': cfg,
        'configuration_sha256': production_v2.digest(cfg),
        'decisions': [dict(d, status='APPROVED') for d in decisions],
        'generation_approval': 'APPROVED',
        'researcher': {
            'name': 'DISPOSABLE TEST FIXTURE ONLY',
            'reviewed_on': '2026-11-06',
            'confirmation': production_v2.CONFIRMATION,
        },
    }
    approval_path = tmp_path / 'synthetic_test_approval.json'
    approval_path.write_text(json.dumps(approval))
    plan = production_v2.read(production_v2.OUT / 'production_plan.json')
    target = plan['fresh'][0]
    ident = target['subject']
    source = next(x for x in production_v2.read(production_v2.BASE / 'bound_source_subjects.json')['subjects']
                  if [x['benchmark_family'], x['subject_identifier']] == ident)
    split = next(x for x in production_v2.read(production_v2.BASE / 'bound_splits.json')['subjects']
                 if [x['benchmark_family'], x['subject_identifier']] == ident)
    audit = tmp_path / 'independent_production_audits' / 'auth_test'
    audit.mkdir(parents=True)
    request = dict(subject=source, split=split, output=target['output'],
                   scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',
                   resources=production_v2.POLICY,
                   run_id='disposable-authorization-test-only', compiler=target['compiler'],
                   domain=target['domain'], authorization=str(approval_path),
                   authorization_sha256=production_v2.sha(approval_path),
                   generator_version=production_v2.VERSION, stage_seconds=5,
                   stage='auth_preflight', audit_output=str(audit))
    monkeypatch.setattr(engineering_v2, 'OUT', tmp_path)
    import tools.expanded_v13.resources as resources
    monkeypatch.setattr(resources, 'limits', lambda seconds, policy: resources.validate(policy))
    return request, approval_path, audit


def invoke(tmp_path, request, stage='auth_preflight'):
    path = tmp_path / 'request.json'
    path.write_text(json.dumps(request))
    engineering_v2.worker(path, stage)


def test_real_worker_authorization_dispatch_and_prepare_gate(tmp_path, monkeypatch):
    request, approval, audit = fixture_request(tmp_path, monkeypatch)
    production_v2.authorize(approval)
    assert production_v2.check(approval) == {'status': 'AUTHORIZED_CANDIDATE_GENERATION_ONLY', 'fresh': 89, 'reuse': 9, 'final_execution_authorized': False}
    production_v2.validate_request(request)
    invoke(tmp_path, request)
    result = json.loads((audit / 'auth_preflight_result.json').read_text())
    assert result == {'status': 'PASS', 'result': {'status': 'AUTHORIZED_REQUEST_ONLY_NO_SOURCE_EXECUTION'}}
    invoke(tmp_path, request, 'prepare_disposable')
    prepared = json.loads((audit / 'prepare_disposable_result.json').read_text())
    assert prepared == {'status': 'PASS', 'result': {'status': 'PREPARED_DISPOSABLE_NO_SEMANTIC_EXECUTION'}}
    assert (audit / 'source_receipt.json').exists()
    assert not Path(request['output']).exists()


def test_real_subprocess_worker_launch_stays_disposable(tmp_path, monkeypatch):
    request, _, _ = fixture_request(tmp_path, monkeypatch)
    audit_root = production_v2.OUT / 'independent_production_audits'
    audit_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='auth-v2-test-', dir=audit_root) as scratch:
        request['audit_output'] = scratch
        request_path = tmp_path / 'subprocess_request.json'
        request_path.write_text(json.dumps(request))
        for stage in ('auth_preflight', 'prepare_disposable'):
            run = subprocess.run([str(production_v2.ROOT / '.venv/bin/python'),
                                  str(production_v2.OUT / 'engineering_v2.py'),
                                  str(request_path), stage], capture_output=True, text=True, timeout=60)
            assert run.returncode == 0, run.stderr
            assert json.loads((Path(scratch) / (stage + '_result.json')).read_text())['status'] == 'PASS'
        assert (Path(scratch) / 'source_receipt.json').exists()
    assert not Path(request['output']).exists()


@pytest.mark.parametrize('mutation,expected', [
    ('missing_approval', FileNotFoundError),
    ('wrong_config_hash', ValueError),
    ('unauthorized_subject', (ValueError, StopIteration)),
    ('old_campaign_approval', ValueError),
    ('invalid_output', ValueError),
    ('modified_resources', ValueError),
    ('pending_new_approval', ValueError),
])
def test_worker_rejects_invalid_authorization(tmp_path, monkeypatch, mutation, expected):
    request, approval, _ = fixture_request(tmp_path, monkeypatch)
    if mutation == 'missing_approval':
        request['authorization'] = str(tmp_path / 'missing.json')
    elif mutation == 'wrong_config_hash':
        data = json.loads(approval.read_text()); data['configuration_sha256'] = '0' * 64
        approval.write_text(json.dumps(data)); request['authorization_sha256'] = production_v2.sha(approval)
    elif mutation == 'unauthorized_subject':
        request['subject']['subject_identifier'] = 'outside-frozen-cohort'
    elif mutation == 'old_campaign_approval':
        request['authorization'] = str(production_v2.BASE / 'FINAL_348_RESEARCHER_APPROVAL_PENDING.json')
        request['authorization_sha256'] = production_v2.sha(request['authorization'])
    elif mutation == 'invalid_output':
        request['output'] = str(tmp_path / 'wrong-output')
    elif mutation == 'modified_resources':
        request['resources'] = dict(request['resources'], learning_seconds=601)
    elif mutation == 'pending_new_approval':
        request['authorization'] = str(production_v2.OUT / 'AUTH_V2_RESEARCHER_APPROVAL_PENDING.json')
        request['authorization_sha256'] = production_v2.sha(request['authorization'])
    with pytest.raises(expected):
        invoke(tmp_path, request)


def test_implementation_fingerprint_fails_closed(tmp_path, monkeypatch):
    request, approval, _ = fixture_request(tmp_path, monkeypatch)
    actual_sha = production_v2.sha
    engine = str(production_v2.OUT / 'engineering_v2.py')
    monkeypatch.setattr(production_v2, 'sha', lambda path: '0' * 64 if str(path) == engine else actual_sha(path))
    with pytest.raises(ValueError, match='Bound selection/implementation/resource file changed'):
        invoke(tmp_path, request)


def test_create_only_and_scientific_functions_unchanged(tmp_path, monkeypatch):
    old = ast.parse((production_v2.BASE / 'engineering.py').read_text())
    new = ast.parse((production_v2.OUT / 'engineering_v2.py').read_text())
    for name in ('read_domain', 'guarded', 'build', 'audit'):
        before = next(n for n in old.body if isinstance(n, ast.FunctionDef) and n.name == name)
        after = next(n for n in new.body if isinstance(n, ast.FunctionDef) and n.name == name)
        assert ast.dump(before) == ast.dump(after)
    monkeypatch.setattr(production_v2, 'check', lambda path: {'status': 'TEST_ONLY'})
    monkeypatch.setattr(production_v2, 'OUTPUT', tmp_path)
    with pytest.raises(FileExistsError):
        production_v2.generate(str(tmp_path / 'unused-approval.json'))


def test_nine_package_manifests_preserved():
    plan = production_v2.read(production_v2.OUT / 'production_plan.json')
    assert len(plan['reuse']) == 9
    for package in plan['reuse']:
        assert production_v2.sha(Path(package['package']) / 'package_manifest.json') == package['manifest_sha256']
