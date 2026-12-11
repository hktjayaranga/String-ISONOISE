"""Read-only reconciliation; process failure always precedes JUnit parsing."""
import xml.etree.ElementTree as ET
from pathlib import Path
from tools.full_rq1_campaign_v3.common import require, load, sha, inventory
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_fatal_regression_launcher_v2.containment import validate


def process_gate(rec, stdout):
    require(rec['returncode'] == 0 and not rec['timed_out'] and not rec['output_cap_hit'] and
            rec['resource_stop'] is None,
            'Captured child failure before JUnit: '+str({'returncode':rec['returncode'], 'timed_out':rec['timed_out'],
             'resource_stop':rec['resource_stop'], 'output_cap_hit':rec['output_cap_hit'], 'stdout':stdout[:4096]}))


def junit_gate(xml, names):
    doc = ET.fromstring(xml); cases = list(doc.iter('testcase'))
    require([c.attrib.get('name') for c in cases] == names and len(names) == len(set(names)), 'Wrong/duplicate/incomplete JUnit cases')
    require(not any(list(doc.iter(k)) for k in ('failure','error','skipped')), 'Regression failure/error/skip; no retry')
    require(doc.tag in ('testsuite','testsuites'), 'Unknown JUnit root')
    return len(cases)


def reconcile(m, a, p, *, service_receipt=True):
    from .controller import B
    root = Path(m['output_root'])
    require(not any(x.is_symlink() for x in root.rglob('*')), 'Evidence symlink forbidden')
    require(load(root/'file_inventory.json') == inventory(root), 'Evidence inventory mismatch')
    failures = load(root/'session_failures.json') if (root/'session_failures.json').exists() else []
    if not (root/'process_receipt.json').exists():
        require(False, 'Session failed before process receipt/JUnit: '+str(failures))
    rec = load(root/'process_receipt.json')
    require(rec['argv'] == m['command'] and rec['wall_limit_seconds'] == 120 and rec['cgroup_path'] == m['host_binding']['leaf_cgroups']['worker'], 'Process scope mismatch')
    for key in ('stdout','stderr'):
        require(Path(rec[key+'_path']) == root/'process'/(key+'.bin') and sha(rec[key+'_path']) == rec[key+'_sha256'], 'Raw stream mismatch')
    # Do not parse JUnit (or demand child proof) when the captured child already failed.
    process_gate(rec, Path(rec['stdout_path']).read_text(errors='replace'))
    require(not failures, 'Primary/secondary session failures before JUnit: '+str(failures))
    c = load(root/'child_containment.json'); validate(c, m['host_binding'], p, m['python_path'])
    observations = load(root/'supervisor_observations.json')
    require(any(x == c['identity_before'] for x in observations) and c['identity_before']['ppid'] == c['controller_identity']['pid'], 'Child PID lacks independent parent observation')
    h = load(root/'host_receipt.json')
    for key in ('before','after'): host.verify_snapshot(h[key], m['host_binding'], p)
    require(c['controller_identity']['pid'] == h['before']['controller_pid'] == h['after']['controller_pid'], 'Containment/controller host evidence disagreement')
    count = junit_gate((root/'junit.xml').read_bytes(), m['test_ids'])
    verify_groups(root,m)
    if service_receipt:
        launch = load(B/'fixture-v2-001-launch.json')
        require(launch['exit_code'] == 0 and launch['authorization_sha256'] == sha(B/'REGRESSION_AUTHORIZATION_PENDING.json') and launch['manifest_sha256'] == sha(B/'REGRESSION_MANIFEST_PENDING.json'), 'Service launch receipt mismatch')
    return {'status':'FOUR_HARDENED_V2_GATE_FIXTURE_GROUPS_RECONCILED','all_passed':True,
            'fixture_groups_passed':count,'failed':0,'errors':0,'skipped':0,
            'authorization_sha256':sha(B/'REGRESSION_AUTHORIZATION_PENDING.json'),
            'file_inventory_sha256':sha(root/'file_inventory.json'),'source_calls':0,'learning_runs':0}


def verify_groups(root,m):
    require(set(p.name for p in (root/'group-results').iterdir())=={n+'.json' for n in m['test_ids']}, 'Missing/extra fixture group evidence')
    for name in m['test_ids']:
        group=load(root/'group-results'/(name+'.json'))
        require(group['group']==name and group['status']=='PASS' and group['test_sha256']==m['test_sha256'], 'Fixture group binding mismatch')
        events=group['observations'];expected=m['expected_observation_ids'][name]
        require([x['id'] for x in events]==expected and len(expected)==len(set(expected)), 'Fixture observation coverage mismatch')
        for e in events:
            rule=m['observation_rules'][e['id']]
            require(e['function']==rule['function'] and e['kind']==rule['kind'], 'Fixture provenance mismatch')
            if rule['kind']=='EXPECTED_REJECTION':
                require(e['exception_type']==rule['exception_type'] and e['reason']==rule['reason'], 'Wrong negative rejection type/reason')
                if rule.get('tamper'):
                    require(e['tamper']['kind']==rule['tamper'] and e['tamper']['private_copy'] is True and
                            e['tamper']['unchanged_production'] is True, 'Missing controlled tamper provenance')
                    t=e['tamper'];private=Path(t['private_path']);production=Path(t['original_path'])
                    require(private.is_relative_to(root/'fixture-work') and not private.exists() and
                            str(production) in m['dependencies'] and
                            t['original_sha256']==m['dependencies'][str(production)]==sha(production), 'Unbound tamper target or changed production evidence')
                    if rule['tamper']=='missing-certificate':
                        import errno,os
                        require(e['actual_filename']==str(private) and e['actual_reason']==str(FileNotFoundError(errno.ENOENT,os.strerror(errno.ENOENT),str(private))) and
                                t['private_sha256'] is None, 'Wrong missing-certificate provenance')
                    else:
                        require(t['private_sha256'] and t['private_sha256']!=t['original_sha256'], 'Tamper did not change private evidence')
                        expected_reason=rule['reason']
                        if rule['tamper']=='implementation-hash':expected_reason='V2 source mismatch: '+str(production.relative_to(m['repository_root']))
                        if rule['tamper']=='inventory-hash':expected_reason='Regression proof/code/receipt hash mismatch: '+str(production)
                        require(e['actual_reason']==expected_reason and e['actual_filename'] is None, 'Wrong exact rejection reason')
                else:
                    require(e['actual_reason']==rule['reason'] and e['actual_filename'] is None, 'Wrong exact negative reason')
            else: require(e['verified'] is True, 'Positive fixture observation failed')
    require(not any((root/'fixture-work').iterdir()), 'Fixture private-copy cleanup incomplete')
