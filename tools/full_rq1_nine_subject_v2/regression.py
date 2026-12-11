"""One separately authorized, synthetic/artifact-only regression session.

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
from .qualification import extension

def scope_binding():
    path=ROOT/'assessments/full-rq1-nine-subject-qualification-v2-20261119/IMPLEMENTATION_SCOPE.json'
    scope=load(path)
    require(scope['execution_authorized'] is False and scope['preparation_only'] is True,
            'Implementation preparation is not execution approval')
    return {'path':str(path),'sha256':sha(path)}

B=ROOT/'assessments/full-rq1-nine-subject-qualification-v2-20261119'
MANIFEST=B/'REGRESSION_MANIFEST_PENDING.json'
AUTH=B/'REGRESSION_AUTHORIZATION_PENDING.json'
POLICY_SHA='63c271fabe8039f7221ac0981dc3bf04add49ac47d63617e4f3f5f88a4dd02d7'


def execution_confirmation(mh):
    return f'I authorize only the 20 shared nine-subject qualification/replay V2 regression cases bound to manifest {mh}, in one private create-only attempt, with no automatic retry, source calls or Grammar2Fix learning.'


def resource_confirmation():
    return f'I approve resource policy {POLICY_SHA}, including a 120-second regression process limit, 120/121-second CPU limits and 300-second private service ceiling, for nine-subject qualification/replay V2 regressions only.'


def inspect():
    m=load(MANIFEST);p=load(bound(m['resource_policy']))
    require(m['kind']=='TWENTY_NINE_SUBJECT_QUALIFICATION_REGRESSIONS_ONLY' and m['extension_sha256']==extension() and
            m['implementation_scope']==scope_binding() and
            Path(m['test_file'])==B/'test_nine_subject_qualification_v2.py' and sha(m['test_file'])==m['test_sha256'] and
            m['source_execution_permitted'] is False and m['learning_execution_permitted'] is False,
            'Regression code/test/approval bindings changed')
    require(m['resource_policy']['sha256']==POLICY_SHA and p['run_wall_seconds']==120 and
            p['service_seconds_per_job']==300 and p['aggregate_fixture_memory_bytes']==2147483648 and
            p['aggregate_fixture_swap_bytes']==0 and p['aggregate_fixture_max_pids']==32 and
            p['per_process_address_space_bytes']==1610612736 and p['concurrency']==1,
            'Exact synthetic resource contract changed')
    require(m['command']==[m['python_path'],'-B','-m','tools.full_rq1_nine_subject_v2.regression','pytest-child'] and
            m['python_path']==str(ROOT/'.venv/bin/python') and len(m['test_ids'])==len(set(m['test_ids']))==20 and
            m['pytest_arguments']==['-q','-c','/dev/null','--noconftest','-p','no:cacheprovider',
                '--junitxml='+m['output_root']+'/junit.xml']+[m['test_file']+'::'+name for name in m['test_ids']],
            'Exact finite regression command changed')
    for f,h in load(bound(m['dependencies'])).items():require(sha(f)==h,'Frozen regression dependency changed: '+f)
    for f,h in m['fixtures'].items():require(sha(f)==h,'Saved-model fixture changed: '+f)
    require(m['output_root']==str(ROOT/'data/full-rq1-nine-subject-qualification-regression-v2-001') and
            m['attempt_id']=='nine-subject-qualification-regression-v2-001' and Path(m['output_root']).resolve()==Path(m['output_root']) and
            m['test_cpu_limits']=={'soft_seconds':120,'hard_seconds':121},'Create-only regression namespace changed')
    unit='string-isonoise-nine-qualification-regression-001.service';cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    require(m['host_binding']=={'service_unit':unit,'control_group':cg,'service_cgroup':base,
        'controller_cgroup':base+'/controller','fixture_cgroup':base+'/fixture','service_uid':1000,
        'leaf_cgroups':{k:base+'/fixture/'+k for k in ('worker','call','evaluation')}},'Private service identity changed')
    require(Path(sys.executable).resolve()==Path(m['python_path']).resolve(),'Pinned interpreter required')
    return m,p


def authorize(existing=False):
    m,p=inspect();a=load(AUTH)
    require(a.get('status')=='APPROVED_NINE_SUBJECT_REGRESSION_ONLY' and a.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a.get('manifest_sha256')==sha(MANIFEST) and a.get('resource_policy_sha256')==POLICY_SHA and
            a.get('confirmation')==execution_confirmation(sha(MANIFEST)) and
            a.get('resource_confirmation')==resource_confirmation() and a.get('host_setup_authorized') is True and
            a.get('no_automatic_retry') is True and a.get('output_root')==m['output_root'],
            'Separate exact regression execution/resource approval pending')
    root=Path(m['output_root'])
    if not existing:require(not root.exists() and not root.is_symlink(),'Regression attempt consumed; no retry')
    return m,a,p


def pytest_child():
    m,a,p=authorize(existing=True);root=Path(m['output_root'])
    membership=Path('/proc/self/cgroup').read_text().splitlines()
    cg=m['host_binding']['leaf_cgroups']['worker'].removeprefix('/sys/fs/cgroup')
    require('0::'+cg in membership,'Regression tests must execute in exact contained worker leaf')
    require(load(root/'request.json')=={'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH)},
            'Child is not bound to the fresh host controller')
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
    import pytest
    new_json(root/'versions.json',{'python':sys.version,'pytest':pytest.__version__,
                                 'interpreter_sha256':sha(m['python_path']),'test_sha256':sha(m['test_file']),
                                 'plugin_autoload_disabled':True})
    return pytest.main(m['pytest_arguments'])


def session():
    m,a,p=authorize();root=Path(m['output_root'])
    expected=dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C')
    require(all(os.environ.get(k)==v for k,v in expected.items()),'Controlled environment mismatch')
    controller_limit(p);host.checked._service_only(m['host_binding'])
    require(shutil.disk_usage(root.parent).free>=p['minimum_free_disk_bytes'],'Disk reserve insufficient')
    root.mkdir(exist_ok=False)
    new_json(root/'request.json',{'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH)})
    copy_exact(MANIFEST,root/'manifest.json',sha(MANIFEST));copy_exact(AUTH,root/'authorization.json',sha(AUTH))
    before=after=None;error=None;process=None;cleanup=False
    previous=signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        before=host.prepare(m['host_binding'],p);host.verify_snapshot(before,m['host_binding'],p)
        new_json(root/'readiness.json',{'status':'HOST_READY_ONLY','snapshot':before,'workloads_executed':0,'unix_time':time.time()})
        require(sha(MANIFEST)==load(root/'request.json')['manifest_sha256'] and
                sha(AUTH)==load(root/'request.json')['authorization_sha256'],'Approval changed before process')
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


def verify():
    m,a,p=authorize(existing=True);root=Path(m['output_root'])
    require(load(root/'file_inventory.json')==inventory(root),'Raw evidence inventory changed or has symlinks')
    require(sha(root/'manifest.json')==sha(MANIFEST) and sha(root/'authorization.json')==sha(AUTH),
            'Executed authority snapshots changed')
    require(load(root/'request.json')=={'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH)},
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
    require(len(names)==20 and len(set(names))==20 and set(names)==set(m['test_ids']),'Twenty exact regression identities required')
    counts={tag:sum(c.find(tag) is not None for c in cases) for tag in ('failure','error','skipped')}
    passed=sum(all(c.find(tag) is None for tag in ('failure','error','skipped')) for c in cases);terminal=load(root/'terminal.json')
    ok=(passed==20 and all(v==0 for v in counts.values()) and process['returncode']==0 and
        not process['timed_out'] and not process['output_cap_hit'] and process['resource_stop'] is None and
        terminal['error'] is None and terminal['process_returncode']==0)
    scopes=[load(root/('scope-'+name+'.json')) for name in m['test_ids']]
    require(all(s['test_id']==name and s['source_and_learning_entrypoints_blocked'] is True and
                s['source_executions']==0 and s['learning_runs']==0 and not s['blocked_requests']
                for name,s in zip(m['test_ids'],scopes,strict=True)), 'Unexpected execution request in regression phase')
    # Preservation and fixture fingerprints are part of inspect(), also after tests.
    return {'status':'TWENTY_NINE_SUBJECT_REGRESSIONS_RECONCILED' if ok else 'REGRESSION_FAILURES_RECONCILED',
            'passed':passed,'failed':counts['failure'],'errored':counts['error'],'skipped':counts['skipped'],
            'process_exit_code':process['returncode'],'inventory_sha256':sha(root/'file_inventory.json'),
            'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH),'final_symlinks':0,
            'source_calls':0,'learning_runs':0,'all_passed':ok}


def workflow():
    m,a,p=authorize();receipt=Path(m['launch_receipt'])
    require(not receipt.exists() and not receipt.is_symlink() and not receipt.with_suffix('.reserved.json').exists() and not receipt.with_suffix('.reserved.json').is_symlink(),
            'Regression launch consumed; no retry')
    state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
    require(state.returncode==0 and state.stdout.strip()=='not-found','Service exists or availability unknown; do not stop/reuse it')
    new_json(receipt.with_suffix('.reserved.json'),{'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH),'no_retry':True})
    cmd=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
         '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids',
         '--property=DelegateSubgroup=controller','--property=KillMode=control-group','--property=SendSIGKILL=yes',
         '--property=TimeoutStopSec=2s','--property=RuntimeMaxSec=300s','--property=NoNewPrivileges=yes',
         '--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():cmd+=['--setenv='+k+'='+v]
    cmd += [m['python_path'],'-B','-m','tools.full_rq1_nine_subject_v2.regression','session']
    result=subprocess.run(cmd,cwd=ROOT)
    new_json(receipt,{'command':cmd,'exit_code':result.returncode,'manifest_sha256':sha(MANIFEST),'authorization_sha256':sha(AUTH)})
    evidence=verify();new_json(Path(m['verification_receipt']),evidence)
    print(json.dumps(evidence,sort_keys=True))
    return 0 if result.returncode==0 and evidence['all_passed'] else 2


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['inspect','static-check','workflow','session','pytest-child','verify'])
    a=parser.parse_args(argv)
    try:
        if a.command=='inspect':inspect();result={'status':'STATIC_REGRESSION_BINDINGS_PASS','tests':20,'execution_authorized':False}
        elif a.command=='static-check':authorize();result={'status':'STATIC_AUTHORIZATION_PASS','tests':20,'phase':'NINE_SUBJECT_REGRESSION'}
        elif a.command=='workflow':return workflow()
        elif a.command=='session':return session()
        elif a.command=='pytest-child':return pytest_child()
        else:
            result=verify();print(json.dumps(result,sort_keys=True));return 0 if result['all_passed'] else 2
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc),'type':type(exc).__name__}));return 2
if __name__=='__main__':raise SystemExit(main())
