"""Black-box acceptance through actual additive CLI, supervisor and old launcher."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from tools.final_grid_v2.common import ROOT,read,sha,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import build, wait_for, runtime, done
from tools.final_grid_resumable_v1.ledger import replay, summary
from . import policy
from .prepare import prepare


def command(*args,timeout=90):
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1')
    r=subprocess.run([sys.executable,'-B','-m','tools.final_grid_samplerfix_v1.entry',*map(str,args)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=timeout)
    return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)


def launch(path,amended=False):
    c=read(path);env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1',FINAL_GRID_FIXTURE_SYSTEMD_RUN=str(Path(c['fixture_root'])/'fake-systemd-run'))
    script=ROOT/('tools/final_grid_samplerfix_v1/launch.sh' if amended else 'tools/final_grid_resumable_v1/launch.sh')
    r=subprocess.run(['bash',str(script),'--disposable',str(path)],env=env,capture_output=True,text=True,timeout=90)
    return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)


def alter_synthetic_parent(path,**updates):
    # Synthetic researcher-owned setup only, before any fixture execution.
    c=read(path);c.update(updates);Path(path).write_text(json.dumps(c))
    terms=read(c['consent_terms']);terms['campaign']=c;Path(c['consent_terms']).write_text(json.dumps(terms))
    Path(c['consent_request']).write_text('SYNTHETIC ONLY\nCONSENT_TERMS_SHA256: '+sha(c['consent_terms']))
    evidence=Path(c['fixture_root'])/'synthetic-evidence-resealed.txt';evidence.write_text('I approve resumable execution policy Synthetic Fixture Researcher '+sha(c['consent_request'])+' '+sha(c['consent_terms']))
    Path(c['researcher_consent']).unlink()
    from tools.final_grid_resumable_v1.approval import record
    record(path,evidence,'Synthetic Fixture Researcher')
    return c


def snapshot(roots):
    return {str(p):sha(p) for root in roots for p in Path(root).rglob('*') if p.is_file()}


def attest(path):
    c=read(path);p=read(c[policy.KEY]);file=Path(c['fixture_root'])/'specific-synthetic-recovery.txt';file.write_text(policy.wording(c,'Synthetic Fixture Researcher'))
    r=command('record','--campaign',path,'--evidence',file,'--researcher','Synthetic Fixture Researcher')
    require(r['returncode']==0,'Fixture attestation rejected: '+str(r));return r


def scenario(root,mode,acceptance):
    parent=build(root)
    updates=dict(fixture_crash_unit='routing-fixture-0')
    if mode=='future-integrity':updates['fixture_corrupt_unit']='routing-fixture-1'
    if mode in {'transient','persistent'}:
        healthy=read(read(parent)['fixture_host_snapshot']);low=dict(healthy,available_memory_bytes=1024**3)
        updates['fixture_wait_scenarios']={'routing-fixture-1':[low,healthy] if mode=='transient' else [low]}
    c=alter_synthetic_parent(parent,**updates)
    if mode=='future-unknown':Path(c['fixture_hold_file']).write_text('routing-fixture-2')
    initial=launch(parent);require(initial['returncode']==0,'Initial fixture launch failed: '+str(initial))
    terminal=wait_for(lambda:done(c));require(not terminal['resume_allowed'],'Initial unknown failure did not STOP')
    r=read(runtime(c));sid=r['session_id'];uid='routing-fixture-0'
    require(read(Path(r['epoch_root'])/'units'/uid/'audit.json')['policy_class']=='UNKNOWN_WORKER_FAILURE','Expected actual unknown audit')
    roots=[c[k] for k in ['output','session_root','ledger_root','consumed_root','runtime_bindings_root']]
    historical=snapshot(roots)
    diagnosis=Path(c['fixture_root'])/'diagnosis.txt';diagnosis.write_text('SYNTHETIC STOP recovery test; no production execution')
    amended=prepare(parent,Path(c['fixture_root'])/'sampler-amendment',acceptance,diagnosis,sid,uid);new=read(amended)
    noauth=launch(amended,True);require(noauth['returncode']!=0,'Unattested recovery accepted')
    require(snapshot(roots)==historical,'Unattested attempt changed history')
    attest(amended)
    wrong=Path(c['fixture_root'])/'wrong-recovery.txt';wrong.write_text('I approve an unrelated recovery')
    rejected=command('record','--campaign',amended,'--evidence',wrong,'--researcher','Synthetic Fixture Researcher')
    require(rejected['returncode']!=0,'Unbound researcher wording accepted')
    if mode=='normal':
        orphan=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)','tools.final_grid_samplerfix_v1.entry','worker'])
        try:
            blocked=launch(amended,True)
            require(blocked['returncode']!=0 and 'Existing additive worker/auditor' in blocked['stderr'],'Orphan corrected worker not detected')
        finally:
            orphan.terminate();orphan.wait(timeout=5)
    if mode=='timeout':Path(c['fixture_hold_file']).write_text('routing-fixture-1')
    first=launch(amended,True);require(first['returncode']==0,'Amended launcher failed: '+str(first))
    if mode=='future-unknown':
        def owner():
            p=Path(read(runtime(new))['epoch_root'])/'units/routing-fixture-2/owner.json'
            return read(p) if p.exists() and (Path(c['output'])/'routing-fixture-2/ACTIVE_FIXTURE.json').exists() else None
        own=wait_for(owner,seconds=60);os.kill(own['worker']['pid'],signal.SIGKILL)
    terminal=wait_for(lambda:done(new),seconds=60);state=replay(new['ledger_root'])
    if mode=='future-unknown':
        require(terminal['resume_allowed'] is False and terminal['status']=='STUDY_STOP','Future unknown failure did not STOP')
        rr=read(Path(read(runtime(new))['epoch_root'])/'units/routing-fixture-2/audit.json');require(rr['policy_class']=='UNKNOWN_WORKER_FAILURE','Future unknown class changed')
        blocked=launch(amended,True);require(blocked['returncode']!=0,'Future prohibited stop exception widened')
        require(state['statuses']['routing-fixture-3']=='UNATTEMPTED','Dispatched beyond prohibited failure')
    elif mode=='future-integrity':
        require(terminal['resume_allowed'] is False and terminal['status']=='STUDY_STOP','Future integrity failure did not STOP')
        require(state['statuses']['routing-fixture-2']=='UNATTEMPTED','Dispatched beyond verifier failure')
        require(launch(amended,True)['returncode']!=0,'Future integrity latch bypassed')
    elif mode=='persistent':
        require(terminal['status']=='RESOURCE_WAIT_EXPIRED' and terminal['resume_allowed'],'Bounded RAM wait changed')
        require(state['statuses']['routing-fixture-1']=='UNATTEMPTED','RAM wait consumed an identity')
        waited=sum(e['evidence'].get('seconds',0) for e in state['events'] if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'})
        require(waited==1800,'Per-boundary RAM allowance changed')
    else:
        require(terminal['status']=='FINITE_CAMPAIGN_ACCOUNTED','Fixture continuation failed: '+str(terminal))
        if mode=='timeout':
            rr=read(Path(read(runtime(new))['epoch_root'])/'units/routing-fixture-1/audit.json');require(rr['policy_class']=='UNIT_WALL_TIMEOUT' and rr['status']=='PASS_CONTINUE','Timeout handling changed')
        # Reusable launcher can run again; no identity may execute twice.
        repeat=launch(amended,True);require(repeat['returncode']==0,'Reusable amended launch rejected')
        require(wait_for(lambda:done(new),seconds=60)['status']=='FINITE_CAMPAIGN_ACCOUNTED','Idempotent resume failed')
        if mode=='transient':require(any(e['kind']=='RESOURCE_WAIT' for e in state['events']),'Transient RAM wait not exercised')
    for p,h in historical.items():require(Path(p).is_file() and sha(p)==h,'Historical evidence changed: '+p)
    events=replay(new['ledger_root'])['events'];claims=[e['unit_id'] for e in events if e['kind']=='UNIT_INTENT'];require(len(claims)==len(set(claims)),'Consumed identity dispatched twice')
    for uid in read(new['remaining_manifest'])['unit_ids']:
        out=Path(new['output'])/uid
        if uid=='routing-fixture-0' or not (out/'request.json').exists():continue
        require(read(out/'sampler_amendment.json')['policy']=='TIMED_BACKGROUND_TRACEBACK_DISABLED','Corrected worker entry not reached')
    if mode=='normal':
        # Tamper only a copied fixture STOP receipt: exact hash exception must reject.
        plan=read(new[policy.KEY]);p=Path(plan['terminal_path']);original=p.read_bytes();p.write_bytes(original+b' ')
        rejected=command('cli','inspect',amended,'--disposable');p.write_bytes(original)
        require(rejected['returncode']!=0,'Changed historical STOP accepted')
        # The supplemental runtime proof cannot be omitted or rebound silently.
        rpath=runtime(new);r=read(rpath);bp=Path(r['runtime_binding']);original=bp.read_bytes();value=read(bp)
        require('sampler_decision_sha256' in value,'Runtime omits new researcher decision')
        value.pop('sampler_recovery_sha256');bp.write_text(json.dumps(value))
        rejected=command('cli','check',rpath,'--disposable');bp.write_bytes(original)
        require(rejected['returncode']!=0,'Runtime without amendment binding accepted')
        # Historical consumed request cannot enter the corrected worker again.
        rejected=command('worker',Path(c['output'])/'routing-fixture-0/request.json',Path(read(runtime(c))['epoch_root'])/'units/routing-fixture-0/owner.json')
        require(rejected['returncode']!=0,'Historical consumed worker request accepted')
        # Independently count historical plus new runtime evidence under the same
        # cumulative allowance, including administrative files from both epochs.
        program='''from tools.final_grid_samplerfix_v1.install import install
install()
from tools.final_grid_resumable_v1 import controller
from tools.final_grid_v2.common import read
from pathlib import Path
import sys
c=read(sys.argv[1]);p=read(read(c["sampler_recovery_amendment"])["parent_campaign"])
roots=[Path(c[k]) for k in ("ledger_root","session_root","runtime_bindings_root","output","consumed_root")]+[Path(p["runtime_bindings_root"])]
files={f.resolve() for root in roots for f in root.rglob("*") if f.is_file()}
assert controller._bytes(c)==sum(f.stat().st_size for f in files)
'''
        r=subprocess.run([sys.executable,'-B','-c',program,str(amended)],cwd=ROOT,env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1'),capture_output=True,text=True,timeout=30)
        require(r.returncode==0,'Cumulative output accounting changed: '+r.stderr)
    return dict(status='PASS',initial=initial,unauthorized=noauth,authorized=first,terminal=terminal,counts=summary(new['ledger_root'])['counts'],historical_files_preserved=len(historical),unique_consumed_claims=claims,fixture_root=str(root))


def main():
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');a=p.parse_args();root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh /tmp fixture root required');root.mkdir()
    sources=policy.source_inventory();accept=root/'synthetic-acceptance.json';create(accept,dict(status='PASS',implementation=sources,disposable_only=True,production_identities_consumed=0))
    cases={}
    for mode in ['normal','timeout','future-unknown','future-integrity','transient','persistent']:
        cases[mode]=scenario(root/mode,mode,accept)
    # Real frozen scientific unit on synthetic in-memory evidence, two subprocesses.
    for corrected,name in [(False,'science-control'),(True,'science-corrected')]:
        args=[sys.executable,'-B','-m','tools.final_grid_samplerfix_v1.science_fixture',str(root/name)]
        if corrected:args+=['--corrected']
        env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1')
        r=subprocess.run(args,cwd=ROOT,env=env,capture_output=True,text=True,timeout=90)
        require(r.returncode==0,'Scientific fixture failed: '+r.stdout+r.stderr)
    baseline=read(root/'science-control/comparison.json');corrected=read(root/'science-corrected/comparison.json')
    require(baseline==corrected,'Synthetic scientific computation or fitting semantics changed')
    cases['scientific_equivalence']=dict(status='PASS',synthetic_fits_per_arm=baseline['fit_count'],identical=['all fit matrices/labels/parameters','noise seeds and manifests','SISON trace/query selection','RND query selection','all four condition metrics and predictions'],baseline_sha256=sha(root/'science-control/comparison.json'),corrected_sha256=sha(root/'science-corrected/comparison.json'))
    require(sources==policy.source_inventory(),'Additive sources changed during acceptance')
    create(a.receipt,dict(status='PASS',implementation=sources,cases=cases,disposable_only=True,production_identities_consumed=0,production_learner_fits=0,real_host_qualification_performed=False,fixture_root=str(root)))
    print('PASS',len(cases),'acceptance groups')

if __name__=='__main__':main()
