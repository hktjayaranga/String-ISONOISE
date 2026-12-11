"""Synthetic execution-control tests. No accepted benchmark, learner or final ID dispatch."""
import copy
import errno
import json
import os
from pathlib import Path
import signal
import sys
import threading
import pytest
from tools.final_grid_v1.common import IntegrityError, SafetyError, digest, read, sha
from tools.final_grid_v1.evidence_store import Store, create, audit_journal, study_lock
from tools.final_grid_v1.controller import drive
from tools.final_grid_v1.resources import compare_health, check_health
from tools.final_grid_v1.supervision import run
from tools.final_grid_v1.failure_audit import audit, classify
from tools.final_grid_v1.verification import success

POLICY = dict(default='STOP_STUDY', eligible_only_after_independent_failure_audit=['UNIT_WALL_TIMEOUT', 'UNIT_RESOURCE_LIMIT_WITH_LOCAL_ATTRIBUTION', 'SUBJECT_CRASH_WITH_ROLE_AND_RETURN_CODE'])

def supervised(tmp_path, code, seconds=2):
    return run([sys.executable, '-c', code], tmp_path/'child.log', seconds, fixture=True)

@pytest.mark.parametrize('code,status,rc', [
    ('pass','COMPLETED',0),('raise SystemExit(7)','PROCESS_FAILED',7),
    ('import time;time.sleep(8)','TIMEOUT',-9),
    ('import resource,os,signal;resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.kill(os.getpid(),signal.SIGSEGV)','PROCESS_FAILED',-11),
    ('import resource,sys;resource.setrlimit(resource.RLIMIT_AS,(64*1024**2,64*1024**2))\ntry: bytearray(128*1024**2)\nexcept MemoryError: sys.exit(23)','PROCESS_FAILED',23),
])
def test_supervision(tmp_path, code, status, rc):
    r = supervised(tmp_path, code, .2 if status=='TIMEOUT' else 2)
    assert r['status']==status and r['returncode']==rc and r['cleanup_confirmed']
    assert r['containment']=='FIXTURE_PROCESS_GROUP_ONLY'

def test_no_production_fallback(tmp_path):
    with pytest.raises(IntegrityError, match='requires owned cgroup'):
        run([sys.executable,'-c','pass'],tmp_path/'forbidden',900)
    assert not (tmp_path/'forbidden').exists()

def test_handshake_durable_before_child(tmp_path):
    owner=tmp_path/'owner.json'
    code=f'from pathlib import Path;assert Path({str(owner)!r}).exists()'
    r=run([sys.executable,'-c',code],tmp_path/'log',2,fixture=True,handshake=owner)
    assert r['status']=='COMPLETED' and read(owner)['worker']['pid']>0

def test_interrupt_cleanup(tmp_path):
    timer=threading.Timer(.2,lambda:os.kill(os.getpid(),signal.SIGINT));timer.start()
    try:r=supervised(tmp_path,'import time;time.sleep(8)')
    finally:timer.cancel();timer.join()
    assert r['status']=='INTERRUPTED' and r['cleanup_confirmed']

def test_owned_grandchild_guard(tmp_path):
    pidfile=tmp_path/'grandchild'
    child=f'import os,ctypes,signal,time;ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0);open({str(pidfile)!r},"w").write(str(os.getpid()));time.sleep(8)'
    code=f'import subprocess,sys,time;subprocess.Popen([sys.executable,"-c",{child!r}],start_new_session=True);time.sleep(8)'
    r=supervised(tmp_path,code,.5)
    assert r['status']=='TIMEOUT'
    if pidfile.exists():
        path=Path('/proc')/pidfile.read_text()/'stat'
        assert not path.exists() or path.read_text().rsplit(')',1)[1].split()[0]=='Z'

def test_exclusive_publication_and_preservation(tmp_path):
    f=tmp_path/'receipt';create(f,dict(first=1));before=f.read_bytes()
    with pytest.raises(FileExistsError):create(f,dict(second=2))
    assert f.read_bytes()==before and list(tmp_path.glob('.partial-*'))

def test_global_lock(tmp_path):
    with study_lock(tmp_path/'lock'):
        with pytest.raises(BlockingIOError):
            with study_lock(tmp_path/'lock'):pass

def test_journal_chain_and_torn_tail(tmp_path):
    s=Store(tmp_path/'epoch','SYNTHETIC');s.event('A');s.event('B')
    assert audit_journal(s.root)['event_count']==2
    with (s.root/'journal.jsonl').open('ab') as f:f.write(b'{')
    original=(s.root/'journal.jsonl').read_bytes()
    with pytest.raises((ValueError,IntegrityError)):audit_journal(s.root)
    assert (s.root/'journal.jsonl').read_bytes()==original
    with pytest.raises(FileExistsError):Store(s.root,'SYNTHETIC')

@pytest.mark.parametrize('error',[errno.ENOSPC,errno.EIO,errno.EACCES])
def test_durability_failure_preserves_partial(tmp_path,monkeypatch,error):
    import tools.final_grid_v1.evidence_store as m
    def fail(*a):raise OSError(error,'injected')
    monkeypatch.setattr(m.os,'fsync',fail)
    with pytest.raises(OSError):create(tmp_path/'receipt',{'raw':'SYNTHETIC'})
    assert not (tmp_path/'receipt').exists() and list(tmp_path.glob('.partial-*'))

def sequence(statuses, proofs, failure_at=None):
    calls=[];events=[]
    units=[{'unit_id':'fixture-'+str(i)} for i in range(len(statuses))]
    def gate(u,after=False):
        if not after and failure_at==int(u['unit_id'].split('-')[-1]):raise IntegrityError('injected integrity failure')
    def execute(u):i=int(u['unit_id'].split('-')[-1]);calls.append(i);return {'status':statuses[i]}
    def verify(u,r):return {'status':proofs[int(u['unit_id'].split('-')[-1])]}
    return lambda:drive(units,gate=gate,execute=execute,audit=verify,event=lambda *a,**k:events.append((a,k))), calls, events

def test_eligible_failure_continues_once():
    fn,calls,events=sequence(['TIMEOUT','COMPLETED','COMPLETED'],['PASS_CONTINUE','PASS','PASS'])
    assert fn()=='FINITE_CAMPAIGN_ACCOUNTED' and calls==[0,1,2]

@pytest.mark.parametrize('terminal,proof,expected',[('COMPLETED','FAIL','INDEPENDENT_VERIFICATION_FAILURE'),('PROCESS_FAILED','STOP','TERMINAL_FAILURE'),('TIMEOUT','STOP','TERMINAL_FAILURE')])
def test_fail_closed_sequence(terminal,proof,expected):
    fn,calls,_=sequence([terminal,'COMPLETED'],[proof,'PASS']);assert fn()==expected and calls==[0]

def test_integrity_stops_before_next():
    fn,calls,_=sequence(['COMPLETED']*3,['PASS']*3,failure_at=1)
    with pytest.raises(IntegrityError):fn()
    assert calls==[0]

def test_full_scheduling_is_inert():
    fn,calls,_=sequence(['COMPLETED']*8486,['PASS']*8486)
    assert fn()=='FINITE_CAMPAIGN_ACCOUNTED' and len(calls)==8486

def test_host_oom_and_reboot_stop():
    before={'boot_id':'fixture','global_oom_kill':7}
    compare_health(before,dict(before,global_oom_kill=8),1)
    for after in [dict(before,global_oom_kill=9),dict(before,boot_id='other')]:
        with pytest.raises(SafetyError):compare_health(before,after,1)

@pytest.mark.parametrize('field',['available_memory_bytes','free_disk_bytes','free_inodes'])
def test_health_reserve(field):
    controls=dict(start_available_memory_bytes=3,run_available_memory_bytes=1,min_free_disk_bytes=1,min_free_inodes=1)
    sample=dict(available_memory_bytes=4,free_disk_bytes=4,free_inodes=4);sample[field]=0
    with pytest.raises(SafetyError):check_health(sample,controls,initial=True)

def failure_fixture(tmp_path,status='TIMEOUT',observed='TIMEOUT'):
    from tools.final_grid_v1.common import artifact_list
    create(tmp_path/'request.json',dict(scope='SYNTHETIC_TEST_DATA',unit_id='fixture-only',unit_timeout=.2))
    create(tmp_path/'failed_result.json',dict(unit_id='fixture-only',metrics=None,conditions={}))
    ex=dict(status=observed,returncode=-9,runtime_seconds=.21,timeout_seconds=.2,cleanup_confirmed=True,reap_confirmed=True)
    co=dict(unit_id='fixture-only',status=status,metrics_available=False,execution=ex,artifacts=artifact_list(tmp_path))
    create(tmp_path/'completion.json',co);return co

def test_failure_audit(tmp_path):
    failure_fixture(tmp_path)
    assert audit(tmp_path,POLICY)['status']=='PASS_CONTINUE'
    assert audit(tmp_path,dict(default='STOP_STUDY',eligible_only_after_independent_failure_audit=[]))['status']=='STOP'

@pytest.mark.parametrize('observed',['UNSAFE_SYSTEM','SUPERVISOR_ERROR','INTERRUPTED','UNCLEAN_PROCESS_TREE','PROCESS_FAILED'])
def test_unknown_unsafe_not_eligible(tmp_path,observed):
    failure_fixture(tmp_path,status='PROCESS_FAILED',observed=observed)
    assert audit(tmp_path,POLICY)['status']=='STOP'

def test_failure_corruption_rejected(tmp_path):
    failure_fixture(tmp_path);(tmp_path/'failed_result.json').write_text('{}')
    with pytest.raises(IntegrityError):audit(tmp_path,POLICY)

@pytest.fixture(scope='module')
def synthetic_source(tmp_path_factory):
    from tools.expanded_v9.fixtures import build
    index=read(build(tmp_path_factory.mktemp('synthetic-fixtures')/'data'))
    return next(read(x['path']) for x in index['results'] if read(x['path'])['status']=='COMPLETED' and read(x['path'])['conditions']['SISON']['actual_trusted_queries']>0)

def success_fixture(tmp_path,source):
    from tools.final_grid_v1.common import artifact_list
    from tools.expanded_v9.common import append
    row=copy.deepcopy(source);raw=read(row['raw_evidence']['path']);create(tmp_path/'raw.json',raw)
    row['raw_evidence']=dict(path=str(tmp_path/'raw.json'),sha256=sha(tmp_path/'raw.json'))
    create(tmp_path/'result.json',row);create(tmp_path/'request.json',dict(scope='SYNTHETIC_TEST_DATA',unit_id=row['unit_id'],seed=row['seed'],rate=row['requested_rate'],algorithm_sha256=row['algorithm_sha256'],environment_sha256=row['environment_sha256']))
    truth={tuple(r['input']):r['label'] for r in raw['clean_training']}
    for c in ['NC','RND','SISON','FULL']:
        create(tmp_path/(c+'.condition.json'),dict(summary=row['conditions'][c],training=raw['conditions'][c],validation_predictions=raw['validation_predictions'][c]))
        if c in ['SISON','RND']:
            for x in raw['queries'][c]:
                append(tmp_path/(c+'_trusted_calls.jsonl'),dict(event='STARTED',input=x))
                append(tmp_path/(c+'_trusted_calls.jsonl'),dict(event='RETURNED',input=x,status='LABELLED',label=truth[tuple(x)]))
    create(tmp_path/'completion.json',dict(unit_id=row['unit_id'],status='COMPLETED',metrics_available=True,execution=dict(status='COMPLETED',cleanup_confirmed=True),artifacts=artifact_list(tmp_path)))
    return row

def test_independent_saved_metrics_success(tmp_path,synthetic_source):
    success_fixture(tmp_path,synthetic_source)
    assert success(tmp_path)['status']=='PASS'

@pytest.mark.parametrize('damage',['tp','query','label','hash'])
def test_independent_rejects_corruption(tmp_path,synthetic_source,damage):
    row=success_fixture(tmp_path,synthetic_source)
    if damage=='tp':row['conditions']['SISON']['detection']['tp']+=1
    elif damage=='query':row['query_budget']['RND']+=1
    elif damage=='label':row['conditions']['FULL']['recovery']['FAIL']['tp']+=1
    else:(tmp_path/'raw.json').write_text('{}')
    if damage!='hash':(tmp_path/'result.json').write_text(json.dumps(row))
    if damage!='hash':
        completion=read(tmp_path/'completion.json')
        for artifact in completion['artifacts']:
            if Path(artifact['path']).name=='result.json':artifact['sha256']=sha(tmp_path/'result.json')
        (tmp_path/'completion.json').write_text(json.dumps(completion))
    with pytest.raises((ValueError,IntegrityError,KeyError)):success(tmp_path)

def test_final_worker_rejects_fixture_before_science(tmp_path):
    from tools.final_grid_v1.worker_guard import main
    request=tmp_path/'request';create(request,dict(scope='SYNTHETIC_TEST_DATA'))
    with pytest.raises(IntegrityError,match='governed requests'):main(request,tmp_path/'owner')


def test_finite_scope_precedes_request_dispatch(monkeypatch):
    import tools.final_grid_v1.authorization as a
    monkeypatch.setattr(a,'authorize_campaign',lambda c:True)
    monkeypatch.setattr(a,'read',lambda p:{'unit_ids':['fixture-authorized']})
    with pytest.raises(IntegrityError,match='outside finite'):
        a.authorize_unit({'remaining_manifest':'fixture'},'fixture-rejected',{})

@pytest.mark.parametrize('code,status',[('raise SystemExit(9)','PROCESS_FAILED'),('pass','INCOMPLETE'),('import time;time.sleep(4)','TIMEOUT')])
def test_dispatch_bridge_disposable_outcomes(tmp_path,code,status):
    from tools.final_grid_v1.dispatch import perform_disposable
    settings=dict(scope='SYNTHETIC_TEST_DATA',unit_id='fixture-bridge',output=str(tmp_path/'unit'),seed=17,rate=.1,algorithm_sha256='SYNTHETIC',environment_sha256='SYNTHETIC')
    result=perform_disposable(settings,[sys.executable,'-c',code],.2)
    assert result['status']==status and result['metrics_available'] is False
    assert read(tmp_path/'unit/failed_result.json')['metrics'] is None
    with pytest.raises(FileExistsError):perform_disposable(settings,[sys.executable,'-c','pass'],.2)

def test_fixture_dispatch_refuses_final_scope(tmp_path):
    from tools.final_grid_v1.dispatch import perform_disposable
    with pytest.raises(IntegrityError):perform_disposable(dict(scope='APPROVED_FINAL',unit_id='fixture-never',output=str(tmp_path/'no')),['true'],1)
    assert not (tmp_path/'no').exists()

def test_worker_one_time_owner_handshake(tmp_path,monkeypatch):
    import tools.final_grid_v1.worker_guard as guard
    from tools.final_grid_v1.common import identity
    uid='fixture-worker';c=dict(epoch_root=str(tmp_path/'epoch'),consumed_root=str(tmp_path/'consumed'));d=tmp_path/'unit';settings=dict(unit_id=uid,campaign=c,output=str(d));create(d/'request.json',settings);create(d/'claim.json',dict(settings_sha256=digest(settings)))
    admin=Path(c['epoch_root'])/'units'/uid;owner=admin/'owner.json';cg=tmp_path/'cgroup'
    create(owner,dict(worker=identity(),supervisor=identity(os.getppid()),cgroup=str(cg)));create(admin/'ticket.json',dict(request_sha256=sha(d/'request.json'),campaign_sha256=digest(c)));create(Path(c['consumed_root'])/(uid+'.json'),dict(epoch_root=c['epoch_root'],unit_id=uid));monkeypatch.setattr(guard,'own_cgroup',lambda:cg)
    guard.validate_owner(settings,d/'request.json',owner)
    with pytest.raises(FileExistsError):guard.validate_owner(settings,d/'request.json',owner)

@pytest.mark.parametrize('cause,expected',[
    ('MutationSpaceExhausted','ALGORITHM_MUTATION_SPACE_EXHAUSTED'),
    ('MemoryError','UNIT_RESOURCE_LIMIT_WITH_LOCAL_ATTRIBUTION'),
    ('InvalidEvidence','ALGORITHM_EMPTY_REDUCED_TRAINING_WHITELISTED')])
def test_typed_algorithm_resource_failures(tmp_path,cause,expected):
    from tools.final_grid_v1.common import artifact_list
    co=failure_fixture(tmp_path,status='PROCESS_FAILED',observed='PROCESS_FAILED')
    create(tmp_path/'guard_failure.json',dict(error_type=cause,error_module='string_isonoise.exceptions',reason='DETECTION_ORACLE_EMPTY_TRAINING_SET',address_space_limit=[1536*1024**2]*2,traceback=[dict(file='/SYNTHETIC/src/string_isonoise/core/detection_oracle.py',function='build_detection_oracle'),dict(file='/SYNTHETIC/src/string_isonoise/core/algorithm.py',function='string_isonoise')]))
    assert classify(tmp_path,co)==expected

def test_local_oom_is_not_unexplained_sigkill(tmp_path):
    co=failure_fixture(tmp_path,status='PROCESS_FAILED',observed='PROCESS_FAILED')
    assert classify(tmp_path,co)=='UNKNOWN_WORKER_FAILURE'
    co['execution'].update(resource_before=dict(events=dict(oom=0,oom_kill=0)),resource_after=dict(events=dict(oom=1,oom_kill=1)))
    assert classify(tmp_path,co)=='UNIT_RESOURCE_LIMIT_WITH_LOCAL_ATTRIBUTION'

@pytest.mark.parametrize('sig',[signal.SIGTERM,signal.SIGHUP])
def test_controlled_signal_stop(tmp_path,sig):
    from tools.final_grid_v1.controller import install_signals
    saved={s:signal.getsignal(s) for s in [signal.SIGTERM,signal.SIGHUP,signal.SIGINT]};install_signals()
    timer=threading.Timer(.15,lambda:os.kill(os.getpid(),sig));timer.start()
    try:r=supervised(tmp_path,'import time;time.sleep(4)')
    finally:
        timer.cancel();timer.join()
        for s,h in saved.items():signal.signal(s,h)
    assert r['status']=='INTERRUPTED' and r['cleanup_confirmed']

def test_bridge_success_then_independent_verification(tmp_path,synthetic_source):
    from tools.final_grid_v1.dispatch import perform_disposable
    template=tmp_path/'template';template.mkdir();source=copy.deepcopy(synthetic_source);source['unit_id']='fixture-bridge-success';row=success_fixture(template,source);unit=tmp_path/'unit';row['raw_evidence']['path']=str(unit/'raw.json');(template/'result.json').write_text(json.dumps(row))
    code=f'import shutil;from pathlib import Path\nfor f in Path({str(template)!r}).iterdir():\n if f.name not in ["request.json","completion.json"]:shutil.copyfile(f,Path({str(unit)!r})/f.name)'
    settings=dict(scope='SYNTHETIC_TEST_DATA',unit_id='fixture-bridge-success',output=str(unit),seed=row['seed'],rate=row['requested_rate'],algorithm_sha256=row['algorithm_sha256'],environment_sha256=row['environment_sha256'])
    result=perform_disposable(settings,[sys.executable,'-c',code],2)
    assert result['status']=='COMPLETED' and success(unit)['status']=='PASS'

def test_journal_projection_failure_cannot_advance(tmp_path,monkeypatch):
    import tools.final_grid_v1.evidence_store as module
    s=Store(tmp_path/'epoch','SYNTHETIC');calls=[]
    def fail(*a):raise OSError(errno.EIO,'fixture journal failure')
    monkeypatch.setattr(module.os,'write',fail)
    with pytest.raises(OSError):drive([dict(unit_id='fixture-0'),dict(unit_id='fixture-1')],gate=lambda *a,**k:None,execute=lambda u:calls.append(u['unit_id']) or dict(status='COMPLETED'),audit=lambda *a:dict(status='PASS'),event=s.event)
    assert calls==['fixture-0'] and list((s.root/'events').glob('*.json'))
    with pytest.raises(IntegrityError):audit_journal(s.root)

@pytest.mark.parametrize('what',['output','host'])
def test_live_safety_guard(tmp_path,monkeypatch,what):
    import tools.final_grid_v1.supervision as module
    class FakeGroup:
        root=tmp_path
        def join(self):pass
        def snapshot(self):return dict(events=dict(oom_kill=0))
        def kill_and_wait(self,seconds):return True
    good=dict(boot_id='SYNTHETIC',global_oom_kill=0,available_memory_bytes=100,free_disk_bytes=100,free_inodes=100)
    n=[0]
    def sample(path):
        n[0]+=1
        return dict(good,available_memory_bytes=0 if what=='host' and n[0]>1 else 100)
    monkeypatch.setattr(module,'host_snapshot',sample)
    controls=dict(health_interval_seconds=.02,start_available_memory_bytes=1,run_available_memory_bytes=1,min_free_disk_bytes=1,min_free_inodes=1,cleanup_seconds=.2,max_new_output_bytes=1 if what=='output' else 1000000)
    (tmp_path/'fixture-data').write_text('SYNTHETIC')
    r=run([sys.executable,'-c','import time;time.sleep(4)'],tmp_path/'log',2,fixture=True,group=FakeGroup(),controls=controls)
    assert r['status']=='UNSAFE_SYSTEM' and r['cleanup_confirmed']

def test_separate_verification_subprocess(tmp_path,synthetic_source):
    success_fixture(tmp_path,synthetic_source)
    receipt=tmp_path/'independent.json'
    result=run([sys.executable,'-m','tools.final_grid_v1.verification','success',str(tmp_path),str(receipt)],tmp_path/'verifier.log',2,fixture=True)
    assert result['status']=='COMPLETED' and read(receipt)['status']=='PASS'

def test_approval_helper_cannot_activate_pending_acceptance(tmp_path):
    from tools.final_grid_v1.approval import record
    acceptance=tmp_path/'acceptance';create(acceptance,dict(status='BLOCKED'))
    campaign=tmp_path/'campaign';create(campaign,dict(acceptance_receipt=str(acceptance),approval=str(tmp_path/'NEVER_APPROVED')))
    template=tmp_path/'template';create(template,{})
    with pytest.raises(IntegrityError,match='acceptance'):record(campaign,tmp_path/'request',template,tmp_path/'evidence','SYNTHETIC_NAME')
    assert not (tmp_path/'NEVER_APPROVED').exists()

def test_host_qualification_rejects_scientific_namespace(tmp_path,monkeypatch):
    import tools.final_grid_v1.qualify_host as qualify
    monkeypatch.setattr(qualify,'ROOT',tmp_path/'repository')
    # Path outside /tmp, without touching or using any real experiment identity.
    monkeypatch.setattr(qualify,'ROOT',Path('/SYNTHETIC_NONEXISTENT_REPOSITORY'))
    path='/SYNTHETIC_NONEXISTENT_REPOSITORY/results/fixture-never'
    monkeypatch.setattr(sys,'argv',['qualify','no-controls','no-implementation','SYNTHETIC',path])
    with pytest.raises(IntegrityError,match='disposable'):qualify.main()
