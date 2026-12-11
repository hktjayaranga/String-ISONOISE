"""One guarded phase/session, using the inherited immutable V3 scheduler and host."""
import os,signal,time,subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,new_json
from tools.full_rq1_campaign_v3 import host,runner
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import copy_exact
from .admission import B, SEAL, inspect_overlay
from .admission import authorize as raw_authorize


def authorize(manifest_path,auth_path,phase):
    m,a,p=raw_authorize(manifest_path,auth_path,phase)
    a=dict(a,permitted_job_ids=a['classifier_permitted_job_ids'],session_job_limit=114,
           session_wall_seconds=a['classifier_session_wall_seconds'])
    return m,a,p


class Backend:
    def __init__(self,m,p):self.m,self.p=m,p
    def __call__(self,job,folder):
        require(job['phase']=='LEARNING','Classifier continuation permits zero metadata imports')
        from .executor import RealExecutor
        return RealExecutor(self.m,self.p,self.m['output_root'])(job,folder)


def inspect(manifest_path=None):
    seal=inspect_overlay(SEAL)
    return {'status':'STATIC_CLASSIFIER_BINDINGS_PASS','source_files':len(seal['source_sha256']),
            'execution_authorized':False}


def session(manifest_path,auth_path,phase,resume_path=None,host_only=False):
    m,a,p=authorize(manifest_path,auth_path,phase)
    require(resume_path is not None and a.get('classifier_resume') and str(bound(a['classifier_resume']))==str(Path(resume_path).resolve()),'Exact separately approved resume record required')
    m=dict(m,_manifest_path=str(manifest_path),_manifest_sha256=sha(manifest_path),_authorization_path=str(auth_path))
    a=dict(a,_authorization_path=str(auth_path),_authorization_sha256=sha(auth_path))
    resume=load(resume_path) if resume_path else None
    if resume:runner.validate_resume(m,a,resume)
    expected=dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C')
    require(all(os.environ.get(k)==v for k,v in expected.items()),'Service environment changed')
    controller_limit(p);host.checked._service_only(m['host_binding'])
    receipt=Path(m['host_readiness_root'])/(a['session_id']+'.json')
    require(not receipt.exists() and not receipt.is_symlink() and receipt.resolve()==receipt,'Readiness already consumed or linked')
    before=host.prepare(m['host_binding'],p);host.verify_snapshot(before,m['host_binding'],p);host.finish(m['host_binding'],p)
    new_json(receipt,{'status':'HOST_READY_ONLY','manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),
             'session_id':a['session_id'],'snapshot':before,'unix_time':time.time(),'workloads_executed':0})
    if host_only:return {'status':'HOST_READY_ONLY','workloads_executed':0}
    host.verify_readiness(receipt,manifest_path,auth_path,m,p)
    previous=signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt()))
    try:return runner.run_core(m,a,p,m['output_root'],Backend(m,p),resume_record=resume)
    finally:signal.signal(signal.SIGTERM,previous)


def workflow(manifest_path,auth_path,phase,resume_path=None):
    m,a,p=authorize(manifest_path,auth_path,phase)
    require(resume_path is not None and a.get('classifier_resume') and str(bound(a['classifier_resume']))==str(Path(resume_path).resolve()),'Exact separately approved resume record required')
    receipt=B/(a['session_id']+'-launch.json');reservation=receipt.with_suffix('.reserved.json')
    require(not receipt.exists() and not reservation.exists() and not receipt.is_symlink() and not reservation.is_symlink(),'Launch consumed; no automatic retry')
    if resume_path:runner.validate_resume(dict(m,_manifest_sha256=sha(manifest_path)),a,load(resume_path))
    root=Path(m['output_root'])
    if not root.exists():require(resume_path is None,'Resume cannot replace evidence')
    elif phase!='FULL' and not resume_path:require(False,'Existing phase requires separately checkpoint-bound resume')
    state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
    require(state.returncode==0 and state.stdout.strip()=='not-found','Dedicated service exists or status unknown; do not stop/reuse it')
    command=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
      '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids','--property=DelegateSubgroup=controller',
      '--property=KillMode=control-group','--property=SendSIGKILL=yes','--property=TimeoutStopSec=2s',
      '--property=RuntimeMaxSec='+str(a['session_wall_seconds'])+'s','--property=NoNewPrivileges=yes','--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():command+=['--setenv='+k+'='+v]
    command += [m['python_path'],'-B','-m','tools.full_rq1_seven_subject_fatal_v1','session','--manifest',str(manifest_path),'--authorization',str(auth_path),'--phase',phase]
    if resume_path:command+=['--resume-authorization',str(resume_path)]
    new_json(reservation,{'manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),'command':command,'no_retry':True})
    result=subprocess.run(command,cwd=ROOT);new_json(receipt,{'command':command,'exit_code':result.returncode})
    from .verification import reconcile
    check=reconcile(manifest_path);new_json(B/(a['session_id']+'-verification.json'),check)
    return dict(check,service_exit_code=result.returncode)


REG_MANIFEST = B/'REGRESSION_MANIFEST_PENDING.json'
REG_AUTH = B/'REGRESSION_AUTHORIZATION_PENDING.json'


def regression_inspect():
    import ast
    seal = inspect_overlay(); m = load(REG_MANIFEST)
    require(m['implementation_seal_sha256'] == sha(SEAL) and
            m['resource_policy']['sha256'] == '63c271fabe8039f7221ac0981dc3bf04add49ac47d63617e4f3f5f88a4dd02d7' and
            m['source_execution_permitted'] is False and m['learning_execution_permitted'] is False,
            'Focused regression binding mismatch')
    p = load(bound(m['resource_policy']))
    unit = 'string-isonoise-seven-native-fatal-regression-v1-001.service'
    cg = '/system.slice/'+unit; base = '/sys/fs/cgroup'+cg
    require(m['host_binding'] == {'service_unit': unit, 'control_group': cg,
        'service_cgroup': base, 'controller_cgroup': base+'/controller', 'fixture_cgroup': base+'/fixture',
        'service_uid': 1000, 'leaf_cgroups': {k: base+'/fixture/'+k for k in ('worker', 'call', 'evaluation')}} and
        m['python_path'] == str(ROOT/'.venv/bin/python') and p['run_wall_seconds'] == 120 and
        p['service_seconds_per_job'] == 300 and p['concurrency'] == 1,
        'Exact regression containment/resource binding changed')
    require(sha(m['test_file']) == m['test_sha256'] and len(m['test_ids']) == len(set(m['test_ids'])) == 16 and
            m['test_ids'] == [n.name for n in ast.parse(Path(m['test_file']).read_text()).body
                              if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')], 'Exact tests changed')
    for p, h in m['dependencies'].items(): require(sha(p) == h, 'Regression dependency changed')
    require(m['command'] == [m['python_path'], '-B', '-m', 'tools.full_rq1_seven_subject_fatal_v1', 'regression-child'] and
            m['pytest_environment'] == {'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'} and
            m['pytest_arguments'] == ['-q', '-c', '/dev/null', '--noconftest', '-p', 'no:cacheprovider',
             '--basetemp='+m['output_root']+'/pytest-temp', '-o', 'tmp_path_retention_count=0',
             '--junitxml='+m['output_root']+'/junit.xml']+[m['test_file']+'::'+n for n in m['test_ids']], 'Regression command changed')
    require(m['output_root'] == str(ROOT/'data/full-rq1-seven-native-fatal-regression-v1-001') and
            Path(m['output_root']).resolve() == Path(m['output_root']) and
            m['host_binding']['service_unit'] == 'string-isonoise-seven-native-fatal-regression-v1-001.service',
            'Regression namespace changed')
    return m, load(bound(m['resource_policy']))


def regression_authorize(*, existing=False):
    m, p = regression_inspect(); a = load(REG_AUTH)
    require(a['status'] == 'APPROVED_FATAL_CLASSIFIER_REGRESSION_ONLY' and a['researcher_name'] and a['review_date'] and
            a['manifest_sha256'] == sha(REG_MANIFEST) and a['resource_policy_sha256'] == m['resource_policy']['sha256'] and
            a['confirmation'] == a['required_confirmation'] ==
            f"I authorize only the 16 native CharacterFuzz zero-iteration classifier V1 regression cases bound to manifest {sha(REG_MANIFEST)}, in one private create-only attempt, with no automatic retry, source calls or learning." and
            a['resource_confirmation'] == a['required_resource_confirmation'] ==
            f"I approve resource policy {m['resource_policy']['sha256']}, process wall 120 seconds, CPU 120/121 seconds and private service 300 seconds, for native fatal-classifier V1 regressions only." and
            a['host_setup_authorized'] is True and a['no_automatic_retry'] is True,
            'Separate regression execution/resource approvals absent')
    if not existing:
        require(not Path(m['output_root']).exists() and not Path(m['output_root']).is_symlink(), 'Consumed regression attempt')
    return m, a, p


def regression_child():
    import subprocess
    m, _, p = regression_authorize(existing=True)
    from tools.full_rq1_validation_v4.contract import verify_cgroup
    from tools.full_rq1_campaign_v3.executor import resources
    verify_cgroup(resources(p, m['host_binding'], 'worker'))
    result = subprocess.run([m['python_path'], '-B', '-m', 'pytest', *m['pytest_arguments']], cwd=ROOT,
                            env=dict(os.environ, **m['pytest_environment']))
    return result.returncode


def regression_session():
    from tools.full_rq1_campaign_v3.executor import resources
    from tools.full_rq1_campaign_v3.supervision import run_process
    m, a, p = regression_authorize(); controller_limit(p); host.checked._service_only(m['host_binding'])
    expected = dict(p['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C')
    require(all(os.environ.get(k) == v for k, v in expected.items()), 'Private regression environment mismatch')
    root = Path(m['output_root']); root.mkdir(exist_ok=False)
    before = host.prepare(m['host_binding'], p); host.verify_snapshot(before, m['host_binding'], p)
    try:
        rec = run_process(m['command'], ROOT, root/'process', resources(p, m['host_binding'], 'worker'),
                          120, 120, 121, root, p)
        new_json(root/'process_receipt.json', rec)
    finally:
        try:
            after = host.readback(m['host_binding'], p, require_empty=True)
        except BaseException:
            host.abort_private(m['host_binding'], p)
            raise
        host.verify_snapshot(after, m['host_binding'], p); host.finish(m['host_binding'], p)
        new_json(root/'host_receipt.json', {'before': before, 'after': after})
    from tools.full_rq1_campaign_v3.common import inventory
    require(not any(x.is_symlink() for x in root.rglob('*')), 'Regression symlink forbidden; preserve failure evidence')
    new_json(root/'file_inventory.json', inventory(root))
    return regression_verify(require_service_receipt=False)['all_passed']


def regression_verify(*, require_service_receipt=True):
    import xml.etree.ElementTree as ET
    from tools.full_rq1_campaign_v3.common import inventory
    m, a, p = regression_authorize(existing=True); root = Path(m['output_root'])
    require(load(root/'file_inventory.json') == inventory(root), 'Regression evidence changed')
    rec = load(root/'process_receipt.json'); doc = ET.parse(root/'junit.xml').getroot()
    cases = list(doc.iter('testcase')); names = [c.attrib['name'] for c in cases]
    counts = {tag: sum(len(c.findall(tag)) for c in cases) for tag in ('failure', 'error', 'skipped')}
    require(names == m['test_ids'] and len(cases) == 16, 'Wrong or incomplete regression cases')
    h = load(root/'host_receipt.json')
    for stage in ('before', 'after'): host.verify_snapshot(h[stage], m['host_binding'], p)
    require(rec['argv'] == m['command'] and rec['wall_limit_seconds'] == 120 and
            rec['cgroup_path'] == m['host_binding']['leaf_cgroups']['worker'], 'Regression process scope mismatch')
    for key in ('stdout', 'stderr'):
        require(Path(rec[key+'_path']) == root/'process'/(key+'.bin') and
                sha(rec[key+'_path']) == rec[key+'_sha256'], 'Regression stream changed')
    service_exit = load(B/'regression-v1-001-launch.json')['exit_code'] if require_service_receipt else None
    passed = not any(counts.values()) and rec['returncode'] == 0 and not rec['timed_out'] and not rec['output_cap_hit'] and rec['resource_stop'] is None and (not require_service_receipt or service_exit == 0)
    return {'status': 'SIXTEEN_NATIVE_FATAL_CLASSIFIER_REGRESSIONS_RECONCILED' if passed else 'REGRESSION_FAILED_NO_RETRY',
            'all_passed': passed, 'passed': 16-sum(counts.values()), 'failed': counts['failure'],
            'errors': counts['error'], 'skipped': counts['skipped'], 'source_calls': 0, 'learning_runs': 0,
            'implementation_seal_sha256': sha(SEAL), 'authorization_sha256': sha(REG_AUTH),
            'file_inventory_sha256': sha(root/'file_inventory.json'), 'service_exit_code': service_exit}


def regression_workflow():
    m, a, p = regression_authorize(); reservation = B/'regression-v1-001-launch.reserved.json'
    receipt = B/'regression-v1-001-launch.json'
    require(not any(x.exists() or x.is_symlink() for x in (reservation, receipt)), 'Regression launch consumed')
    state = subprocess.run(['/usr/bin/systemctl', 'show', m['host_binding']['service_unit'], '--property=LoadState', '--value'], capture_output=True, text=True, timeout=10)
    require(state.returncode == 0 and state.stdout.strip() == 'not-found', 'Private regression service exists or unknown')
    cmd = ['sudo', '/usr/bin/systemd-run', '--unit='+m['host_binding']['service_unit'], '--wait', '--collect', '--pipe',
           '--uid=thilina-jayaranga', '--gid=thilina-jayaranga', '--property=Delegate=cpu memory pids',
           '--property=DelegateSubgroup=controller', '--property=KillMode=control-group', '--property=SendSIGKILL=yes',
           '--property=TimeoutStopSec=2s', '--property=RuntimeMaxSec=300s', '--property=NoNewPrivileges=yes', '--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C').items(): cmd += ['--setenv='+k+'='+v]
    cmd += [m['python_path'], '-B', '-m', 'tools.full_rq1_seven_subject_fatal_v1', 'regression-session']
    new_json(reservation, {'manifest_sha256': sha(REG_MANIFEST), 'authorization_sha256': sha(REG_AUTH), 'command': cmd, 'no_retry': True})
    result = subprocess.run(cmd, cwd=ROOT); new_json(receipt, {'command': cmd, 'exit_code': result.returncode})
    report = regression_verify(); new_json(B/'REGRESSION_VERIFICATION.json', report)
    return report
