"""Additional disposable startup/control checks, separate from deployed sources."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
from types import SimpleNamespace
from tools.final_grid_v2.common import ROOT,read,require,sha
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import wait_for,done
from tools.final_grid_resumable_v1.ledger import summary
from tools.final_grid_travel_v1.acceptance import fixture,command,launch,await_pause,ENV
from tools.final_grid_travel_v1 import policy,control,clearance

p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');a=p.parse_args();root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh disposable root required');root.mkdir()
accept=root/'synthetic-acceptance.json';sources=policy.source_inventory();create(accept,dict(status='PASS',implementation=sources,production_identities_consumed=0,production_learner_fits=0,disposable_only=True))
path,c,previous,historical=fixture(root/'startup-ram','normal',accept)
program='''import sys
from tools.final_grid_v2.common import read
from tools.final_grid_travel_v1.install import install
install()
from tools.final_grid_resourcewait_v1 import transport
from tools.final_grid_travel_v1.entry import main
from tools.final_grid_travel_v1.control import TravelPause
c=read(sys.argv[1]);healthy=read(c['fixture_host_snapshot']);transport.snapshot=lambda c:dict(healthy,available_memory_bytes=1)
campaign,qualification=sys.argv[1:3];sys.argv=['fixture','bind','--consent',campaign,'--qualification',qualification]
try:main()
except TravelPause:raise SystemExit(75)
'''
log=(root/'startup-wait.log').open('w');child=subprocess.Popen([sys.executable,'-B','-c',program,str(path),previous['host_qualification'],'tools.final_grid_travel_v1.entry','bind'],cwd=ROOT,env=ENV,stdout=log,stderr=log)
status=Path(policy.inspect(c)[0]['status_path']);wait_for(lambda:status.exists() and read(status)['status']=='WAITING_FOR_RESOURCES',seconds=45)
require(command('pause',path)['returncode']==0,'Startup RAM pause rejected');require(command('confirm',path)['returncode']!=0,'Live startup waiter granted clearance')
child.wait(timeout=30);log.close();require(child.returncode==75,'Startup wait did not exit gracefully');first=await_pause(path)
require(summary(c['ledger_root'])['counts']=={'FAILED':1,'UNATTEMPTED':3},'Startup resource wait consumed identity')
# Existing clearance is not sufficient when a live, unregistered worker appears.
orphan=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)','tools.final_grid_travel_v1.entry','worker'])
try:
    denied=command('confirm',path);require(denied['returncode']!=0,'Unregistered worker ignored')
    dashboard=command('status',path);require(not json.loads(dashboard['stdout'])['safe_to_shutdown'],'Stale certificate granted live-worker clearance')
finally:orphan.terminate();orphan.wait(timeout=10)
await_pause(path)
# Actual unmodified fixture service runner launches the deployed -m entry point.
Path(c['fixture_boot_file']).write_text('BOOT-B');resumed=launch(path);require(resumed['returncode']==0,'Pure deployed entry resume failed: '+str(resumed))
require(wait_for(lambda:done(c),seconds=60)['status']=='FINITE_CAMPAIGN_ACCOUNTED','Pure entry did not complete')
require(summary(c['ledger_root'])['counts']=={'FAILED':1,'VERIFIED':3},'Pure entry altered scientific result accounting')

# The production service-state evaluator with fake backend responses, explicitly
# separate from actual kernel/systemd qualification.
backend=clearance.subprocess.run;original_path=clearance.Path;service_cases={}
try:
    cases={'inactive':(0,'ActiveState=inactive\nSubState=dead\nMainPID=0\nControlGroup=\n',True),
           'active':(0,'ActiveState=active\nSubState=running\nMainPID=123\nControlGroup=\n',False),
           'bus-error':(1,'',False),
           'populated':(0,'ActiveState=inactive\nSubState=dead\nMainPID=0\nControlGroup=/mock-travel\n',False)}
    class FakePath(type(Path())):
        def exists(self):return True if str(self).startswith('/sys/fs/cgroup/mock-travel') else super().exists()
        def read_text(self,*args,**kwargs):return 'populated 1\n' if str(self).endswith('/mock-travel/cgroup.events') else super().read_text(*args,**kwargs)
    for name,(code,stdout,allowed) in cases.items():
        clearance.subprocess.run=lambda *a,**k:SimpleNamespace(returncode=code,stdout=stdout,stderr='synthetic backend')
        clearance.Path=FakePath if name=='populated' else original_path
        passed=True
        try:clearance.service({'authorization_domain':'PRODUCTION'},'string-isonoise-grid-qualification-fixture.service')
        except Exception:passed=False
        require(passed==allowed,'Wrong service/cgroup clearance: '+name);service_cases[name]='PASS'
finally:clearance.subprocess.run=backend;clearance.Path=original_path

# Artificial control-check cost must not accumulate into a 72-second idle sleep.
check=control.check;clock=[0.0]
try:
    control.check=lambda c:clock.__setitem__(0,clock[0]+.2)
    def sleep(n):clock[0]+=n
    control.resource_sleep(c,sleep,60,clock=lambda:clock[0])
    require(60<=clock[0]<=60.4,'Control checks changed the 60-second resource cadence')
finally:control.check=check

# Exact cumulative output accounting includes the added control journal and
# every historical binding namespace, with no allowance reset on resume.
accounting='''import sys
from pathlib import Path
from tools.final_grid_travel_v1.install import install
install()
from tools.final_grid_v2.common import read
from tools.final_grid_resumable_v1 import controller
c=read(sys.argv[1]);p=read(read(c['resource_autowait_amendment'])['parent_campaign']);old=read(read(p['sampler_recovery_amendment'])['parent_campaign'])
roots=[Path(c[k]) for k in ('ledger_root','session_root','runtime_bindings_root','output','consumed_root')]+[Path(read(c['resource_autowait_amendment'])['control_root']),Path(p['runtime_bindings_root']),Path(old['runtime_bindings_root'])]
files={f.resolve() for root in roots for f in root.rglob('*') if f.is_file()}
assert controller._bytes(c)==sum(f.stat().st_size for f in files)
'''
r=subprocess.run([sys.executable,'-B','-c',accounting,str(path)],cwd=ROOT,env=ENV,capture_output=True,text=True,timeout=60)
require(r.returncode==0,'Control evidence escaped output allowance: '+r.stderr)

# Emergency termination remains possible when the decision file is unavailable.
# The target is a disposable owned sleeping process, never a scientific unit.
owned='''import sys,time
from pathlib import Path
from tools.final_grid_v2.common import read
from tools.final_grid_travel_v1 import control
c=read(sys.argv[1])
with control.actor(c,'bind'):
 Path(sys.argv[2]).write_text('owned disposable process')
 time.sleep(30)
'''
ready=root/'emergency-owned.ready';p=subprocess.Popen([sys.executable,'-B','-c',owned,str(path),str(ready)],cwd=ROOT,env=ENV)
wait_for(ready.exists,seconds=10);decision=Path(policy.inspect(c)[0]['decision_path']);saved=decision.read_bytes();decision.rename(decision.with_suffix('.held'))
try:
    stopped=command('emergency-stop',path);require(stopped['returncode']==0,'Emergency stop depended on researcher/runtime authority')
    p.wait(timeout=10)
finally:
    decision.with_suffix('.held').rename(decision)
    if p.poll() is None:p.terminate();p.wait(timeout=10)
require(decision.read_bytes()==saved,'Synthetic decision bytes changed')
require(sources==policy.source_inventory(),'Source changes during supplemental tests')
create(a.receipt,dict(status='PASS',implementation=sources,startup_resource_wait='PASS',pure_deployed_module_entry='PASS',unregistered_worker_rejection='PASS',stale_clearance_rejection='PASS',cumulative_output_accounting='PASS',emergency_stop_without_decision='PASS',service_backend_cases=service_cases,resource_sleep_elapsed=clock[0],first_clearance=first,physical_reboot=False,real_host_qualification=False,production_learner_fits=0,production_identities_consumed=0,fixture_root=str(root)))
print('Supplemental acceptance PASS')
