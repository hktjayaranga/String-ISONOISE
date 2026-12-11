"""Read-only reconciliation; process failure always precedes JUnit parsing."""
import xml.etree.ElementTree as ET
from pathlib import Path
from tools.full_rq1_campaign_v3.common import require, load, sha, inventory
from tools.full_rq1_campaign_v3 import host
from .containment import validate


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
    count = junit_gate((root/'junit.xml').read_bytes(), m['test_ids']+m['launcher_test_ids'])
    if service_receipt:
        launch = load(B/'regression-v2-001-launch.json')
        require(launch['exit_code'] == 0 and launch['authorization_sha256'] == sha(B/'REGRESSION_AUTHORIZATION_PENDING.json') and launch['manifest_sha256'] == sha(B/'REGRESSION_MANIFEST_PENDING.json'), 'Service launch receipt mismatch')
    return {'status':'V2_LAUNCHER_AND_SIXTEEN_CLASSIFIER_REGRESSIONS_RECONCILED','all_passed':True,
            'classifier_passed':16,'launcher_passed':count-16,'failed':0,'errors':0,'skipped':0,
            'authorization_sha256':sha(B/'REGRESSION_AUTHORIZATION_PENDING.json'),
            'file_inventory_sha256':sha(root/'file_inventory.json'),'source_calls':0,'learning_runs':0}
