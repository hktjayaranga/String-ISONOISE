"""Fresh regression-only authority and private session; no learning entrypoint."""
import ast
import os
import subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, bound, sha, require, new_json, inventory
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import resources
from .containment import capture, process_identity

B = ROOT/'assessments/full-rq1-fatal-classifier-regression-launcher-v2-proposal-20261121'
MODULE = 'tools.full_rq1_fatal_regression_launcher_v2'
PROPOSAL_SHA = 'dbe69093adb47c4e2dc0818765b91a0277164f31b29202b31dd4e73fca85fd2e'
INPUT_SHA = 'ab2f7d54306976ba0f7a6ea885dab0f0a6c54d85c9d2dad508635e665a14cce9'
IMPLEMENTATION_AUTH_SHA = '0256f551f7a1e527df2c438f08c1b8abe75a2417ec181bee832aee0a793b91fc'


def inspect():
    require(sha(B/'V2_LAUNCHER_CORRECTION_PROPOSAL.json') == PROPOSAL_SHA and sha(B/'INPUT_BINDINGS.json') == INPUT_SHA and
            sha(B/'IMPLEMENTATION_AUTHORIZATION_PENDING.json') == IMPLEMENTATION_AUTH_SHA, 'Implementation authority changed')
    impl = load(B/'IMPLEMENTATION_AUTHORIZATION_PENDING.json')
    require(impl['implementation_authorized'] is True and impl['confirmation'] == impl['required_confirmation'] and
            not any(impl[k] for k in ('tests_authorized','services_authorized','source_calls_authorized','learning_authorized','continuation_authorized')), 'Implementation boundary changed')
    from tools.full_rq1_seven_subject_fatal_v1.controller import regression_inspect
    original, p = regression_inspect()
    proposal = load(B/'V2_LAUNCHER_CORRECTION_PROPOSAL.json'); inputs = load(B/'INPUT_BINDINGS.json')
    for f,h in inputs['frozen_v1_files'].items(): require(sha(f) == h, 'Preserved V1 evidence changed: '+f)
    seal = load(B/'V2_IMPLEMENTATION_SEAL.json')
    require(set(seal['files']) == set(proposal['new_file_allowlist']), 'Unapproved V2 file set')
    for f,h in seal['files'].items(): require(sha(ROOT/f) == h and not (ROOT/f).is_symlink(), 'V2 source changed')
    m = load(B/'REGRESSION_MANIFEST_PENDING.json')
    for f,h in m['dependencies'].items(): require(sha(f) == h, 'V2 dependency changed: '+f)
    require(m['implementation_seal_sha256'] == sha(B/'V2_IMPLEMENTATION_SEAL.json') and m['original_manifest_sha256'] == inputs['original_regression_manifest']['sha256'], 'Manifest seal changed')
    require(m['resource_policy'] == original['resource_policy'] and m['test_file'] == original['test_file'] and m['test_sha256'] == original['test_sha256'] and m['test_ids'] == original['test_ids'], 'Original classifier cases/resources changed')
    unit = proposal['service_unit']; cg = '/system.slice/'+unit; base = '/sys/fs/cgroup'+cg
    require(m['host_binding'] == dict(service_unit=unit, control_group=cg, service_cgroup=base, controller_cgroup=base+'/controller', fixture_cgroup=base+'/fixture', service_uid=1000, leaf_cgroups={k:base+'/fixture/'+k for k in ('worker','call','evaluation')}), 'Wrong V2 host paths')
    require(m['output_root'] == proposal['paths']['output_root'] and m['python_path'] == original['python_path'] and m['command'] == [m['python_path'],'-B','-m',MODULE,'child'], 'V2 command/namespace changed')
    testpath = ROOT/'tests/unit/test_full_rq1_fatal_regression_launcher_v2.py'
    names = [n.name for n in ast.parse(testpath.read_text()).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    require(m['launcher_test_ids'] == names and len(names) == 8 and len(set(names)) == 8, 'Launcher fixtures changed')
    require(m['pytest_arguments'] == ['-q','-c','/dev/null','--noconftest','-p','no:cacheprovider','--basetemp='+m['output_root']+'/pytest-temp','-o','tmp_path_retention_count=0','--junitxml='+m['output_root']+'/junit.xml']+[m['test_file']+'::'+n for n in m['test_ids']]+[str(testpath)+'::'+n for n in names], 'Pytest command changed')
    return m,p


def require_fresh(m):
    require(not os.path.lexists(m['output_root']), 'Output attempt consumed')
    for name in ('regression-v2-001-launch.reserved.json','regression-v2-001-launch.json','REGRESSION_V2_VERIFICATION.json'):
        require(not os.path.lexists(B/name), 'Launch/receipt already consumed')


def authorize(existing=False):
    m,p = inspect(); a = load(B/'REGRESSION_AUTHORIZATION_PENDING.json')
    require(a['status'] == 'APPROVED_V2_LAUNCHER_REGRESSION_ONLY' and a['researcher_name'] and a['review_date'] and
            a['manifest_sha256'] == sha(B/'REGRESSION_MANIFEST_PENDING.json') and a['resource_policy_sha256'] == m['resource_policy']['sha256'] and
            a['confirmation'] == a['required_confirmation'] == f"I authorize only the 16 unchanged classifier cases and eight V2 launcher fixture groups bound to manifest {sha(B/'REGRESSION_MANIFEST_PENDING.json')}, in fresh session session-seven-native-fatal-regression-v2-001, with private containment, no automatic retry, source calls or learning." and
            a['resource_confirmation'] == a['required_resource_confirmation'] == f"I approve resource policy {m['resource_policy']['sha256']}, process wall 120 seconds, CPU 120/121 seconds and private service 300 seconds, for V2 classifier regression launcher verification only." and
            a['host_setup_authorized'] is True and a['no_automatic_retry'] is True and a['source_calls_authorized'] is False and a['learning_authorized'] is False, 'Separate V2 execution/resource approvals missing')
    if not existing: require_fresh(m)
    return m,a,p


def child():
    import sys
    m,a,p = authorize(existing=True)
    proof = capture(m['host_binding'],p,m['python_path'],sys.argv[1:] == ['child'])
    new_json(Path(m['output_root'])/'child_containment.json',proof)
    return subprocess.run([m['python_path'],'-B','-m','pytest',*m['pytest_arguments']],cwd=ROOT,
                          env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')).returncode


def session():
    from tools.full_rq1_campaign_v3.supervision import run_process
    from .verification import reconcile
    m,a,p = authorize(existing=True); controller_limit(p); host.checked._service_only(m['host_binding'])
    require(not os.path.lexists(m['output_root']) and not os.path.lexists(B/'regression-v2-001-launch.json'), 'Session already consumed')
    reservation = load(B/'regression-v2-001-launch.reserved.json')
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
    new_json(B/'regression-v2-001-launch.reserved.json',dict(hashes,command=cmd,no_retry=True))
    result = subprocess.run(cmd,cwd=ROOT); new_json(B/'regression-v2-001-launch.json',dict(hashes,command=cmd,exit_code=result.returncode))
    from .verification import reconcile
    report = reconcile(m,a,p); new_json(B/'REGRESSION_V2_VERIFICATION.json',report)
    return report
