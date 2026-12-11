"""Real multi-process routing acceptance; no authorization functions are mocked."""
import argparse
import json
import subprocess
import sys
import tarfile
from contextlib import contextmanager
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require,IntegrityError,SafetyError,check_artifacts
from tools.final_grid_v2.evidence_store import create
from . import authorization as auth,runtime_binding as rb,consent
from .disposable import build
from .route_check import routes

@contextmanager
def altered(path, mutate):
    path=Path(path);original=path.read_text();value=json.loads(original);mutate(value)
    path.write_text(json.dumps(value))
    try:yield
    finally:path.write_text(original)

def invoke(runtime):
    command=[sys.executable,'-m','tools.final_grid_resourcewait_v1.cli','run',str(runtime),'--disposable']
    p=subprocess.run(command,capture_output=True,text=True,timeout=90)
    return dict(argv=command,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)

def main():
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');p.add_argument('archive');a=p.parse_args()
    root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh disposable /tmp root required')
    root.mkdir();negative={}
    base=build(root/'success');c=read(base)
    runtime=rb.bind(base,c['host_qualification'],Path(c['runtime_bindings_root'])/'one');r=read(runtime)

    def reject(name, fn):
        try:fn()
        except (IntegrityError,SafetyError,ValueError,FileNotFoundError,FileExistsError) as exc:
            negative[name]=dict(status='REJECTED',error=type(exc).__name__+': '+str(exc));return
        raise AssertionError('Invalid route unexpectedly accepted: '+name)

    auth.execution_gate(r)
    for key,value in [('model','scientific-consent-runtime-binding-v2'),('boot_id','WRONG_BOOT'),('consent_sha256','0'*64),('qualification_sha256','0'*64)]:
        with altered(r['approval'],lambda x,k=key,v=value:x['runtime_binding'].__setitem__(k,v)):
            reject('runtime-'+key,lambda:auth.execution_gate(r))
    with altered(c['researcher_consent'],lambda x:x.__setitem__('model','scientific-consent-runtime-binding-v2')):
        reject('v2-consent',lambda:auth.execution_gate(r))
    with altered(c['researcher_consent'],lambda x:x.__setitem__('status','NOT_AUTHORIZED')):
        reject('absent-valid-consent',lambda:auth.execution_gate(r))
    with altered(c['implementation'],lambda x:x[0].__setitem__('sha256','0'*64)):
        reject('implementation',lambda:auth.execution_gate(r))
    with altered(c['remaining_manifest'],lambda x:x['unit_ids'].append('routing-fixture-excluded')):
        reject('scope',lambda:auth.execution_gate(r))
    bad=dict(r,environment_sha256='WRONG_ENVIRONMENT')
    reject('environment',lambda:auth.execution_gate(bad))
    for name,uid in [('excluded','routing-fixture-excluded'),('real-production-id','a330b6c6f92785edd58bb992ce864bd6536cd77703b88e15347508d340b7178d')]:
        reject(name,lambda u=uid:auth.authorize_unit(r,u,{}))
    no_fixture_cli=subprocess.run([sys.executable,'-m','tools.final_grid_resourcewait_v1.cli','check',str(runtime)],capture_output=True,text=True,timeout=10)
    require(no_fixture_cli.returncode!=0,'Production CLI accepted disposable authorization')
    negative['production-cli-rejects-disposable']=dict(status='REJECTED',error=no_fixture_cli.stderr[-1000:])
    uid=read(c['remaining_manifest'])['unit_ids'][0]
    consumed=Path(c['consumed_root'])/(uid+'.json');create(consumed,{'fixture_only':True})
    reject('consumed',lambda:auth.preflight_absence(r));consumed.unlink()
    with altered(c['host_qualification'],lambda x:x.__setitem__('boot_id','WRONG_BOOT')):
        reject('stale-qualification',lambda:rb.bind(base,c['host_qualification'],Path(c['runtime_bindings_root'])/'stale'))
    with altered(c['host_qualification'],lambda x:x.__setitem__('qualifier_version','LEGACY_UNSAFE_QUALIFIER')):
        reject('legacy-oom-qualifier',lambda:rb.bind(base,c['host_qualification'],Path(c['runtime_bindings_root'])/'legacy-oom'))
    with altered(Path(c['fixture_root'])/'local_oom.json',lambda x:x['resource_before'].__setitem__('memory.swap.max','max')):
        with altered(c['host_qualification'],lambda q:[t.__setitem__('receipt_sha256',sha(t['receipt_path'])) for t in q['tests'] if t['test']=='local_oom']):
            reject('swap-enabled-oom-proof',lambda:rb.bind(base,c['host_qualification'],Path(c['runtime_bindings_root'])/'bad-oom'))
    with altered(c['fixture_host_snapshot'],lambda x:x.__setitem__('available_memory_bytes',0)):
        reject('unsafe-resources',lambda:rb.live_checks(r))
    # Binding itself is create-only even before any unit starts.
    reject('duplicate-binding',lambda:rb.bind(base,c['host_qualification'],Path(c['runtime_bindings_root'])/'one'))
    result=invoke(runtime);require(result['returncode']==0,'Success fixture failed: '+str(result))
    epoch=Path(r['epoch_root']);recon=read(epoch/'final_reconciliation.json')
    require(recon['status']=='PASS' and recon['counts']=={'VERIFIED_SUCCESS':4},'Incomplete successful reconciliation')
    stages=[read(f) for f in sorted((epoch/'events').glob('*.json')) if read(f)['kind']=='STAGE_START']
    require(len(stages)==2,'Stage progression missing')
    for uid in read(c['remaining_manifest'])['unit_ids']:
        folder=Path(c['output'])/uid;admin=epoch/'units'/uid
        require(read(folder/'inert_worker_entry.json')['scientific_worker_called'] is False,'Scientific worker called')
        require((admin/'worker_entered.json').exists(),'Worker ownership handshake missing')
        require(read(admin/'audit_process.json')['returncode']==0 and read(admin/'audit.json')['status']=='PASS','Real verifier subprocess missing')
        require(read(admin/'disposition.json')['status']=='VERIFIED_SUCCESS','Disposition missing')
    duplicate=invoke(runtime);require(duplicate['returncode']!=0,'Duplicate campaign accepted')

    bad_base=build(root/'invalid-evidence',corrupt=True);b=read(bad_base)
    bad_runtime=rb.bind(bad_base,b['host_qualification'],Path(b['runtime_bindings_root'])/'one')
    invalid=invoke(bad_runtime);require(invalid['returncode']!=0,'Corrupted condition accepted')
    terminal=read(Path(b['epoch_root'])/'campaign_terminal.json')
    require(terminal['status']=='INDEPENDENT_VERIFICATION_FAILURE','Wrong integrity disposition')
    incomplete=read(Path(b['epoch_root'])/'final_reconciliation.json')
    require(incomplete['counts']=={'VERIFIED_SUCCESS':1,'COMPLETED_UNVERIFIED':1,'UNATTEMPTED':2},'Integrity failure did not stop exactly')
    crash_base=build(root/'worker-crash',crash=True);cc=read(crash_base)
    crash_runtime=rb.bind(crash_base,cc['host_qualification'],Path(cc['runtime_bindings_root'])/'one')
    crashed=invoke(crash_runtime);require(crashed['returncode']!=0,'Unknown worker crash accepted')
    crash_epoch=Path(cc['epoch_root']);crash_uid=read(cc['remaining_manifest'])['unit_ids'][0]
    require(read(crash_epoch/'campaign_terminal.json')['status']=='TERMINAL_FAILURE','Unknown worker failure did not stop')
    require(read(crash_epoch/'units'/crash_uid/'audit.json')['status']=='STOP','Failure audit did not use governed stop policy')
    table=routes()
    check_artifacts(read(c['implementation']))
    with tarfile.open(a.archive,'x:gz') as archive:archive.add(root,arcname='disposable',recursive=True)
    report=dict(status='PASS',scope='DISPOSABLE_AUTHORIZATION_ROUTING_ACCEPTANCE_NOT_HOST_QUALIFICATION',
        tested_implementation_sha256=sha(c['implementation']),route_compatibility=table,negative_cases=negative,success=result,duplicate=duplicate,invalid_evidence=invalid,
        multi_unit_disposable_status='FINITE_CAMPAIGN_ACCOUNTED',successful_counts=recon['counts'],stage_count=len(stages),
        invalid_counts=incomplete['counts'],worker_crash=crashed,archive=dict(path=str(Path(a.archive).resolve()),sha256=sha(a.archive)),
        fixture_root=str(root),authorization_functions_mocked=False,scientific_worker_called=False,learner_fits=0,production_identities_consumed=0,
        limitations=['Systemd/delegated-cgroup kernels are not exercised by this process-group fixture transport; fresh researcher-run host qualification remains mandatory.',
                     'Synthetic signed /tmp receipts are not production researcher consent or host qualification.',
                     'Frozen scientific worker and fits are intentionally not executed. Production signed scope is statically inspected, not dispatched.'])
    create(a.receipt,report);print(json.dumps(report,sort_keys=True))

if __name__=='__main__':main()
