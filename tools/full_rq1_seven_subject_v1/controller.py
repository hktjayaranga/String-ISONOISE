"""One guarded phase/session, using the inherited immutable V3 scheduler and host."""
import os,signal,time,subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,new_json
from tools.full_rq1_campaign_v3 import host,runner
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import copy_exact
from .scope import inputs
from .admission import authorize


class Backend:
    def __init__(self,m,p):self.m,self.p=m,p
    def __call__(self,job,folder):
        m,p=self.m,self.p
        if job['phase']=='LEARNING':
            from .replay_executor import RealExecutor
            return RealExecutor(m,p,m['output_root'])(job,folder)
        require(job in m['plan']['preflight'],'Unknown metadata-only import')
        row=next(s for s in __import__('tools.full_rq1_nine_subject_v3.scope',fromlist=['inputs']).inputs()['subjects'] if s['canonical_identity']==job['subject']);truth=row['training_truth']
        copy_exact(bound(truth),Path(folder)/'preflight_truth.json',truth['sha256'])
        new_json(Path(folder)/'qualification_import.json',{'truth':truth,'new_source_calls':0,'historical_learning_reuse':False})
        return {'status':'VERIFIED_PREFLIGHT','metrics':None,'metadata_import_only':True,'new_source_calls':0}


def inspect(manifest_path):
    from .admission import verify_replay_manifest
    m=load(manifest_path);verify_replay_manifest(m,require_gates=False)
    return {'status':'STATIC_PACKAGE_BINDINGS_PASS','phase':m['kind'],'execution_authorized':False,
            'jobs':len(m['plan']['preparation']) or len(m['plan']['learning'])}


def session(manifest_path,auth_path,phase,resume_path=None,host_only=False):
    m,a,p=authorize(manifest_path,auth_path,phase)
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
    from .scope import B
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
    command += [m['python_path'],'-B','-m','tools.full_rq1_seven_subject_v1','session','--manifest',str(manifest_path),'--authorization',str(auth_path),'--phase',phase]
    if resume_path:command+=['--resume-authorization',str(resume_path)]
    new_json(reservation,{'manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),'command':command,'no_retry':True})
    result=subprocess.run(command,cwd=ROOT);new_json(receipt,{'command':command,'exit_code':result.returncode})
    from .analysis import reconcile
    check=reconcile(manifest_path);new_json(B/(a['session_id']+'-verification.json'),check)
    return dict(check,service_exit_code=result.returncode)


"""One separately authorized, synthetic/artifact-only regression regression_session.

No source, collection, compiler, learner or continuation execution command exists.
"""
import argparse,json,os,shutil,signal,subprocess,time,sys,re
from pathlib import Path
import xml.etree.ElementTree as ET
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,new_json,inventory
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_campaign_v3.executor import resources,copy_exact
from tools.full_rq1_campaign_v3.supervision import run_process
from tools.full_rq1_campaign_v3.host_session import controller_limit
from .scope import extension

def regression_scope_binding():
    from .scope import S, inputs
    inputs()
    path=S/'IMPLEMENTATION_AUTHORIZATION_PENDING.json'
    return {'path':str(path),'sha256':sha(path)}

REG_B=ROOT/'assessments/full-rq1-seven-subject-implementation-v1-20261120'
REG_MANIFEST=REG_B/'REGRESSION_MANIFEST_PENDING.json'
REG_AUTH=REG_B/'REGRESSION_AUTHORIZATION_PENDING.json'
REG_POLICY_SHA='63c271fabe8039f7221ac0981dc3bf04add49ac47d63617e4f3f5f88a4dd02d7'


def regression_execution_confirmation(mh):
    return f'I authorize only the 16 focused seven-subject adapter V1 regression cases bound to manifest {mh}, in one private create-only attempt, with no automatic retry, source calls or Grammar2Fix learning.'


def regression_resource_confirmation():
    return f'I approve resource policy {REG_POLICY_SHA}, including a 120-second regression process limit, 120/121-second CPU limits and 300-second private service ceiling, for seven-subject adapter V1 regressions only.'


def regression_inspect():
    m=load(REG_MANIFEST);p=load(bound(m['resource_policy']))
    require(m['kind']=='SIXTEEN_SEVEN_SUBJECT_ADAPTER_REGRESSIONS_ONLY' and m['extension_sha256']==extension() and
            m['implementation_scope']==regression_scope_binding() and
            Path(m['test_file'])==ROOT/'tests/unit/test_full_rq1_seven_subject_v1.py' and sha(m['test_file'])==m['test_sha256'] and
            m['source_execution_permitted'] is False and m['learning_execution_permitted'] is False,
            'Regression code/test/approval bindings changed')
    require(m['resource_policy']['sha256']==REG_POLICY_SHA and p['run_wall_seconds']==120 and
            p['service_seconds_per_job']==300 and p['aggregate_fixture_memory_bytes']==2147483648 and
            p['aggregate_fixture_swap_bytes']==0 and p['aggregate_fixture_max_pids']==32 and
            p['per_process_address_space_bytes']==1610612736 and p['concurrency']==1,
            'Exact synthetic resource contract changed')
    require(m['command']==[m['python_path'],'-B','-m','tools.full_rq1_seven_subject_v1','regression-child'] and
            m['python_path']==str(ROOT/'.venv/bin/python') and len(m['test_ids'])==len(set(m['test_ids']))==16 and
            m['pytest_arguments']==['-q','-c','/dev/null','--noconftest','-p','no:cacheprovider',
                '--junitxml='+m['output_root']+'/junit.xml']+[m['test_file']+'::'+name for name in m['test_ids']],
            'Exact finite regression command changed')
    require(load(bound(m['implementation_inventory']))==dict(extension(),**{m['test_file']:m['test_sha256']}),'Focused source inventory mismatch')
    for f,h in load(bound(m['dependencies'])).items():require(sha(f)==h,'Frozen regression dependency changed: '+f)
    for f,h in m['fixtures'].items():require(sha(f)==h,'Saved-model fixture changed: '+f)
    require(m['output_root']==str(ROOT/'data/full-rq1-seven-subject-adapter-regression-v1-001') and
            m['attempt_id']=='seven-subject-adapter-regression-v1-001' and Path(m['output_root']).resolve()==Path(m['output_root']) and
            m['test_cpu_limits']=={'soft_seconds':120,'hard_seconds':121},'Create-only regression namespace changed')
    unit='string-isonoise-seven-adapter-regression-v1-001.service';cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    require(m['host_binding']=={'service_unit':unit,'control_group':cg,'service_cgroup':base,
        'controller_cgroup':base+'/controller','fixture_cgroup':base+'/fixture','service_uid':1000,
        'leaf_cgroups':{k:base+'/fixture/'+k for k in ('worker','call','evaluation')}},'Private service identity changed')
    require(Path(sys.executable).resolve()==Path(m['python_path']).resolve(),'Pinned interpreter required')
    from .manifest import validate
    validate(load(REG_B/'LEARNING_MANIFEST_PENDING.json'))
    return m,p


def regression_authorize(existing=False):
    m,p=regression_inspect();a=load(REG_AUTH)
    require(a.get('status')=='APPROVED_SEVEN_SUBJECT_REGRESSION_ONLY' and a.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a.get('manifest_sha256')==sha(REG_MANIFEST) and a.get('resource_policy_sha256')==REG_POLICY_SHA and
            a.get('confirmation')==regression_execution_confirmation(sha(REG_MANIFEST)) and
            a.get('resource_confirmation')==regression_resource_confirmation() and a.get('host_setup_authorized') is True and
            a.get('no_automatic_retry') is True and a.get('output_root')==m['output_root'],
            'Separate exact regression execution/resource approval pending')
    root=Path(m['output_root'])
    if not existing:require(not root.exists() and not root.is_symlink(),'Regression attempt consumed; no retry')
    return m,a,p


def regression_pytest_child():
    m,a,p=regression_authorize(existing=True);root=Path(m['output_root'])
    membership=Path('/proc/self/cgroup').read_text().splitlines()
    cg=m['host_binding']['leaf_cgroups']['worker'].removeprefix('/sys/fs/cgroup')
    require('0::'+cg in membership,'Regression tests must execute in exact contained worker leaf')
    require(load(root/'request.json')=={'manifest_sha256':sha(REG_MANIFEST),'authorization_sha256':sha(REG_AUTH)},
            'Child is not bound to the fresh host controller')
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
    import pytest
    new_json(root/'versions.json',{'python':sys.version,'pytest':pytest.__version__,
                                 'interpreter_sha256':sha(m['python_path']),'test_sha256':sha(m['test_file']),
                                 'plugin_autoload_disabled':True})
    return pytest.main(m['pytest_arguments'])


def regression_session():
    m,a,p=regression_authorize();root=Path(m['output_root'])
    expected=dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C')
    require(all(os.environ.get(k)==v for k,v in expected.items()),'Controlled environment mismatch')
    controller_limit(p);host.checked._service_only(m['host_binding'])
    require(shutil.disk_usage(root.parent).free>=p['minimum_free_disk_bytes'],'Disk reserve insufficient')
    root.mkdir(exist_ok=False)
    new_json(root/'request.json',{'manifest_sha256':sha(REG_MANIFEST),'authorization_sha256':sha(REG_AUTH)})
    copy_exact(REG_MANIFEST,root/'manifest.json',sha(REG_MANIFEST));copy_exact(REG_AUTH,root/'authorization.json',sha(REG_AUTH))
    before=after=None;error=None;process=None;cleanup=False
    previous=signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        before=host.prepare(m['host_binding'],p);host.verify_snapshot(before,m['host_binding'],p)
        new_json(root/'readiness.json',{'status':'HOST_READY_ONLY','snapshot':before,'workloads_executed':0,'unix_time':time.time()})
        require(sha(REG_MANIFEST)==load(root/'request.json')['manifest_sha256'] and
                sha(REG_AUTH)==load(root/'request.json')['authorization_sha256'],'Approval changed before process')
        process=run_process(m['command'],ROOT,root/'pytest-process',resources(p,m['host_binding'],'worker'),
                            120,m['test_cpu_limits']['soft_seconds'],m['test_cpu_limits']['hard_seconds'],root,p)
        new_json(root/'pytest_process.json',process)
    except BaseException as exc:error={'type':type(exc).__name__,'reason':str(exc)}
    finally:
        try:
            if before is not None:
                after=host.readback(m['host_binding'],p,require_empty=True)
                host.verify_snapshot(after,m['host_binding'],p);host.finish(m['host_binding'],p);cleanup=True
        except BaseException as exc:
            try:host.abort_private(m['host_binding'],p)
            finally:error={'type':'CLEANUP_FAILURE','reason':str(exc)}
        signal.signal(signal.SIGTERM,previous)
        new_json(root/'host_receipt.json',{'before':before,'after':after,'cleanup_verified':cleanup})
        new_json(root/'terminal.json',{'error':error,'process_returncode':process['returncode'] if process else None,
                                     'test_execution_only':True})
        # No pytest tmp_path fixture is used. No symlink cleanup/deletion is permitted.
        new_json(root/'file_inventory.json',inventory(root))
    return 0 if error is None and process and process['returncode']==0 else 2


def regression_verify():
    m,a,p=regression_authorize(existing=True);root=Path(m['output_root'])
    require(load(root/'file_inventory.json')==inventory(root),'Raw evidence inventory changed or has symlinks')
    require(sha(root/'manifest.json')==sha(REG_MANIFEST) and sha(root/'authorization.json')==sha(REG_AUTH),
            'Executed authority snapshots changed')
    require(load(root/'request.json')=={'manifest_sha256':sha(REG_MANIFEST),'authorization_sha256':sha(REG_AUTH)},
            'Execution request mismatch')
    h=load(root/'host_receipt.json');require(h['cleanup_verified'] is True,'Containment cleanup unverified')
    for s in (h['before'],h['after']):host.verify_snapshot(s,m['host_binding'],p)
    require(h['before']['controller_pid']==h['after']['controller_pid'],'Host controller changed')
    ready=load(root/'readiness.json');require(ready['status']=='HOST_READY_ONLY' and ready['snapshot']==h['before'] and ready['workloads_executed']==0,'Readiness mismatch')
    process=load(root/'pytest_process.json')
    require(process['argv']==m['command'] and process['cgroup_path']==m['host_binding']['leaf_cgroups']['worker'] and process['wall_limit_seconds']==120,'Process command/containment changed')
    for stream in ('stdout','stderr'):require(sha(process[stream+'_path'])==process[stream+'_sha256'],'Raw pytest stream changed')
    version=load(root/'versions.json');require(version['test_sha256']==m['test_sha256'] and version['interpreter_sha256']==sha(m['python_path']) and version['plugin_autoload_disabled'] is True,'Test environment version mismatch')
    cases=ET.parse(root/'junit.xml').findall('.//testcase');names=[c.attrib['name'] for c in cases]
    require(len(names)==16 and len(set(names))==16 and set(names)==set(m['test_ids']),'Sixteen exact regression identities required')
    counts={tag:sum(c.find(tag) is not None for c in cases) for tag in ('failure','error','skipped')}
    passed=sum(all(c.find(tag) is None for tag in ('failure','error','skipped')) for c in cases);terminal=load(root/'terminal.json')
    ok=(passed==16 and all(v==0 for v in counts.values()) and process['returncode']==0 and
        not process['timed_out'] and not process['output_cap_hit'] and process['resource_stop'] is None and
        terminal['error'] is None and terminal['process_returncode']==0)
    scopes=[load(root/('scope-'+name+'.json')) for name in m['test_ids']]
    require(all(s['test_id']==name and s['source_and_learning_entrypoints_blocked'] is True and
                s['source_executions']==0 and s['learning_runs']==0 and not s['blocked_requests']
                for name,s in zip(m['test_ids'],scopes,strict=True)), 'Unexpected execution request in regression phase')
    # Preservation and fixture fingerprints are part of regression_inspect(), also after tests.
    return {'status':'SIXTEEN_SEVEN_SUBJECT_ADAPTER_REGRESSIONS_RECONCILED' if ok else 'REGRESSION_FAILURES_RECONCILED',
            'passed':passed,'failed':counts['failure'],'errored':counts['error'],'skipped':counts['skipped'],
            'process_exit_code':process['returncode'],'inventory_sha256':sha(root/'file_inventory.json'),
            'manifest_sha256':sha(REG_MANIFEST),'authorization_sha256':sha(REG_AUTH),'final_symlinks':0,
            'source_calls':0,'learning_runs':0,'all_passed':ok,'extension_sha256':extension()}


def regression_workflow():
    m,a,p=regression_authorize();receipt=Path(m['launch_receipt'])
    require(not receipt.exists() and not receipt.is_symlink() and not receipt.with_suffix('.reserved.json').exists() and not receipt.with_suffix('.reserved.json').is_symlink(),
            'Regression launch consumed; no retry')
    state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
    require(state.returncode==0 and state.stdout.strip()=='not-found','Service exists or availability unknown; do not stop/reuse it')
    new_json(receipt.with_suffix('.reserved.json'),{'manifest_sha256':sha(REG_MANIFEST),'authorization_sha256':sha(REG_AUTH),'no_retry':True})
    cmd=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
         '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids',
         '--property=DelegateSubgroup=controller','--property=KillMode=control-group','--property=SendSIGKILL=yes',
         '--property=TimeoutStopSec=2s','--property=RuntimeMaxSec=300s','--property=NoNewPrivileges=yes',
         '--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():cmd+=['--setenv='+k+'='+v]
    cmd += [m['python_path'],'-B','-m','tools.full_rq1_seven_subject_v1','regression-session']
    result=subprocess.run(cmd,cwd=ROOT)
    new_json(receipt,{'command':cmd,'exit_code':result.returncode,'manifest_sha256':sha(REG_MANIFEST),'authorization_sha256':sha(REG_AUTH)})
    evidence=regression_verify();new_json(Path(m['verification_receipt']),evidence)
    print(json.dumps(evidence,sort_keys=True))
    return 0 if result.returncode==0 and evidence['all_passed'] else 2

