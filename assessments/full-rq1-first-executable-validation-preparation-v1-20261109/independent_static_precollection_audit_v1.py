"""Read-only, stdlib-only audit; never imports or runs a benchmark source."""

import hashlib
import json
from pathlib import Path


ROOT = Path('/home/thilina-jayaranga/Documents/string-isonoise')
HERE = Path(__file__).resolve().parent
SUITE = ROOT / 'assessments/full-rq1-first-pilot-suite-freeze-v1-20261109'
V4 = ROOT / 'tools/full_rq1_validation_v4'
EXPECTED = {
    'buggy': ('/home/thilina-jayaranga/Documents/QuixBugs/python_programs/is_valid_parenthesization.py',
              '2340cddfce49b055a5a7a70c3341351bf130702512278bafaed5d5b345d0ba60'),
    'golden': ('/home/thilina-jayaranga/Documents/QuixBugs/correct_python_programs/is_valid_parenthesization.py',
               '77d7131ce9cadd9876621835bbf18f8299ee52882a1860593409260e41cbb559'),
    'suite': ('/home/thilina-jayaranga/Documents/QuixBugs/json_testcases/is_valid_parenthesization.json',
              'f1a1baef1f3c7709b7326abc5949eb73e1442756fb68e06b48a360151a13b771'),
    'exclusions': (SUITE / 'PROPOSED_EXCLUSION_UNION_v1.json',
                   '8c3401582eb723c53a731544d4221c882b23746fda78392fa0f70a406cecb998'),
    'prescan': (SUITE / 'PRESCAN_CONFIGURATION_ONLY_RECEIPT_v1.json',
                '5d7e083adb41ab7f6fd9bc551f8505a546002d6bb000476170cc82fc5fcbed9c'),
    'stage_a': (ROOT / 'assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RESEARCHER_APPROVAL.json',
                'eb82c6b7323b1610e6e42281cb0c841af35c40fed829f1db94d10c07b89e3846'),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def main():
    checks = []

    def checked(ok, message):
        require(ok, message)
        checks.append(message)

    for name, (path, expected) in EXPECTED.items():
        checked(sha(path) == expected, f'{name} SHA-256')
    inventory = json.loads((HERE / 'FIRST_PILOT_V4_IMPLEMENTATION_SHA256.json').read_text())
    hashes = inventory['implementation_sha256']
    checked(set(hashes) == {'__init__.py', 'contract.py', 'execution.py', 'python_worker.py',
                            'collector.py', 'verifier.py', 'cli.py'}, 'seven V4 source identities')
    for name, expected in hashes.items():
        checked(sha(V4 / name) == expected, f'V4 {name} SHA-256')
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    checked(digest == inventory['implementation_list_sha256'], 'implementation-list SHA-256')
    checked(sha(ROOT / 'tests/unit/test_full_rq1_first_pilot_bool_v4.py') ==
            inventory['synthetic_test_sha256'], 'synthetic test-file SHA-256')
    exclusions = json.loads((SUITE / 'PROPOSED_EXCLUSION_UNION_v1.json').read_text())
    prescan = json.loads((SUITE / 'PRESCAN_CONFIGURATION_ONLY_RECEIPT_v1.json').read_text())
    suite_inputs = [json.loads(x)[0] for x in Path(EXPECTED['suite'][0]).read_text().splitlines()]
    checked(suite_inputs == exclusions['original_suite_inputs'] == exclusions['training_inputs'] ==
            exclusions['prescan_inputs'], 'complete ordered three-case exclusion sets')
    checked(exclusions['protected_inputs'] == [['((']] and len({tuple(x) for x in suite_inputs}) == 3,
            'protected input and three distinct identities')
    checked(prescan['status'] == 'VERIFIED' and prescan['actual_prescan_executed'] is False and
            prescan['exclusions_sha256'] == EXPECTED['exclusions'][1],
            'configuration-only pre-scan scope')
    manifest_path = HERE / 'FIRST_PILOT_V4_COLLECTION_MANIFEST_PENDING.json'
    manifest = json.loads(manifest_path.read_text())
    auth = json.loads((HERE / 'FIRST_PILOT_V4_EXECUTABLE_AUTHORIZATION_PENDING.json').read_text())
    policy = json.loads((HERE / 'FIRST_PILOT_PROPOSED_V4_RESOURCES_PENDING.json').read_text())
    checked(manifest['status'].startswith('PENDING_') and auth['status'].startswith('PENDING_') and
            auth['researcher_name'] is None and auth['confirmation'] is None,
            'no executable authorization recorded')
    checked(auth['manifest_sha256'] == sha(manifest_path), 'pending manifest/auth binding')
    checked(manifest['implementation_sha256'] == hashes and manifest['resources'] == policy,
            'V4 source and resource binding')
    required = {'per_call_wall_seconds', 'compiler_wall_seconds', 'whole_attempt_seconds',
                'kill_grace_seconds', 'address_space_bytes', 'output_cap_bytes',
                'file_cap_bytes', 'aggregate_memory_bytes', 'max_pids',
                'call_cpu_soft_seconds', 'call_cpu_hard_seconds',
                'compiler_cpu_soft_seconds', 'compiler_cpu_hard_seconds', 'cgroup_path'}
    checked(set(policy) == required and policy['compiler_cpu_soft_seconds'] > 0 and
            policy['compiler_cpu_hard_seconds'] > policy['compiler_cpu_soft_seconds'] and
            Path(policy['cgroup_path']).is_absolute(), 'strict V3-compatible resource-field shape')
    subject = manifest['subjects'][0]
    checked(len(manifest['subjects']) == 1 and
            subject['canonical_identity'] == 'QuixBugs/is_valid_parenthesization' and
            subject['rank_in_family'] == 1 and subject['python_return_type'] == 'bool',
            'one rank-one strict Boolean subject')
    checked(subject['exclusions_sha256'] == EXPECTED['exclusions'][1] and
            subject['prescan_isolation_receipt_sha256'] == EXPECTED['prescan'][1] and
            subject['original_test_suite_sha256'] == EXPECTED['suite'][1] and
            subject['buggy_sha256'] == EXPECTED['buggy'][1] and
            subject['golden_sha256'] == EXPECTED['golden'][1], 'frozen subject bindings')
    checked(manifest['training_only_suite_snapshot_path'] ==
            str(SUITE / 'training_only_suite_snapshot/json_testcases/is_valid_parenthesization.json') and
            manifest['training_only_suite_snapshot_sha256'] == EXPECTED['suite'][1] and
            sha(manifest['training_only_suite_snapshot_path']) == EXPECTED['suite'][1] and
            prescan['training_only_suite_snapshot_sha256'] == EXPECTED['suite'][1],
            'byte-identical training-only snapshot bound')
    decision = json.loads((HERE / 'SOURCE_CLEARANCE_DECISION_PENDING_v1.json').read_text())
    checked(decision['status'].startswith('PENDING_') and decision['rq1_real_source_receipt_sha256'] is None,
            'real-source clearance still pending')
    checked(not Path(manifest['output_root']).exists(), 'create-only collection output absent')
    receipt = {'result': 'PASS_STATIC_PREPARATION_ONLY', 'checks_passed': len(checks),
               'checks': checks, 'implementation_list_sha256': digest,
               'resource_policy_sha256': sha(HERE / 'FIRST_PILOT_PROPOSED_V4_RESOURCES_PENDING.json'),
               'pending_manifest_sha256': sha(manifest_path),
               'audit_script_sha256': sha(__file__),
               'subject_programs_executed': False, 'validation_generated': False,
               'real_source_clearance': 'PENDING', 'executable_authorization': 'PENDING'}
    target = HERE / 'FIRST_PILOT_V4_INDEPENDENT_STATIC_VERIFICATION_v1.json'
    with target.open('w', encoding='utf-8') as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps({'result': receipt['result'], 'checks_passed': len(checks),
                      'receipt': str(target)}, sort_keys=True))


if __name__ == '__main__':
    main()
