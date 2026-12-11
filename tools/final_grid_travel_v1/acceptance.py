"""Disposable integration of the production entry, controller and supervisor."""
import argparse,json,os,signal,subprocess,sys,time
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import build,wait_for,runtime,done
from tools.final_grid_resumable_v1.ledger import replay,summary,locked,transition
from tools.final_grid_samplerfix_v1.acceptance import alter_synthetic_parent,launch as old_launch,attest as sampler_attest,snapshot
from tools.final_grid_samplerfix_v1.prepare import prepare as sampler_prepare
from tools.final_grid_samplerfix_v1 import policy as sampler_policy
from . import policy
from .prepare import prepare

ENV=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1')

def command(*args):
    r=subprocess.run([sys.executable,'-B','-m','tools.final_grid_travel_v1.entry',*map(str,args)],cwd=ROOT,env=ENV,capture_output=True,text=True,timeout=90)
    return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)

def launch(path):
    c=read(path);env=dict(ENV,FINAL_GRID_FIXTURE_SYSTEMD_RUN=str(Path(c['fixture_root'])/'fake-systemd-run'))
    r=subprocess.run(['bash',str(ROOT/'tools/final_grid_travel_v1/launch.sh'),'--disposable',str(path)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=90)
    return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)

def await_pause(path):
    last=[None]
    def confirmed():
        last[0]=command('confirm',path)
        return json.loads(last[0]['stdout']) if last[0]['returncode']==0 else None
    return wait_for(confirmed,seconds=45)

def fixture(root,mode,acceptance):
    parent=build(root);c=read(parent);healthy=read(c['fixture_host_snapshot']);low=dict(healthy,available_memory_bytes=1024**3)
    updates=dict(fixture_crash_unit='routing-fixture-0')
    if mode=='integrity':updates['fixture_corrupt_unit']='routing-fixture-1'
    if mode in {'ram','pause-oom','long','deadline'}:updates['fixture_wait_scenarios']={'routing-fixture-1':[low]*32+[healthy]}
    c=alter_synthetic_parent(parent,**updates)
    first=old_launch(parent);require(first['returncode']==0,'Initial inert fixture failed')
    wait_for(lambda:done(c));previous=read(runtime(c))
    accept=root/'sampler-acceptance.json';create(accept,dict(status='PASS',implementation=sampler_policy.source_inventory(),disposable_only=True,production_identities_consumed=0))
    diag=root/'diagnosis.txt';diag.write_text('DISPOSABLE ONLY historical unknown STOP fixture')
    sampler=sampler_prepare(parent,root/'sampler',accept,diag,previous['session_id'],'routing-fixture-0');sampler_attest(sampler)
    c=read(sampler)
    if mode=='long':
        with locked(Path(c['ledger_root'])):transition(c['ledger_root'],session_id=previous['session_id'],kind='RESOURCE_WAIT',evidence=dict(seconds=87000,unit_id='routing-fixture-1',synthetic_only=True))
    historical=snapshot([c[k] for k in ('ledger_root','session_root','output','consumed_root','runtime_bindings_root')])
    path=prepare(sampler,root/'travel',acceptance,diag);new=read(path)
    denied=command('cli','inspect',path,'--disposable');require(denied['returncode']!=0,'Missing consolidated authorization accepted')
    evidence=root/'synthetic-consolidated-attestation.txt';evidence.write_text(policy.wording(new,'Synthetic Fixture Researcher'))
    r=command('record','--campaign',path,'--researcher','Synthetic Fixture Researcher','--evidence',evidence)
    require(r['returncode']==0,'Single consolidated authorization rejected: '+str(r))
    require(not (root/'resource-autowait-decision.json').exists(),'Intermediate decision fabricated')
    return path,new,previous,historical

BOOTSTRAP='''import sys,time,os,signal,json
from pathlib import Path
from tools.final_grid_v2.common import read
from tools.final_grid_travel_v1.install import install
install()
from tools.final_grid_resumable_v1 import controller,runtime_binding,fixture_host,safety
from tools.final_grid_v2 import supervision
from tools.final_grid_travel_v1 import control
from tools.final_grid_travel_v1.entry import main
action=sys.argv[1];args=sys.argv[2:]
if 'tools.final_grid_travel_v1.entry' in args:args=args[:args.index('tools.final_grid_travel_v1.entry')]
if action=='cli':c=read(args[1])
elif action=='bind':c=read(args[args.index('--consent')+1])
else:c=read(args[0])
root=Path(c['fixture_root']);mode=(root/'mode').read_text().strip()
def barrier(name):
 (root/(name+'.ready')).write_text('DISPOSABLE')
 while not (root/(name+'.release')).exists():time.sleep(.005)
original=controller.transition
def transition(ledger,**kw):
 target=kw.get('kind')=='UNIT_INTENT' and kw.get('unit_id')=='routing-fixture-1'
 if target and mode=='before':barrier('before')
 result=original(ledger,**kw)
 if target and mode=='after':barrier('after')
 return result
controller.transition=transition
original_create=supervision.create
def create(path,value):
 result=original_create(path,value)
 if Path(path).name=='audit_owner.json' and Path(path).parent.name=='routing-fixture-1' and mode in {'verification','failure-audit'}:
  os.kill(value['worker']['pid'],signal.SIGSTOP)
  (root/'auditor.ready').write_text(json.dumps(value))
 return result
supervision.create=create
if mode in {'ram','pause-oom'}:
 from tools.final_grid_travel_v1 import install as amendment
 from tools.final_grid_autowait_v1 import install as waiting
 original_wait=waiting.wait_ready
 def real_wait(**kw):
  kw.update(clock=time.monotonic,sleep=time.sleep)
  if mode=='pause-oom':
   sample=kw['sample']
   kw['sample']=lambda:dict(sample(),global_oom_kill=read(c['fixture_host_snapshot'])['global_oom_kill'])
  return original_wait(**kw)
 waiting.wait_ready=real_wait
if mode=='deadline':
 from datetime import datetime,timedelta
 from tools.final_grid_autowait_v1 import install as waiting
 original_wait=waiting.wait_ready;offset=[0]
 class Forward(datetime):
  @classmethod
  def now(cls,tz=None):return datetime.now(tz)+timedelta(seconds=offset[0])
 def advancing(**kw):
  sleep=kw['sleep']
  def advance(n):sleep(n);offset[0]=345600
  kw['sleep']=advance;safety.datetime=Forward;return original_wait(**kw)
 waiting.wait_ready=advancing
if mode=='binding':
 original_bind_create=runtime_binding.create
 def bind_create(path,value):
  result=original_bind_create(path,value)
  if Path(path).name=='RUNTIME_CAMPAIGN.json':barrier('binding')
  return result
 runtime_binding.create=bind_create
if mode=='qualification':
 original_qualify=fixture_host.main
 def qualify(*a):barrier('qualification');return original_qualify(*a)
 fixture_host.main=qualify
if mode=='submission':barrier('submission')
if mode=='finalization':
 original_terminal_create=controller.create
 def terminal_create(path,value):
  result=original_terminal_create(path,value)
  if Path(path).name=='TERMINAL.json':barrier('finalization')
  return result
 controller.create=terminal_create
sys.argv=['fixture',action,*args]
try:main()
except control.TravelPause:raise SystemExit(75)
'''

def custom_runner(c):
    root=Path(c['fixture_root']);(root/'bootstrap.py').write_text(BOOTSTRAP)
    runner=root/'fake-systemd-run'
    runner.write_text('''#!/usr/bin/env python3
import sys,subprocess,json
from pathlib import Path
args=sys.argv[1:]
for i,a in enumerate(args):
 if a.endswith('/.venv/bin/python'):command=args[i:];break
runtime=Path(command[command.index('resume')+1]);c=json.loads(runtime.read_text());root=Path(c['fixture_root'])
log=(runtime.parent/'service.log').open('w')
p=subprocess.Popen([command[0],'-B','-c',(root/'bootstrap.py').read_text(),'cli','resume',str(runtime),'--disposable','tools.final_grid_travel_v1.entry','cli'],stdout=log,stderr=log,start_new_session=True,close_fds=True)
(runtime.parent/'service-pid.txt').write_text(str(p.pid))
(runtime.parent/'submission.json').write_text(json.dumps(args))
''');runner.chmod(0o700)

def pause(path):
    r=command('pause',path);require(r['returncode']==0,'Pause rejected: '+str(r));return json.loads(r['stdout'])

def repeated(root,acceptance):
    path,c,previous,historical=fixture(root,'before',acceptance);root=Path(c['fixture_root']);custom_runner(c)
    authorization=sha(policy.inspect(c)[0]['decision_path']);deadline=sha(c['deadline_lineage']);proofs=[]
    for i in range(3):
        (root/'mode').write_text('before');Path(c['fixture_boot_file']).write_text('BOOT-'+str(i))
        for name in ['before.ready','before.release']:
            if (root/name).exists():(root/name).unlink()
        first=launch(path);require(first['returncode']==0,'Repeated launch rejected: '+str(first))
        wait_for((root/'before.ready').exists,seconds=30)
        # The existing launch lock and actor ownership must reject another run.
        concurrent=launch(path);require(concurrent['returncode']!=0,'Concurrent launch accepted')
        request=pause(path);require(command('confirm',path)['returncode']!=0,'Live controller granted clearance')
        (root/'before.release').write_text('release');proof=await_pause(path);proofs.append(proof)
        require(replay(c['ledger_root'])['statuses']['routing-fixture-1']=='UNATTEMPTED','Repeated pause lost identity')
    (root/'mode').write_text('normal');Path(c['fixture_boot_file']).write_text('BOOT-FINAL')
    resumed=launch(path);require(resumed['returncode']==0,'Repeated final resume failed')
    term=wait_for(lambda:done(c),seconds=60);require(term['status']=='FINITE_CAMPAIGN_ACCOUNTED','Repeated resume failed accounting')
    claims=[e['unit_id'] for e in replay(c['ledger_root'])['events'] if e['kind']=='UNIT_INTENT'];require(len(claims)==len(set(claims))==4,'Repeated resume duplicated/lost identity')
    require(sha(policy.inspect(c)[0]['decision_path'])==authorization and sha(c['deadline_lineage'])==deadline,'Repeated cycles changed consent/deadline')
    for f,h in historical.items():require(sha(f)==h,'Repeated cycles changed history')
    return dict(status='PASS',fixture_root=str(root),cycles=3,clearances=proofs,ledger=summary(c['ledger_root']),claims=claims,authorization_unchanged=True)

def scenario(root,mode,acceptance):
    path,c,previous,historical=fixture(root,mode,acceptance);root=Path(c['fixture_root']);(root/'mode').write_text(mode)
    authorization=sha(policy.inspect(c)[0]['decision_path']);deadline=sha(c['deadline_lineage'])
    custom_runner(c);premature=None;paused=None
    if mode=='prestart':
        pause(path);paused=await_pause(path)
    elif mode in {'qualification','binding'}:
        args=['qualify-fixture',str(path),str(root/'fresh-qualification')] if mode=='qualification' else ['bind','--consent',str(path),'--qualification',previous['host_qualification']]
        log=(root/'startup.log').open('w');p=subprocess.Popen([sys.executable,'-B','-c',BOOTSTRAP,*args,'tools.final_grid_travel_v1.entry'],cwd=ROOT,env=ENV,stdout=log,stderr=log)
        wait_for((root/(mode+'.ready')).exists,seconds=30);pause(path)
        premature=command('confirm',path);require(premature['returncode']!=0,'Premature startup clearance accepted')
        (root/(mode+'.release')).write_text('release');p.wait(timeout=30);log.close();require(p.returncode==75,'Startup pause did not return boundary status')
        paused=await_pause(path)
    else:
        if mode in {'success','timeout','unknown','failure-audit','integrity'}:Path(c['fixture_hold_file']).write_text('routing-fixture-1')
        launched=launch(path);require(launched['returncode']==0,'Travel launch failed: '+str(launched))
        if mode=='long':
            require(wait_for(lambda:done(c),seconds=60)['status']=='FINITE_CAMPAIGN_ACCOUNTED','Long autowait failed')
            events=replay(c['ledger_root'])['events'];require(any(e['kind']=='RESOURCE_RECOVERED' and e['evidence']['wait_seconds']>=1920 for e in events),'Boundary cap not crossed')
            require(sum(e['evidence'].get('seconds',0) for e in events if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'})>86400,'Cumulative cap not crossed')
        elif mode=='deadline':
            require(wait_for(lambda:done(c),seconds=60)['resume_allowed'] is False,'Deadline did not STOP')
        else:
            if mode in {'success','timeout','unknown','integrity'}:wait_for((Path(c['output'])/'routing-fixture-1/ACTIVE_FIXTURE.json').exists,seconds=30)
            elif mode in {'verification','failure-audit'}:wait_for((root/'auditor.ready').exists,seconds=30)
            elif mode in {'before','after','submission','finalization'}:wait_for((root/(mode+'.ready')).exists,seconds=30)
            elif mode in {'ram','pause-oom'}:
                status=Path(policy.inspect(c)[0]['status_path']);wait_for(lambda:status.exists() and read(status)['status']=='WAITING_FOR_RESOURCES',seconds=30)
            if mode=='pause-oom':
                host=read(c['fixture_host_snapshot']);host['global_oom_kill']+=1;Path(c['fixture_host_snapshot']).write_text(json.dumps(host))
            pause(path);premature=command('confirm',path);require(premature['returncode']!=0,'Premature execution clearance accepted')
            if mode in {'success','integrity'}:Path(c['fixture_hold_file']).write_text('')
            if mode=='unknown':
                r=read(runtime(c));owner=read(Path(r['epoch_root'])/'units/routing-fixture-1/owner.json');os.kill(owner['worker']['pid'],signal.SIGKILL)
            if mode in {'verification','failure-audit'}:os.kill(read(root/'auditor.ready')['worker']['pid'],signal.SIGCONT)
            if mode in {'before','after','submission','finalization'}:(root/(mode+'.release')).write_text('release')
            if mode in {'unknown','integrity','pause-oom'}:
                require(wait_for(lambda:done(c),seconds=40)['resume_allowed'] is False,'Genuine STOP converted to pause')
                require(command('confirm',path)['returncode']!=0,'STOP shutdown clearance accepted')
                require(launch(path)['returncode']!=0,'Future STOP latch bypassed')
            else:paused=await_pause(path)
    if mode=='integrity':
        # No timing barrier is needed for the independently corrupted result.
        pass
    if paused:
        s=replay(c['ledger_root']);claims=[e for e in s['events'] if e['kind']=='UNIT_INTENT'];expected_claimed=mode not in {'prestart','qualification','binding','before','ram','submission'}
        require(s['statuses']['routing-fixture-1']==('FAILED' if mode in {'timeout','failure-audit'} else 'VERIFIED') if expected_claimed else s['statuses']['routing-fixture-1']=='UNATTEMPTED','Wrong pause boundary outcome')
        if mode!='finalization':require(s['statuses']['routing-fixture-2']=='UNATTEMPTED','Next identity started after pause')
        require(command('status',path)['returncode']==0,'Status failed')
        # Same pause token must persist; duplicate requests are idempotent.
        require(pause(path)['request']['sha256']==paused['request_sha256'],'Repeated pause changed accepted boundary')
        # Reboot simulation: old runtime binding rejected, fresh qualifier/binder
        # receipts come from the same launcher and single consolidated decision.
        Path(c['fixture_boot_file']).write_text('BOOT-B');(root/'mode').write_text('normal');Path(c['fixture_hold_file']).write_text('')
        old=list(Path(c['runtime_bindings_root']).glob('*/RUNTIME_CAMPAIGN.json'))
        if old:require(command('cli','check',old[-1],'--disposable')['returncode']!=0,'Old-boot runtime accepted')
        resumed=launch(path);require(resumed['returncode']==0,'Reusable resume failed: '+str(resumed))
        term=wait_for(lambda:done(c),seconds=60);require(term['status']=='FINITE_CAMPAIGN_ACCOUNTED','Resume did not complete remaining scope: '+str(term))
        r=read(runtime(c));require(read(r['host_qualification'])['simulated_boot']=='BOOT-B' and read(r['runtime_binding'])['simulated_boot']=='BOOT-B','Fresh cross-boot qualification/binding missing')
    state=replay(c['ledger_root']);claims=[e['unit_id'] for e in state['events'] if e['kind']=='UNIT_INTENT'];require(len(claims)==len(set(claims)),'Duplicate identity claim')
    require(not any(v=='INTERRUPTED_UNRESOLVED' for v in state['statuses'].values()),'Graceful pause sacrificed an identity')
    for f,h in historical.items():require(sha(f)==h,'Historical evidence changed')
    require(sha(policy.inspect(c)[0]['decision_path'])==authorization and sha(c['deadline_lineage'])==deadline,'Authorization/deadline changed across resume')
    return dict(status='PASS',fixture_root=str(root),pause_clearance=paused,premature_clearance=premature,ledger=summary(c['ledger_root']),claims=claims,historical_files_preserved=len(historical),one_consolidated_decision=True,physical_reboot=False)

def main():
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');p.add_argument('--modes',default='prestart,before,after,success,verification,failure-audit,timeout,ram,qualification,binding,submission,finalization,repeated,long,unknown,integrity,deadline,pause-oom');a=p.parse_args()
    root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh disposable root required');root.mkdir()
    sources=policy.source_inventory();accept=root/'synthetic-acceptance.json';create(accept,dict(status='PASS',implementation=sources,production_identities_consumed=0,production_learner_fits=0,disposable_only=True))
    cases={}
    for mode in a.modes.split(','):
        cases[mode]=repeated(root/mode,accept) if mode=='repeated' else scenario(root/mode,mode,accept);print('PASS',mode,flush=True)
    require(policy.source_inventory()==sources,'Sources changed during acceptance')
    create(a.receipt,dict(status='PASS',implementation=sources,cases=cases,disposable_only=True,production_identities_consumed=0,production_learner_fits=0,all_learner_fits=0,real_host_qualification_performed=False,physical_reboot_performed=False,fixture_root=str(root)))

if __name__=='__main__':main()
