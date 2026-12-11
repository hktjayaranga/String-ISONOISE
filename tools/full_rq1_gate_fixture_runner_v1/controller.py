"""Fixed four-group host runner; no source or learning execution entrypoint."""
import ast
import os
import subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,require,new_json,inventory
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import resources
from tools.full_rq1_fatal_regression_launcher_v2.containment import capture,process_identity

B = ROOT/'assessments/full-rq1-v2-gate-fixture-execution-preparation-v1-20261121'
MODULE = 'tools.full_rq1_gate_fixture_runner_v1'
SCOPE_SHA = 'c1369df46a5e47f05264816b613f191af7cbe0b19563254310df7a544ed12942'
INPUT_SHA = '4b11b7e1072a42c61e53d4df965e3f8cc9fa01f4d04d945ff773185bed70a5f9'
APPROVAL_SHA = 'd9a35ceb478dccf7e339991d5365854fc710fd767d3cdd7d8812819ce23a28a9'


def inspect():
    require(sha(B/'RUNNER_AND_NEGATIVE_TEST_HARDENING_SCOPE_v1.json') == SCOPE_SHA and
            sha(B/'RUNNER_HARDENING_INPUT_BINDINGS_v1.json') == INPUT_SHA and
            sha(B/'RUNNER_HARDENING_IMPLEMENTATION_AUTHORIZATION_PENDING_v1.json') == APPROVAL_SHA, 'Fixture implementation authority changed')
    a=load(B/'RUNNER_HARDENING_IMPLEMENTATION_AUTHORIZATION_PENDING_v1.json')
    require(a['implementation_authorized'] is True and a['static_inspection_authorized'] is True and
            a['confirmation'] == a['required_confirmation'] and not any(a[k] for k in
            ('test_execution_authorized','source_execution_authorized','services_authorized','reservations_authorized','learning_authorized','continuation_authorized')), 'Implementation scope exceeded')
    scope=load(B/'RUNNER_AND_NEGATIVE_TEST_HARDENING_SCOPE_v1.json'); inputs=load(B/'RUNNER_HARDENING_INPUT_BINDINGS_v1.json')
    # Checkpoint must remain a prefix after later scientific execution; all other inputs stay exact.
    for k,v in inputs['bindings'].items():
        if k!='historical_checkpoint': bound(v)
    from tools.full_rq1_seven_subject_fatal_v2.admission import inspect_integration
    inspect_integration()
    seal=load(B/'FIXTURE_IMPLEMENTATION_SEAL.json')
    require(seal['scope_sha256']==SCOPE_SHA and seal['inputs_sha256']==INPUT_SHA and
            set(seal['files'])==set(scope['new_file_allowlist']), 'Fixture implementation seal mismatch')
    for f,h in seal['files'].items():
        path=ROOT/f;require(path.resolve()==path and not path.is_symlink() and sha(path)==h,'Fixture source changed: '+f)
    m=load(B/'REGRESSION_MANIFEST_PENDING.json')
    require(m['implementation_seal_sha256']==sha(B/'FIXTURE_IMPLEMENTATION_SEAL.json') and
            m['resource_policy']==inputs['resource_policy'], 'Fixture manifest/seal/resources mismatch')
    for f,h in m['dependencies'].items(): require(sha(f)==h,'Fixture dependency changed: '+f)
    p=load(bound(m['resource_policy']))
    require(m['resource_policy']['sha256']=='63c271fabe8039f7221ac0981dc3bf04add49ac47d63617e4f3f5f88a4dd02d7' and
            p['run_wall_seconds']==120 and p['service_seconds_per_job']==300 and p['concurrency']==1 and
            p['aggregate_fixture_memory_bytes']==2147483648 and p['aggregate_fixture_swap_bytes']==0 and
            p['aggregate_fixture_max_pids']==32 and p['per_process_address_space_bytes']==1610612736, 'Fixture resource values changed')
    unit=scope['fresh_identity']['service_unit'];cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    require(m['host_binding']==dict(service_unit=unit,control_group=cg,service_cgroup=base,controller_cgroup=base+'/controller',fixture_cgroup=base+'/fixture',service_uid=1000,leaf_cgroups={k:base+'/fixture/'+k for k in ('worker','call','evaluation')}), 'Fixture service namespace changed')
    test=ROOT/'tests/unit/test_full_rq1_fatal_v2_regression_gate_hardened_v1.py'
    names=[n.name for n in ast.parse(test.read_text()).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    require(m['test_file']==str(test) and m['test_sha256']==sha(test) and m['test_ids']==names and len(names)==len(set(names))==4,'Four exact frozen groups required')
    require(m['output_root']==scope['fresh_identity']['paths']['output_root'] and
            Path(m['output_root']).resolve()==Path(m['output_root']) and m['python_path']==str(ROOT/'.venv/bin/python') and
            m['command']==[m['python_path'],'-B','-m',MODULE,'child'], 'Fixture command/output changed')
    require(m['pytest_arguments']==['-q','-c','/dev/null','--noconftest','-p','no:cacheprovider','--basetemp='+m['output_root']+'/pytest-temp','-o','tmp_path_retention_count=0','--junitxml='+m['output_root']+'/junit.xml']+[str(test)+'::'+n for n in names], 'Exact pytest arguments changed')
    return m,p


def require_fresh(m):
    require(not os.path.lexists(m['output_root']), 'Output attempt consumed')
    for name in ('fixture-v2-001-launch.reserved.json','fixture-v2-001-launch.json','FIXTURE_V2_VERIFICATION.json'):
        require(not os.path.lexists(B/name), 'Launch/receipt already consumed')


def authorize(existing=False):
    m,p = inspect(); a = load(B/'REGRESSION_AUTHORIZATION_PENDING.json')
    require(a['status'] == 'APPROVED_FOUR_GATE_FIXTURE_GROUPS_ONLY' and a['researcher_name'] and a['review_date'] and
            a['manifest_sha256'] == sha(B/'REGRESSION_MANIFEST_PENDING.json') and a['resource_policy_sha256'] == m['resource_policy']['sha256'] and
            a['confirmation'] == a['required_confirmation'] == f"I authorize only the four hardened V2 admission-integration fixture groups bound to manifest {sha(B/'REGRESSION_MANIFEST_PENDING.json')}, in fresh session session-fatal-v2-gate-integration-fixtures-v2-001, with private containment, no automatic retry, source calls or learning." and
            a['resource_confirmation'] == a['required_resource_confirmation'] == f"I approve resource policy {m['resource_policy']['sha256']}, process wall 120 seconds, CPU 120/121 seconds and private service 300 seconds, for four-group V2 admission-integration fixture verification only." and
            a['host_setup_authorized'] is True and a['no_automatic_retry'] is True and a['source_calls_authorized'] is False and a['learning_authorized'] is False, 'Separate V2 execution/resource approvals missing')
    if not existing: require_fresh(m)
    return m,a,p


def child():
    import sys
    m,a,p = authorize(existing=True)
    proof = capture(m['host_binding'],p,m['python_path'],sys.argv[1:] == ['child'])
    new_json(Path(m['output_root'])/'child_containment.json',proof)
    (Path(m['output_root'])/'fixture-work').mkdir(exist_ok=False)
    (Path(m['output_root'])/'group-results').mkdir(exist_ok=False)
    return subprocess.run([m['python_path'],'-B','-m','pytest',*m['pytest_arguments']],cwd=ROOT,
                          env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',GATE_FIXTURE_OUTPUT_ROOT=m['output_root'])).returncode


def session():
    from tools.full_rq1_campaign_v3.supervision import run_process
    from .verification import reconcile
    m,a,p = authorize(existing=True); controller_limit(p); host.checked._service_only(m['host_binding'])
    require(not os.path.lexists(m['output_root']) and not os.path.lexists(B/'fixture-v2-001-launch.json'), 'Session already consumed')
    reservation = load(B/'fixture-v2-001-launch.reserved.json')
    require(reservation['manifest_sha256'] == sha(B/'REGRESSION_MANIFEST_PENDING.json') and reservation['authorization_sha256'] == sha(B/'REGRESSION_AUTHORIZATION_PENDING.json') and reservation['no_retry'] is True, 'Session lacks exact launch reservation')
    require(all(os.environ.get(k)==v for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items()), 'Session environment mismatch')
    root = Path(m['output_root']); root.mkdir(exist_ok=False)
    before = host.prepare(m['host_binding'],p); host.verify_snapshot(before,m['host_binding'],p)
    observations = []
    def observe(remaining):
        ids = (Path(m['host_binding']['leaf_cgroups']['worker'])/'cgroup.procs').read_text().split()
        # After pytest starts the leaf may also contain its child. Capture the direct supervised child only.
        for raw in ids:
            try: value = process_identity(int(raw))
            except FileNotFoundError: continue
            if value['ppid'] == os.getpid() and value not in observations: observations.append(value)
    failures = []
    def record_failure(stage, exc):
        import traceback
        failures.append({'stage':stage,'type':type(exc).__name__,'reason':str(exc),'traceback':traceback.format_exc()})
    try:
        rec = run_process(m['command'],ROOT,root/'process',resources(p,m['host_binding'],'worker'),120,120,121,root,p,on_poll=observe)
        new_json(root/'process_receipt.json',rec)
    except BaseException as exc:
        record_failure('supervision',exc)
    try:
        new_json(root/'supervisor_observations.json',observations)
    except BaseException as exc:
        record_failure('observation_write',exc)
    try:
        after = host.readback(m['host_binding'],p,require_empty=True)
        host.verify_snapshot(after,m['host_binding'],p); host.finish(m['host_binding'],p)
        new_json(root/'host_receipt.json',{'before':before,'after':after})
    except BaseException as exc:
        record_failure('cleanup',exc)
        try: host.abort_private(m['host_binding'],p)
        except BaseException as abort_exc: record_failure('abort_private',abort_exc)
    if failures: new_json(root/'session_failures.json',failures)
    require(not any(x.is_symlink() for x in root.rglob('*')), 'Evidence symlink forbidden')
    new_json(root/'file_inventory.json',inventory(root))
    return reconcile(m,a,p,service_receipt=False)


def workflow():
    m,a,p = authorize(); unit = m['host_binding']['service_unit']
    state = subprocess.run(['/usr/bin/systemctl','show',unit,'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
    require(state.returncode == 0 and state.stdout.strip() == 'not-found', 'Dedicated service exists/unknown')
    cmd = ['sudo','/usr/bin/systemd-run','--unit='+unit,'--wait','--collect','--pipe','--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids','--property=DelegateSubgroup=controller','--property=KillMode=control-group','--property=SendSIGKILL=yes','--property=TimeoutStopSec=2s','--property=RuntimeMaxSec=300s','--property=NoNewPrivileges=yes','--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items(): cmd += ['--setenv='+k+'='+v]
    cmd += [m['python_path'],'-B','-m',MODULE,'session']
    hashes = {'manifest_sha256':sha(B/'REGRESSION_MANIFEST_PENDING.json'),'authorization_sha256':sha(B/'REGRESSION_AUTHORIZATION_PENDING.json')}
    new_json(B/'fixture-v2-001-launch.reserved.json',dict(hashes,command=cmd,no_retry=True))
    result = subprocess.run(cmd,cwd=ROOT); new_json(B/'fixture-v2-001-launch.json',dict(hashes,command=cmd,exit_code=result.returncode))
    from .verification import reconcile
    report = reconcile(m,a,p); new_json(B/'FIXTURE_V2_VERIFICATION.json',report)
    return report
