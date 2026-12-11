"""Eight launcher-only fixture groups; never execute source programs or learning."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json
import pytest
from tools.full_rq1_fatal_regression_launcher_v2.containment import validate
from tools.full_rq1_fatal_regression_launcher_v2.verification import process_gate, junit_gate, reconcile

ROOT = Path(__file__).resolve().parents[2]
B = ROOT/'assessments/full-rq1-fatal-classifier-regression-launcher-v2-proposal-20261121'


def fixture():
    unit = 'string-isonoise-seven-native-fatal-regression-v2-001.service'; cg = '/system.slice/'+unit
    binding = {'service_uid':1000,'control_group':cg}
    policy = {'aggregate_fixture_memory_bytes':2147483648,'aggregate_fixture_swap_bytes':0,'aggregate_fixture_max_pids':32,
              'per_process_address_space_bytes':1610612736,'file_cap_bytes':67108864,'output_cap_bytes':4194304}
    groups = {k:{'uid':1000,'mode':0o700,'safe_path':True,'kill_available':True,'directories':[],
                 'limits':{'memory.max':2147483648,'memory.swap.max':0,'pids.max':32}} for k in ('service','controller','fixture','worker','call','evaluation')}
    s = {'pid':20,'uid':1000,'gid':1000,'identity_before':{'pid':20,'ppid':10,'start_time':100},
         'identity_after':{'pid':20,'ppid':10,'start_time':100},'membership_before':['0::'+cg+'/fixture/worker'],
         'membership_after':['0::'+cg+'/fixture/worker'],'mounts':[{'root':'/','target':'/sys/fs/cgroup','rw':True}],
         'cgroup_namespace':'cgroup:[1]','controller_cgroup_namespace':'cgroup:[1]',
         'systemd':{'ControlGroup':cg,'Delegate':'yes','DelegateSubgroup':'controller','User':'thilina-jayaranga','Group':'thilina-jayaranga',
                    'MainPID':'10','KillMode':'control-group','SendSIGKILL':'yes','NoNewPrivileges':'yes','RuntimeMaxUSec':'5min','TimeoutStopUSec':'2s'},
         'controller_identity':{'pid':10,'ppid':1,'start_time':90},'controller_membership':['0::'+cg+'/controller'],
         'interpreter':'/usr/bin/python-fixture','argv_scope':True,'environment_ok':True,'no_new_privileges':'1','delegate_xattr':'1',
         'service_dirs':['controller','fixture'],'fixture_dirs':['worker','call','evaluation'],
         'service_controllers':['cpu','memory','pids'],'service_enabled':['cpu','memory','pids'],
         'fixture_controllers':['cpu','memory','pids'],'fixture_enabled':['cpu','memory','pids'],
         'service_procs':[],'controller_procs':[10],'worker_procs_before':[20],'worker_procs_after':[20],
         'other_leaf_procs':{'call':[],'evaluation':[]},'fixture_procs':[],'groups':groups,
         'rlimits':{'AS':[1610612736]*2,'CPU':[120,121],'FSIZE':[4194304]*2}}
    return s,binding,policy


def rejected(change):
    s,b,p = fixture(); change(s)
    with pytest.raises(Exception): validate(s,b,p,'/usr/bin/python-fixture')


def test_L01_valid_child_and_supervisor_checks():
    s,b,p = fixture(); assert validate(s,b,p,'/usr/bin/python-fixture') == s
    import ast
    tree = ast.parse((ROOT/'tools/full_rq1_campaign_v3/supervision.py').read_text())
    run = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == 'run_process')
    checks = [n for n in ast.walk(run) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id == 'verify_cgroup']
    assert len(checks) == 2


def test_L02_wrong_or_ambiguous_membership():
    for key,val in [('membership_before',[]),('membership_after',['0::/foreign']),('worker_procs_before',[20,21]),
                    ('mounts',[{'root':'/namespace','target':'/sys/fs/cgroup','rw':True}]),('controller_cgroup_namespace','cgroup:[2]'),
                    ('identity_after',{'pid':20,'ppid':10,'start_time':101})]:
        rejected(lambda s,k=key,v=val:s.update({k:v}))


def test_L03_wrong_service_or_owner():
    for key,val in [('MainPID','11'),('User','root'),('Delegate','no'),('ControlGroup','/foreign'),('KillMode','process')]:
        rejected(lambda s,k=key,v=val:s['systemd'].update({k:v}))
    rejected(lambda s:s.update(uid=0)); rejected(lambda s:s['groups']['fixture'].update(uid=0))


def test_L04_missing_or_wrong_limits():
    for key,val in [('AS',[1,1]),('CPU',[121,121]),('FSIZE',[67108864]*2)]:
        rejected(lambda s,k=key,v=val:s['rlimits'].update({k:v}))
    rejected(lambda s:s['groups']['worker']['limits'].update({'memory.swap.max':1}))
    rejected(lambda s:s['groups']['worker'].update(kill_available=False))
    rejected(lambda s:s.pop('rlimits'))


def test_L05_missing_invalid_or_incomplete_junit():
    for xml in (b'',b'<broken',b'<testsuite/>',b'<testsuite><testcase name="a"/><testcase name="a"/></testsuite>',
                b'<testsuite><testcase name="a"><skipped/></testcase></testsuite>'):
        with pytest.raises(Exception): junit_gate(xml,['a'])
    assert junit_gate(b'<testsuite><testcase name="a"/></testsuite>',['a']) == 1


def test_L06_child_failure_precedes_junit():
    rec = {'returncode':2,'timed_out':False,'output_cap_hit':False,'resource_stop':None}
    with pytest.raises(Exception,match='Captured child failure before JUnit.*Dedicated cgroup'):
        process_gate(rec,'Dedicated cgroup already contains processes')
    root = Path('/nonexistent-fixture')
    stream_rec = dict(rec,argv=['fixture'],wall_limit_seconds=120,cgroup_path='/fixture/worker',
                      stdout_path=str(root/'process/stdout.bin'),stderr_path=str(root/'process/stderr.bin'),
                      stdout_sha256='hash',stderr_sha256='hash')
    def saved(path):
        return stream_rec if Path(path).name == 'process_receipt.json' else ([] if Path(path).name == 'session_failures.json' else {})
    with patch('tools.full_rq1_fatal_regression_launcher_v2.verification.load',side_effect=saved), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.verification.inventory',return_value={}), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.verification.sha',return_value='hash'), \
         patch.object(Path,'exists',side_effect=lambda: True), \
         patch.object(Path,'read_text',return_value='Dedicated cgroup already contains processes'), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.verification.ET.fromstring') as parser:
        with pytest.raises(Exception,match='Captured child failure before JUnit'):
            reconcile({'output_root':str(root),'command':['fixture'],'host_binding':{'leaf_cgroups':{'worker':'/fixture/worker'}}},{},{})
        parser.assert_not_called()
    for key,val in [('returncode',1),('timed_out',True),('output_cap_hit',True),('resource_stop','DISK_RESERVE')]:
        r = dict(rec,returncode=0);r[key]=val
        with pytest.raises(Exception):process_gate(r,'captured startup failure')


def test_L07_integrity_cleanup_and_no_retry():
    rejected(lambda s:s['other_leaf_procs'].update(call=[99]))
    rejected(lambda s:s['groups']['worker'].update(directories=['unknown']))
    rejected(lambda s:s['groups']['worker'].update(safe_path=False))
    # Independent verifier rejects inventory corruption before reading JUnit or child proof.
    with patch('tools.full_rq1_fatal_regression_launcher_v2.verification.load',return_value={'tampered':True}), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.verification.inventory',return_value={}):
        with pytest.raises(Exception,match='Evidence inventory mismatch'):
            reconcile({'output_root':'/nonexistent-fixture'}, {}, {})
    from tools.full_rq1_fatal_regression_launcher_v2.controller import require_fresh
    with patch('tools.full_rq1_fatal_regression_launcher_v2.controller.os.path.lexists',return_value=True):
        with pytest.raises(Exception,match='consumed'): require_fresh({'output_root':'/fixture'})


def test_L08_original_classifier_cases_preserved():
    import hashlib
    bindings=json.loads((B/'INPUT_BINDINGS.json').read_text());t=bindings['frozen_test']
    assert hashlib.sha256(Path(t['path']).read_bytes()).hexdigest() == '52f75b5cd1875366743e4f6518df24eebb96a650bca3dcd8b6468e38d731e37b'
    assert len(t['test_ids']) == len(set(t['test_ids'])) == 16
    assert hashlib.sha256(Path(bindings['implementation_seal']['path']).read_bytes()).hexdigest() == 'c713ddb247688ce51d2c562712759e563b21ee34e874ec860d6b84263813d5b5'
