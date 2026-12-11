"""Pause accepted before next STAGE_START must preserve the unstarted deadline."""
import argparse,json
from pathlib import Path
from tools.final_grid_v2.common import read,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import wait_for,done
from tools.final_grid_resumable_v1.ledger import replay,summary
from tools.final_grid_travel_v1.acceptance import fixture,launch,command,await_pause,custom_runner,BOOTSTRAP
from tools.final_grid_travel_v1 import policy

p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('receipt');a=p.parse_args();root=Path(a.root).resolve();require(root.is_relative_to(Path('/tmp')) and not root.exists(),'Fresh disposable namespace');root.mkdir()
sources=policy.source_inventory();accept=root/'synthetic-acceptance.json';create(accept,dict(status='PASS',implementation=sources,production_identities_consumed=0,production_learner_fits=0,disposable_only=True))
path,c,previous,historical=fixture(root/'stage-boundary','normal',accept);case=Path(c['fixture_root']);custom_runner(c);(case/'mode').write_text('stage-boundary')
injection='''
stage_transition=controller.transition
def stage_gate(ledger,**kw):
 if kw.get('kind')=='STAGE_START' and kw.get('evidence',{}).get('stage')==2:barrier('stage')
 return stage_transition(ledger,**kw)
controller.transition=stage_gate
'''
(case/'bootstrap.py').write_text(BOOTSTRAP.replace("sys.argv=['fixture',action,*args]",injection+"\nsys.argv=['fixture',action,*args]"))
first=launch(path);require(first['returncode']==0,'Stage test failed launch')
wait_for((case/'stage.ready').exists,seconds=45);require(command('pause',path)['returncode']==0,'Stage pause rejected');require(command('confirm',path)['returncode']!=0,'Live stage transition granted clearance')
(case/'stage.release').write_text('release');proof=await_pause(path);state=replay(c['ledger_root'])
require(not any(e['kind']=='STAGE_START' and e['evidence']['stage']==2 for e in state['events']),'Pause started next stage deadline')
require(state['statuses']['routing-fixture-1']=='VERIFIED' and state['statuses']['routing-fixture-2']=='UNATTEMPTED','Stage pause lost/claimed an identity')
(case/'mode').write_text('normal');# Restore bootstrap without the test-only stage barrier.
(case/'bootstrap.py').write_text(BOOTSTRAP)
resumed=launch(path);require(resumed['returncode']==0,'Stage resume rejected');require(wait_for(lambda:done(c),seconds=60)['status']=='FINITE_CAMPAIGN_ACCOUNTED','Stage resume incomplete')
require(sources==policy.source_inventory(),'Sources changed during stage test')
create(a.receipt,dict(status='PASS',implementation=sources,stage_start_serialization='PASS',unstarted_deadline_preserved=True,pause_clearance=proof,ledger=summary(c['ledger_root']),production_identities_consumed=0,all_learner_fits=0,fixture_root=str(root)))
print('Stage boundary acceptance PASS')
