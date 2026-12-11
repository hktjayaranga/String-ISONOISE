"""Black-box reusable-launcher acceptance using saved evidence and inert workers."""
import argparse,json,os,signal,subprocess,sys,time,tarfile
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,require,sha,identity
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resourcewait_v1.disposable import build as inherited_fixture
from .ledger import initialise,summary,replay
from .authorization import MODEL


def build(root,mode='normal'):
    root=Path(root).resolve();path=inherited_fixture(root,corrupt=mode=='invalid')
    base=read(path)
    c=dict(base,ledger_root=str(root/'ledger'),session_root=str(root/'sessions'),runtime_bindings_root=str(root/'new-bindings'),researcher_consent=str(root/'consent-new.json'),consent_terms=str(root/'terms-new.json'),consent_request=str(root/'request-new.md'),fixture_boot_file=str(root/'boot'),fixture_pause_file=str(root/'pause'),fixture_hold_file=str(root/'hold'))
    for key,value in [('fixture_boot_file','BOOT-A'),('fixture_pause_file','routing-fixture-0' if mode=='recovery' else ''),('fixture_hold_file','routing-fixture-0' if mode in {'active','timeout'} else '')]:Path(c[key]).write_text(value)
    # Exercise the same complete D1-D7/legacy-worker envelope as production.
    from .prepare import PARENT
    parent=read(PARENT)
    c['approval_template']=str(root/'legacy-worker-template.json')
    create(c['approval_template'],read(parent['approval_template']))
    files={r['path'] for r in read(base['implementation'])}
    files.update(str(p.resolve()) for p in Path(__file__).parent.iterdir() if p.suffix in {'.py','.sh'})
    c['implementation']=str(root/'implementation-new.json');create(c['implementation'],[dict(path=p,sha256=sha(p)) for p in sorted(files)])
    if mode in {'transient','persistent'}:
        healthy=read(c['fixture_host_snapshot']);low=dict(healthy,available_memory_bytes=1024**3)
        c['fixture_wait_scenarios']={'routing-fixture-1':[low,healthy] if mode=='transient' else [low]}
    initialise(c['ledger_root'],dict(total=4,units=read(c['history_inventory'])['units'],original_grid_sha256=sha(c['unit_manifest']),inventory_sha256=sha(c['history_inventory']),remaining_manifest_sha256=sha(c['remaining_manifest'])))
    consent=root/'CONSENT_CAMPAIGN_NEW.json';create(consent,c)
    bindings={k:dict(path=v,sha256=sha(v)) for k,v in c.items() if isinstance(v,str) and Path(v).is_file() and k not in {'consent_terms','consent_request','researcher_consent','approval','host_qualification','fixture_host_snapshot','fixture_boot_file','fixture_pause_file','fixture_hold_file'}}
    terms=dict(model=MODEL,campaign=c,bindings=bindings,bootstrap_sha256=sha(Path(c['ledger_root'])/'LEDGER_BOOTSTRAP.json'))
    create(c['consent_terms'],terms);Path(c['consent_request']).write_text('SYNTHETIC TEST ONLY\nCONSENT_TERMS_SHA256: '+sha(c['consent_terms']))
    evidence=root/'synthetic-evidence.txt';evidence.write_text('I approve resumable execution policy (SYNTHETIC ONLY) Synthetic Fixture Researcher '+sha(c['consent_request'])+' '+sha(c['consent_terms']))
    from .approval import record
    record(consent,evidence,'Synthetic Fixture Researcher')
    runner=root/'fake-systemd-run'
    runner.write_text('''#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
args=sys.argv[1:]
for i,a in enumerate(args):
 if a.endswith('/.venv/bin/python'):
  command=args[i:];break
else:raise SystemExit('No controller submitted')
runtime=Path(command[command.index('resume')+1]);root=runtime.parent
log=(root/'service.log').open('w')
p=subprocess.Popen(command,stdout=log,stderr=log,start_new_session=True,close_fds=True)
(root/'service-pid.txt').write_text(str(p.pid))
(root/'submission.json').write_text(json.dumps(args))
''');runner.chmod(0o700)
    return consent


def launch(path):
    c=read(path);env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT),PYTHONDONTWRITEBYTECODE='1',FINAL_GRID_FIXTURE_SYSTEMD_RUN=str(Path(c['fixture_root'])/'fake-systemd-run'))
    result=subprocess.run(['bash',str(ROOT/'tools/final_grid_resumable_v1/launch.sh'),'--disposable',str(path)],env=env,capture_output=True,text=True,timeout=60)
    return dict(returncode=result.returncode,stdout=result.stdout,stderr=result.stderr)


def wait_for(fn,seconds=25):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=fn()
        if value:return value
        time.sleep(.05)
    raise AssertionError('Timed out waiting for disposable evidence')


def runtime(c):
    return sorted(Path(c['runtime_bindings_root']).glob('*/RUNTIME_CAMPAIGN.json'),key=lambda p:p.stat().st_mtime_ns)[-1]


def done(c):
    path=Path(read(runtime(c))['epoch_root'])/'TERMINAL.json'
    return read(path) if path.exists() else None


def rejection(action):
    try:action()
    except Exception as exc:return dict(status='REJECTED',error=type(exc).__name__+': '+str(exc))
    raise AssertionError('Invalid authorization unexpectedly accepted')


def main():
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');a=p.parse_args()
    root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh /tmp acceptance namespace required');root.mkdir()
    from .prepare import source_inventory
    implementation=source_inventory()
    cases={}
    for mode in ('normal','recovery','active','invalid','transient','persistent','timeout'):
        path=build(root/mode,mode);c=read(path);first=launch(path)
        require(first['returncode']==0,'Launcher failed '+mode+': '+str(first))
        rpath=runtime(c);r=read(rpath);sid=r['session_id'];session=Path(r['epoch_root'])
        from tools.expanded_v7.approval import require_approval
        from tools.expanded_v9.controller import verify_bound_campaign
        envelope=read(r['approval'])
        require_approval(envelope,cohort_path=r['cohort'],split_path=r['split'],protocol_path=r['protocol'])
        verify_bound_campaign(r,envelope)
        if mode in {'recovery','active'}:
            barrier='PAUSED_BEFORE_AUDIT.json' if mode=='recovery' else 'worker_entered.json'
            wait_for(lambda:(session/'units/routing-fixture-0'/barrier).exists())
            if mode=='active':wait_for(lambda:(Path(c['output'])/'routing-fixture-0/ACTIVE_FIXTURE.json').exists())
            second=launch(path);require(second['returncode']!=0,'Concurrent launcher accepted')
            request=Path(c['output'])/'routing-fixture-0/request.json';original=sha(request)
            owner=read(session/'SESSION.json')['controller'];os.kill(owner['pid'],signal.SIGKILL if mode=='recovery' else signal.SIGTERM)
            if mode=='recovery':
                def gone():
                    try:return Path('/proc',str(owner['pid']),'stat').read_text().rsplit(')',1)[1].split()[0]=='Z'
                    except FileNotFoundError:return True
                wait_for(gone)
                require(not (session/'TERMINAL.json').exists(),'Abrupt controller death unexpectedly published a terminal')
            else:
                terminal=wait_for(lambda:done(c));require(terminal['resume_allowed'],'Interruption incorrectly latched')
            # Same kernel boot, explicit simulated boot identities for the
            # authorization layer; existing real qualification validator also runs.
            Path(c['fixture_boot_file']).write_text('BOOT-B')
            from .authorization import validate_runtime
            stale=rejection(lambda:validate_runtime(r))
            Path(c['fixture_pause_file']).write_text('');Path(c['fixture_hold_file']).write_text('')
            resumed=launch(path);require(resumed['returncode']==0,'Reusable launch failed: '+str(resumed))
            terminal=wait_for(lambda:done(c));require(terminal['status']=='FINITE_CAMPAIGN_ACCOUNTED','Resume failed: '+str(terminal))
            require(sha(request)==original,'Historical request modified')
            counts=summary(c['ledger_root'])['counts'];expected={'VERIFIED':4} if mode=='recovery' else {'INTERRUPTED_UNRESOLVED':1,'VERIFIED':3}
            require(counts==expected,'Wrong recovered inventory '+str(counts))
            if mode=='recovery':
                fresh=read(runtime(c));audit=read(Path(fresh['epoch_root'])/'units/routing-fixture-0/audit.json')
                require(audit['recovery_runtime_sha256']==sha(runtime(c)) and audit['request_sha256']==original,'Audit not bound to fresh recovery runtime')
                events=replay(c['ledger_root'])['events'];recovered=next(e['sequence'] for e in events if e['kind']=='RECOVERED_INDEPENDENT_VERIFICATION');next_claim=next(e['sequence'] for e in events if e['kind']=='UNIT_INTENT' and e['unit_id']=='routing-fixture-1');require(recovered<next_claim,'Next unit dispatched before recovery')
            cases[mode]=dict(status='PASS',first=first,concurrent=second,stale_runtime=stale,terminal=terminal,counts=counts,historical_request_sha256=original)
        else:
            terminal=wait_for(lambda:done(c));counts=summary(c['ledger_root'])['counts']
            if mode=='invalid':
                require(not terminal['resume_allowed'] and terminal['status']=='STUDY_STOP','Integrity failure not latched')
                blocked=launch(path);require(blocked['returncode']!=0,'Prohibited stop bypassed')
            elif mode=='persistent':require(terminal['status']=='RESOURCE_WAIT_EXPIRED' and counts=={'UNATTEMPTED':3,'VERIFIED':1},'Persistent wait consumed identity')
            elif mode=='timeout':require(terminal['status']=='FINITE_CAMPAIGN_ACCOUNTED' and counts=={'FAILED':1,'VERIFIED':3},'Independently audited local timeout did not continue')
            else:require(counts=={'VERIFIED':4},'Normal/temporary shortage did not complete')
            cases[mode]=dict(status='PASS',launch=first,terminal=terminal,counts=counts)
    # Static real production path uses the actual scientific/environment/data
    # validators only. It never fabricates production consent or invokes fits.
    from .prepare import PARENT
    from tools.final_95.authorization import static_check,authorize
    production=read(PARENT);files={r['path'] for r in read(production['implementation'])}
    files.update(str(p.resolve()) for p in Path(__file__).parent.iterdir() if p.suffix in {'.py','.sh'})
    fp=root/'production-preflight-implementation.json';create(fp,[dict(path=p,sha256=sha(p)) for p in sorted(files)])
    candidate=dict(production,implementation=str(fp),authorization_domain='PRODUCTION')
    static_result=static_check(candidate)
    # Existing real researcher-approved worker authorization (read-only).
    historical_claim=read(ROOT/'results/expanded-fixed-v9/v11/full-grid-8425-resourcewait-v1-20261126/claim.json')
    approved=read(historical_claim['campaign_path']);legacy=authorize(approved)
    cases['production_preflight']=dict(status='PASS',static_result=static_result,unchanged_scientific_worker_authorization=bool(legacy['final_execution_authorized']),no_worker_entry=True)
    require(implementation==source_inventory(),'Executable source changed during acceptance')
    create(a.receipt,dict(status='PASS',implementation=implementation,cases=cases,fixture_root=str(root),real_host_qualification_performed=False,authorization_mocked=False,production_identities_consumed=0,learner_fits=0,scientific_worker_called=False))
    print('PASS',len(cases),'actual-launcher scenarios')
if __name__=='__main__':main()
