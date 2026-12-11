"""Disposable inert workers through the real launcher, controller and auditor."""
import argparse,json,os,signal,subprocess,sys,time
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import build,wait_for,runtime,done
from tools.final_grid_resumable_v1.ledger import replay,summary,transition,locked
from tools.final_grid_samplerfix_v1.acceptance import alter_synthetic_parent,launch as old_launch,attest as sampler_attest,snapshot
from tools.final_grid_samplerfix_v1.prepare import prepare as sampler_prepare
from tools.final_grid_samplerfix_v1 import policy as sampler_policy
from . import policy
from .prepare import prepare

ENV=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1')

def command(*args):
    r=subprocess.run([sys.executable,'-B','-m','tools.final_grid_autowait_v1.entry',*map(str,args)],cwd=ROOT,env=ENV,capture_output=True,text=True,timeout=90)
    return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)

def launch(path):
    c=read(path);env=dict(ENV,FINAL_GRID_FIXTURE_SYSTEMD_RUN=str(Path(c['fixture_root'])/'fake-systemd-run'))
    r=subprocess.run(['bash',str(ROOT/'tools/final_grid_autowait_v1/launch.sh'),'--disposable',str(path)],env=env,capture_output=True,text=True,timeout=90)
    return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)

def fixture(root,mode,acceptance):
    parent=build(root);c=read(parent);healthy=read(c['fixture_host_snapshot']);low=dict(healthy,available_memory_bytes=1024**3)
    updates=dict(fixture_crash_unit='routing-fixture-0')
    if mode in {'long','deadline','stop','startup'}:updates['fixture_wait_scenarios']={'routing-fixture-1':[low]*32+[healthy]}
    if mode=='integrity':updates['fixture_corrupt_unit']='routing-fixture-1'
    c=alter_synthetic_parent(parent,**updates)
    first=old_launch(parent);require(first['returncode']==0,'Initial fixture launch failed: '+str(first))
    require(wait_for(lambda:done(c))['resume_allowed'] is False,'Historical unknown failure did not STOP')
    previous=read(runtime(c));sid=previous['session_id']
    accept=root/'sampler-acceptance.json';create(accept,dict(status='PASS',implementation=sampler_policy.source_inventory(),disposable_only=True,production_identities_consumed=0))
    diag=root/'diagnosis.txt';diag.write_text('DISPOSABLE synthetic historical STOP; no production science')
    sampler=sampler_prepare(parent,root/'sampler',accept,diag,sid,'routing-fixture-0');sampler_attest(sampler)
    c=read(sampler)
    if mode=='long':
        with locked(Path(c['ledger_root'])):transition(c['ledger_root'],session_id=sid,kind='RESOURCE_WAIT',evidence=dict(unit_id='routing-fixture-1',seconds=87000,synthetic_historical_wait=True))
    historical=snapshot([c[k] for k in ('ledger_root','session_root','output','consumed_root','runtime_bindings_root')])
    amended=prepare(sampler,root/'autowait',acceptance,diag);new=read(amended)
    rejected=launch(amended);require(rejected['returncode']!=0,'Resource continuation accepted without explicit authority')
    require(snapshot([c[k] for k in ('ledger_root','session_root','output','consumed_root','runtime_bindings_root')])==historical,'Unauthorised request changed history')
    evidence=root/'explicit-resource-attestation.txt';evidence.write_text(policy.wording(new,'Synthetic Fixture Researcher'))
    authorized=command('record','--campaign',amended,'--evidence',evidence,'--researcher','Synthetic Fixture Researcher')
    require(authorized['returncode']==0,'Fixture resource attestation failed: '+str(authorized))
    return amended,new,c,previous,historical,rejected

def bound_only(path,previous):
    r=command('bind','--consent',path,'--qualification',previous['host_qualification'])
    require(r['returncode']==0,'Existing binding path failed: '+str(r));return Path(r['stdout'].strip())

def scenario(root,mode,acceptance):
    path,c,parent,previous,historical,rejected=fixture(root,mode,acceptance)
    if mode in {'deadline','stop','startup'}:
        if mode=='startup':
            # Exercise the actual binder with virtual time only in this test
            # bootstrap; the deployed wait path has no test clock override.
            program='''import sys
from tools.final_grid_autowait_v1.install import install
install()
from tools.final_grid_autowait_v1 import install as amendment
from tools.final_grid_resourcewait_v1 import transport
from tools.final_grid_resourcewait_v1.resource_wait import VirtualBoundary
from tools.final_grid_v2.common import read
from tools.final_grid_resumable_v1.runtime_binding import bind
c=read(sys.argv[1]);healthy=read(c['fixture_host_snapshot']);low=dict(healthy,available_memory_bytes=1)
v=VirtualBoundary([low,healthy]);transport.snapshot=lambda c: low if v.time<60 else healthy
original=amendment.wait_ready
def virtual(**kw):return original(**kw,clock=v.clock,sleep=v.sleep)
amendment.wait_ready=virtual
print(bind(sys.argv[1],sys.argv[2]))
'''
            r=subprocess.run([sys.executable,'-B','-c',program,str(path),previous['host_qualification']],cwd=ROOT,env=ENV,capture_output=True,text=True,timeout=90)
            require(r.returncode==0,'Startup wait failed: '+r.stderr)
            require(all(x=='UNATTEMPTED' for uid,x in replay(c['ledger_root'])['statuses'].items() if uid!='routing-fixture-0'),'Startup wait consumed identity')
            require(any(e['kind']=='RESOURCE_WAIT' and e['evidence'].get('startup_gate') for e in replay(c['ledger_root'])['events']),'Startup gate did not wait')
        else:
            rpath=bound_only(path,previous)
            program='''import sys,time
from datetime import datetime,timedelta
from tools.final_grid_autowait_v1.install import install
install()
from tools.final_grid_autowait_v1 import install as amendment
from tools.final_grid_resumable_v1 import safety
from tools.final_grid_autowait_v1.entry import main
original=amendment.wait_ready
mode=sys.argv[1];runtime=sys.argv[2]
offset=[0]
class Forward(datetime):
 @classmethod
 def now(cls,tz=None):return datetime.now(tz)+timedelta(seconds=offset[0])
def altered(**kw):
 if mode=='stop':kw.update(clock=time.monotonic,sleep=time.sleep)
 else:
  inherited=kw['sleep']
  def sleep(n):inherited(n);offset[0]=345600
  kw['sleep']=sleep;safety.datetime=Forward
 return original(**kw)
amendment.wait_ready=altered
sys.argv=['fixture','cli','resume',runtime,'--disposable'];main()
'''
            log=(root/'custom-controller.log').open('w');p=subprocess.Popen([sys.executable,'-B','-c',program,mode,str(rpath),'tools.final_grid_autowait_v1.entry','cli'],cwd=ROOT,env=ENV,stdout=log,stderr=log)
            if mode=='stop':
                status=Path(read(c[policy.KEY])['status_path'])
                wait_for(lambda:status.exists() and read(status)['status']=='WAITING_FOR_RESOURCES')
                before=replay(c['ledger_root']);require(before['statuses']['routing-fixture-1']=='UNATTEMPTED','Wait claimed identity')
                # The exact reusable safe-stop command, with only systemctl
                # substituted because disposable services are inert subprocesses.
                bin=root/'bin';bin.mkdir();stub=bin/'systemctl';stub.write_text('#!/bin/sh\nexit 3\n');stub.chmod(0o700)
                stopped=subprocess.run([sys.executable,'-B','-m','tools.final_grid_autowait_v1.entry','stop',str(path)],cwd=ROOT,env=dict(ENV,PATH=str(bin)+':'+ENV['PATH']),capture_output=True,text=True,timeout=20)
                require(stopped.returncode==0,'Reusable safe stop failed: '+stopped.stderr)
            p.wait(timeout=60);log.close()
            terminal=read(Path(read(rpath)['epoch_root'])/'TERMINAL.json')
            require(terminal['status']==('INTERRUPTED' if mode=='stop' else 'STUDY_STOP'),'Wrong wait terminal: '+str(terminal))
            require(terminal['resume_allowed']==(mode=='stop'),'Deadline/stop policy changed')
            require(replay(c['ledger_root'])['statuses']['routing-fixture-1']=='UNATTEMPTED','Wait exit consumed identity')
            if mode=='deadline':require('absolute campaign/stage deadline' in terminal['error'],'Wrong deadline cause')
            if mode=='stop':
                resumed=launch(path);require(resumed['returncode']==0,'Resume after manual stop failed: '+str(resumed))
                require(wait_for(lambda:done(c),seconds=90)['status']=='FINITE_CAMPAIGN_ACCOUNTED','Safe-stop resume failed')
    if mode not in {'deadline','stop'}:
        if mode=='timeout':Path(c['fixture_hold_file']).write_text('routing-fixture-1')
        if mode=='unknown':Path(c['fixture_hold_file']).write_text('routing-fixture-1')
        launched=launch(path);require(launched['returncode']==0,'Reusable launcher failed: '+str(launched))
        if mode=='unknown':
            active=Path(c['output'])/'routing-fixture-1/ACTIVE_FIXTURE.json'
            wait_for(active.exists)
            owner=read(Path(read(runtime(c))['epoch_root'])/'units/routing-fixture-1/owner.json')
            os.kill(owner['worker']['pid'],signal.SIGKILL)
        terminal=wait_for(lambda:done(c),seconds=90)
        if mode in {'unknown','integrity'}:
            require(terminal['status']=='STUDY_STOP' and not terminal['resume_allowed'],'Unexpected/integrity failure did not STOP')
            require(replay(c['ledger_root'])['statuses']['routing-fixture-2']=='UNATTEMPTED','Execution continued beyond STOP')
            require(launch(path)['returncode']!=0,'Future STOP latch bypassed')
        else:
            require(terminal['status']=='FINITE_CAMPAIGN_ACCOUNTED','Automatic continuation failed: '+str(terminal))
            if mode=='long':
                events=replay(c['ledger_root'])['events'];recovered=[e for e in events if e['kind']=='RESOURCE_RECOVERED']
                require(recovered[0]['evidence']['wait_seconds']>=1920,'Boundary >1800 not demonstrated')
                require(sum(e['evidence'].get('seconds',0) for e in events if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'})>86400,'Cumulative >86400 not demonstrated')
                require(not any(e['kind']=='RESOURCE_WAIT_EXPIRED' for e in events),'Old allowance still terminates')
            if mode=='timeout':
                audit=read(Path(read(runtime(c))['epoch_root'])/'units/routing-fixture-1/audit.json')
                require(audit['status']=='PASS_CONTINUE' and audit['policy_class']=='UNIT_WALL_TIMEOUT','Timeout audit changed')
            repeated=launch(path);require(repeated['returncode']==0,'Reusable continuation rejected')
            require(wait_for(lambda:done(c),seconds=90)['status']=='FINITE_CAMPAIGN_ACCOUNTED','Idempotent continuation failed')
    for f,h in historical.items():require(Path(f).is_file() and sha(f)==h,'Historical artifact changed: '+f)
    state=replay(c['ledger_root']);claims=[e['unit_id'] for e in state['events'] if e['kind']=='UNIT_INTENT'];require(len(set(claims))==len(claims),'Consumed identity ran twice')
    for uid in claims[1:]:
        folder=Path(c['output'])/uid
        if (folder/'request.json').exists():require(read(folder/'sampler_amendment.json')['policy']=='TIMED_BACKGROUND_TRACEBACK_DISABLED','Sampler correction lost')
    # Real request from consumed historical identity must fail the new entry.
    consumed=command('worker',Path(parent['output'])/'routing-fixture-0/request.json',Path(previous['epoch_root'])/'units/routing-fixture-0/owner.json')
    require(consumed['returncode']!=0,'Consumed identity accepted by new worker')
    return dict(status='PASS',fixture_root=str(root),unauthorized=rejected,terminal=terminal if mode!='startup' else done(c),ledger=summary(c['ledger_root']),historical_files_preserved=len(historical),unique_claims=claims)

def core_checks():
    from .wait import wait_ready
    from tools.final_grid_resourcewait_v1.resource_wait import VirtualBoundary,POLICY
    from tools.final_grid_v2.common import SafetyError
    controls=dict(start_available_memory_bytes=3,run_available_memory_bytes=1,min_free_disk_bytes=10,min_free_inodes=10,administrative_seconds=60)
    good=dict(available_memory_bytes=4,free_disk_bytes=20,free_inodes=20,boot_id='A',global_oom_kill=0)
    results={}
    for kind in ['long','oom','boot','unknown','disk','interrupted']:
        low=dict(good,available_memory_bytes=0)
        if kind=='oom':low['global_oom_kill']=1
        if kind=='boot':low['boot_id']='B'
        if kind=='unknown':low.pop('free_inodes')
        if kind=='disk':low=dict(good,free_disk_bytes=0)
        virtual=VirtualBoundary([low]*1501+[good]);events=[];state=dict(wait_seconds=87000)
        def emit(k,**v):events.append(dict(kind=k,**v))
        def sleep(n):
            virtual.sleep(n)
            if kind=='interrupted':raise KeyboardInterrupt()
        try:
            result=wait_ready(sample=virtual.sample,authorize=lambda:None,reserve=lambda:None,idle=lambda:None,event=emit,controls=controls,policy=POLICY,state=state,unit_id='synthetic',reference=good,reserve_sleep=lambda n:None,clock=virtual.clock,sleep=sleep)
            require(kind in {'long','disk'} and result==good,'Invalid resource condition accepted')
            require(virtual.time==90060 and state['wait_seconds']==177060,'Long wait accounting changed')
        except (SafetyError,KeyError,KeyboardInterrupt):require(kind in {'oom','boot','unknown','interrupted'},'Unexpected fixture rejection')
        results[kind]=dict(status='PASS',elapsed=virtual.time,cumulative_sleep=state['wait_seconds'])
    return results

def main():
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');a=p.parse_args();root=Path(a.root).resolve()
    require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh /tmp fixture root required');root.mkdir()
    sources=policy.source_inventory();accept=root/'resource-acceptance.json';create(accept,dict(status='PASS',implementation=sources,production_learner_fits=0,production_identities_consumed=0,disposable_only=True))
    cases={'core':core_checks()}
    for mode in ['long','startup','timeout','unknown','integrity','deadline','stop']:
        cases[mode]=scenario(root/mode,mode,accept);print('PASS',mode,flush=True)
    require(sources==policy.source_inventory(),'Sources changed during acceptance')
    create(a.receipt,dict(status='PASS',implementation=sources,cases=cases,disposable_only=True,production_learner_fits=0,all_learner_fits=0,production_identities_consumed=0,fixture_root=str(root)))

if __name__=='__main__':main()
