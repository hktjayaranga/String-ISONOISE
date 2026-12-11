"""Reconcile all four regression JUnit results, raw hashes, authorization and cleanup evidence.

Read-only. A zero subprocess exit alone is insufficient. No tests are executed.
"""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from tools.full_rq1_campaign_v3_native_qualification_v1.core import checked_ref, inventory, load, read_ref, require, sha, unlinked


def verify(authorization):
    ap = Path(authorization).resolve()
    auth = load(ap)
    m = read_ref(auth['manifest'])
    require(auth.get('status') == 'APPROVED_SYNTHETIC_VERIFICATION_ONLY' and
            auth.get('confirmation') == m['required_confirmation'] and
            auth.get('researcher_name') and auth.get('review_date') and
            auth.get('host_setup_authorized') is True, 'Synthetic approval invalid')
    output = unlinked(m['output_root'])
    for ref in m['files']:
        checked_ref(ref)
    require(load(output/'authorization_binding.json') == {'path': str(ap), 'sha256': sha(ap)},
            'Run authorization fingerprint changed')
    require(load(output/'file_inventory.json') == inventory(output), 'Raw evidence hash mismatch')
    terminal = load(output/'terminal.json')
    require(terminal['command'] == m['command'] and terminal['exit_code'] == 0 and
            terminal['status'] == 'TEST_PROCESS_EXITED_ZERO_REQUIRES_INDEPENDENT_REVIEW' and
            terminal['reason'] is None and terminal['cleanup_verified_before_service_exit'] is True,
            'Incomplete or failed synthetic observation')
    host = load(output/'host_readback.json')
    require(host['control_group'] == '/system.slice/'+m['service_unit'] and
            terminal['remaining_cgroup_pids'] == [str(host['controller_pid'])], 'Cleanup evidence mismatch')
    policy = read_ref(m['resource_policy'])
    for field, key in [('MemoryMax', 'aggregate_memory_bytes'), ('MemorySwapMax', 'aggregate_swap_bytes'),
                       ('TasksMax', 'maximum_processes')]:
        require(host['service_properties'][field] == str(policy[key]), 'Host resource evidence changed')
    tree = ET.parse(output/'junit.xml')
    tests = tree.findall('.//testcase')
    names = [t.attrib['name'] for t in tests]
    require(len(names) == 4 and len(set(names)) == 4 and set(names) == set(m['case_names']),
            'Actual JUnit test identities/count differ')
    require(all(t.find('failure') is None and t.find('error') is None and t.find('skipped') is None
                for t in tests), 'Failure/error/skip present')
    require(sum(p.stat().st_size for p in output.rglob('*') if p.is_file()) <= policy['evidence_cap_bytes'],
            'Evidence cap exceeded')
    return {'status': 'FOUR_REGRESSION_CASES_AND_RAW_EVIDENCE_RECONCILED', 'passed': 4,
            'failed': 0, 'errored': 0, 'skipped': 0, 'authorization_sha256': sha(ap),
            'manifest_sha256': auth['manifest']['sha256'],
            'inventory_sha256': sha(output/'file_inventory.json'),
            'limitations': 'Synthetic assertions only. Not source eligibility, full adaptive proof, production resource calibration or scientific approval.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(verify(args.authorization), sort_keys=True))
        return 0
    except Exception as error:
        print(json.dumps({'status': 'VERIFICATION_FAILED', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
