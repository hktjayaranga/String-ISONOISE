"""Read-only real-host diagnosis; no authorization, qualification, or execution."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.final_grid_v2.common import read,sha
from tools.final_grid_travel_v1 import control
from tools.final_grid_travel_v1.startup_recovery_check import prove
root=Path(__file__).resolve().parent
c=read(root.parents[0]/'rq2-rq4-travel-pause-v1-20261202/release/CONSENT_CAMPAIGN.json')
rows=control.journal(c);ends={r['evidence']['actor_id'] for r in rows if r['kind']=='ACTOR_END'}
failures=[r for r in rows if r['kind']=='LAUNCH_TERMINAL' and r['evidence']['outcome']=='FAILED']
actors=[r for r in rows if r['kind']=='ACTOR_BEGIN' and r['evidence']['role'] not in {'worker','verify'} and r['evidence']['actor_id'] not in ends]
p=dict(historical_startups=read(root/'BASELINE_CONTROL.json')['historical_startups'],bindings=dict(preservation=dict(path=str(root/'PRESERVED_FILES.jsonl'),sha256=sha(root/'PRESERVED_FILES.jsonl'))))
result=prove(c,p,rows,failures,actors,ignore_actor=None,qualification=None,history=True)
result.update(scope='READ_ONLY_PREPARATION_NOT_RECOVERY_OR_SHUTDOWN_CLEARANCE',authorization_recorded=False,production_launched=False)
(root/'INDEPENDENT_HOST_DIAGNOSIS.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps(result,sort_keys=True))
