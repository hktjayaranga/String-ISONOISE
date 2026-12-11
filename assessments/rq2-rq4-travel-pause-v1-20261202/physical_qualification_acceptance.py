"""Existing bounded real-host probes under a disposable /tmp consent only."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,require,sha
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import wait_for
from tools.final_grid_travel_v1.acceptance import fixture,command,await_pause,ENV
from tools.final_grid_travel_v1 import policy,control,clearance
from tools.final_grid_travel_v1.install import install

p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');a=p.parse_args();root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh disposable root required');root.mkdir()
sources=policy.source_inventory();accept=root/'synthetic-acceptance.json';create(accept,dict(status='PASS',implementation=sources,production_identities_consumed=0,production_learner_fits=0,disposable_only=True))
path,c,previous,historical=fixture(root/'qualification','normal',accept);out=root/'qualification/actual-host-probes';log=(root/'real-qualification.log').open('w')
args=[sys.executable,'-B','-m','tools.final_grid_travel_v1.entry','qualify',str(path),c['execution_controls'],c['implementation'],c['environment_sha256'],str(out)]
child=subprocess.Popen(args,cwd=ROOT,env=ENV,stdout=log,stderr=log)
wait_for(lambda:(out/'study_limits.json').exists() or child.poll() is not None,seconds=90)
require(child.poll() is None,'Real qualifier ended before pause could be tested: '+(root/'real-qualification.log').read_text())
request=command('pause',path);require(request['returncode']==0,'Pause of actual qualifier rejected')
premature=command('confirm',path);require(premature['returncode']!=0,'Active real qualifier granted clearance')
child.wait(timeout=1800);log.close();require(child.returncode==75,'Real qualifier did not complete then pause: '+(root/'real-qualification.log').read_text())
q=read(out/'qualification.json');require(q['status']=='PASS' and q['final_units_executed']==0 and q['learner_fits']==0,'Actual host probes failed')
install()
from tools.final_grid_oom_v1.verify import verify
verify(c,str(out/'qualification.json'))
services=[r['evidence']['name'] for r in control.journal(c) if r['kind']=='SERVICE']
actual=[clearance.service({'authorization_domain':'PRODUCTION'},name) for name in services]
proof=await_pause(path)
require(sources==policy.source_inventory(),'Sources changed during physical qualification')
create(a.receipt,dict(status='PASS',implementation=sources,real_host_qualification=True,physical_reboot=False,qualification_path=str(out/'qualification.json'),qualification_sha256=sha(out/'qualification.json'),tests=q['tests'],actual_inactive_service_and_empty_cgroup=actual,premature_clearance_rejected=True,graceful_clearance=proof,production_identities_consumed=0,production_learner_fits=0,all_learner_fits=0,fixture_root=str(root)))
print('PASS actual disposable host qualification, graceful pause and real service/cgroup clearance')
