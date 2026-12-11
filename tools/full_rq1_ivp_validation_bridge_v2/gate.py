"""Exact phase, certificate and resource gates. Static inspection creates nothing."""
from pathlib import Path
import re
import sys

from tools.full_rq1_campaign_v3.common import load, bound, sha, digest, require, ROOT
from tools.full_rq1_campaign_v3_native_qualification_v1.support import verify_certificate

ASSESSMENT = ROOT / 'assessments/full-rq1-ivp-validation-bridge-v2-20261118'
PROOF_PACKAGE = ROOT / 'assessments/full-rq1-ivp-length-certificate-v1-20261117'
KINDS = ('SYNTHETIC', 'COLLECTION')
DOMAIN = {'transport': 'PYTHON_TYPED_JSON', 'components': [
    {'min_length': 195, 'max_length': 255, 'alphabet': '()', 'first_alphabet': '('}]}
SUBJECT = 'QuixBugs/is_valid_parenthesization'
SOURCE_GUARDS = {}  # Exact pinned PYTHON_TYPED_JSON/PYTHON_BOOL contract; no C scanf guard.


def paths(kind):
    require(kind in KINDS, 'Only two separately authorized phases exist')
    return (ASSESSMENT / (kind + '_MANIFEST_PENDING.json'),
            ASSESSMENT / (kind + '_AUTHORIZATION_PENDING.json'))


def confirmation(kind, manifest_sha):
    return (f'I authorize only the exact IVP {kind} V2 bridge phase bound to manifest '
            f'{manifest_sha}, with private containment, no automatic retry, no other '
            'source execution and no Grammar2Fix learning.')


def check_approval(a, m, manifest_sha, policy_sha):
    status = ('APPROVED_SYNTHETIC_VERIFICATION_ONLY' if m['kind'] == 'SYNTHETIC'
              else 'APPROVED_IVP_LENGTH_VALIDATION_ONLY')
    require(a.get('status') == status and a.get('kind') == m['kind'] and
            a.get('manifest_sha256') == manifest_sha and
            a.get('resource_policy_sha256') == policy_sha and
            a.get('confirmation') == confirmation(m['kind'], manifest_sha) and
            a.get('resource_confirmation') == f'I approve resource policy {policy_sha} for IVP {m["kind"]} V2 only.' and
            type(a.get('researcher_name')) is str and bool(a['researcher_name'].strip()) and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}', a.get('review_date', '')) and
            a.get('host_setup_authorized') is True and a.get('no_automatic_retry') is True and
            a.get('output_root') == m['output_root'], 'Separate exact phase/resource approval required')


def accepted_certificate(m):
    cert = load(bound(m['certificate']))
    contract = load(bound(m['source_contract']))
    require(Path(m['certificate_review_path']) == PROOF_PACKAGE / 'SUPPORT_CERTIFICATE_REVIEW_PENDING.json',
            'Wrong personal certificate review path')
    review = load(m['certificate_review_path'])
    expected = (f'I approve only the IVP native-query support certificate bound to canonical SHA-256 '
                f'{digest(cert)} and proof file SHA-256 {cert["proof"]["sha256"]}; '
                'this review does not authorize collection, cohort changes or learning.')
    require(review.get('confirmation') == expected and review.get('proposed_confirmation') == expected,
            'Exact certificate confirmation remains pending')
    result = verify_certificate(cert, contract, review)
    require(cert['language'] and all(len(b) == 1 and b[0]['max_length'] == 194 for b in cert['language']) and
            cert['scope']['base_seeds'] == list(range(101, 3031, 101)), 'Reviewed support scope changed')
    return cert, contract, review, result


def inspect(kind):
    mp, _ = paths(kind)
    m = load(mp)
    require(m['kind'] == kind and m['schema'] == 'ivp-certificate-validation-bridge-v2' and
            m['implementation_version'] == 'ivp-certificate-validation-bridge-2.0.0' and
            m['validation_domain'] == DOMAIN and m['maximum_proposals'] == 500 and
            m['maximum_planned'] == 64 and m['minimum_defined'] == 20 and
            m['minimum_PASS'] == m['minimum_FAIL'] == 5 and m['subject']['canonical_identity'] == SUBJECT,
            'Immutable population, bounds or identity changed')
    for path, fingerprint in load(bound(m['files'])).items():
        require(sha(path) == fingerprint, 'Pinned dependency changed: ' + path)
    for key in ('certificate', 'source_contract', 'exclusions', 'scientific_decision',
                'implementation_authorization', 'resource_policy', 'correction_scope'):
        bound(m[key])
    correction = load(m['correction_scope']['path'])
    require(correction['status'] == 'ADDITIVE_CORRECTION_PREPARATION_ONLY' and
            not any(correction[k] for k in ('new_test_execution_authorized', 'source_execution_authorized',
                                            'collection_authorized', 'learning_authorized')),
            'Correction preparation cannot authorize any execution')
    require(load(m['scientific_decision']['path'])['status'] ==
            'APPROVED_PROSPECTIVE_REDUCED_SCOPE_AND_VALIDATION_REVIEW' and
            load(m['implementation_authorization']['path'])['status'] == 'APPROVED_IMPLEMENTATION_ONLY',
            'Scientific or implementation decision missing')
    c = load(m['source_contract']['path'])
    require(c['canonical_identity'] == SUBJECT and c['output_contract'] == 'PYTHON_BOOL' and
            c['source_guards'] == m['subject']['source_guards'] == SOURCE_GUARDS and
            m['subject']['domain'] == DOMAIN and m['subject']['python_return_type'] == 'bool' and
            m['subject']['python_function'] == 'is_valid_parenthesization', 'Strict subject contract changed')
    for role in ('buggy', 'golden'):
        require(m['subject'][role + '_sha256'] == c['sources'][role]['sha256'] and
                sha(m['subject'][role + '_program_path']) == c['sources'][role]['sha256'], 'Source binding changed')
    source_python = m['subject']['python_execution']
    execution = load(bound(c['execution_binding']))
    require(sha(source_python['interpreter_path']) == source_python['interpreter_sha256'] ==
            execution['interpreter']['sha256'] and
            Path(source_python['interpreter_path']).resolve() == Path(execution['interpreter']['path']),
            'Strict source-call interpreter differs from certified execution binding')
    require(Path(m['python_path']).resolve() == Path(m['python_resolved_path']) and
            sha(m['python_resolved_path']) == m['python_sha256'] and
            Path(sys.executable).resolve() == Path(m['python_resolved_path']), 'Exact Python interpreter required')
    p = load(m['resource_policy']['path'])
    require(p['concurrency'] == 1 and p['aggregate_fixture_memory_bytes'] == 2147483648 and
            p['aggregate_fixture_swap_bytes'] == 0 and p['aggregate_fixture_max_pids'] == 32 and
            p['per_process_address_space_bytes'] == 1610612736 and p['source_call_wall_seconds'] == 2 and
            p['source_call_cpu_soft_seconds'] == 3 and p['source_call_cpu_hard_seconds'] == 4 and
            p['run_wall_seconds'] == (120 if kind == 'SYNTHETIC' else 3600) and
            p['service_seconds_per_job'] == (300 if kind == 'SYNTHETIC' else 4500), 'Resource values changed')
    out = Path(m['output_root'])
    require(out.parent == ROOT / 'data' and out.resolve() == out and not out.is_symlink() and
            out.name == ('full-rq1-ivp-bridge-synthetic-002' if kind == 'SYNTHETIC' else
                         'full-rq1-campaign-preparation-ivp-length-separated-v2-002'), 'Wrong create-only namespace')
    require(m['host_binding'] == binding(kind), 'Service or private cgroup identity changed')
    if kind == 'SYNTHETIC':
        out = Path(m['output_root'])
        test = ROOT / 'tests/unit/test_full_rq1_ivp_validation_bridge_v2.py'
        require(m['command'] == [m['python_path'], '-B', '-m',
                                'tools.full_rq1_ivp_validation_bridge_v2.synthetic_worker'] and
                m['test_file'] == str(test) and m['pytest_arguments'] == [
                    '--noconftest', '-o', 'addopts=', '-p', 'no:cacheprovider', str(test), '-q',
                    '-o', 'tmp_path_retention_policy=all',
                    '--basetemp=' + str(out / 'pytest-temp'), '--junitxml=' + str(out / 'junit.xml')],
                'Exact synthetic command/test/evidence paths changed')
        require(m['pytest_current_links'] == {name[:30] + 'current': name[:30] + '0' for name in (
            'test_certificate_file_mismatch', 'test_raw_stream_tamper_rejected',
            'test_create_only_records', 'test_mocked_host_session_failure_and_cleanup')},
            'Frozen pytest fixture-link allowlist changed')
    return m, p


def binding(kind):
    require(kind in KINDS, 'Unknown phase')
    unit = 'string-isonoise-rq1-ivp-length-' + ('synthetic' if kind == 'SYNTHETIC' else 'validation') + '-002.service'
    cg = '/system.slice/' + unit
    base = '/sys/fs/cgroup' + cg
    return dict(service_unit=unit, control_group=cg, service_cgroup=base,
                controller_cgroup=base + '/controller', fixture_cgroup=base + '/fixture', service_uid=1000,
                leaf_cgroups={k: base + '/fixture/' + k for k in ('worker', 'call', 'evaluation')})


def authorize(kind, *, post_execution=False):
    mp, ap = paths(kind)
    m, p = inspect(kind)
    a = load(ap)
    check_approval(a, m, sha(mp), m['resource_policy']['sha256'])
    if kind == 'COLLECTION':
        accepted_certificate(m)
        from .verify import verify_synthetic
        receipt = verify_synthetic()
        require(receipt['status'] == 'TWENTY_SYNTHETIC_CASES_RECONCILED' and
                load(m['synthetic_verification_path']) == receipt and
                a.get('synthetic_verification_sha256') == sha(m['synthetic_verification_path']),
                'Verified exact synthetic receipt must be bound in collection approval')
        launch = load(m['synthetic_launch_receipt_path'])
        require(launch['exit_code'] == 0 and launch['kind'] == 'SYNTHETIC' and
                launch['manifest_sha256'] == sha(paths('SYNTHETIC')[0]) and
                a.get('synthetic_launch_receipt_sha256') == sha(m['synthetic_launch_receipt_path']),
                'Successful synthetic service outcome must be separately bound')
    if not post_execution:
        require(not Path(m['output_root']).exists(), 'Attempt already started; no retry or overwrite')
    return m, a, p
