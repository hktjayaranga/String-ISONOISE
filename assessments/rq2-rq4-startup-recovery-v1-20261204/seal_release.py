"""Prepare the corrected existing entry points; never attest or launch production."""
import sys,json,difflib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.final_grid_v2.common import read,sha,digest,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.ledger import replay
from tools.final_grid_travel_v1 import policy,control,startup_recovery as recovery
from tools.final_grid_travel_v1.startup_recovery_check import classify
root=Path(__file__).resolve().parent;out=root/'release-final';out.mkdir(exist_ok=False);campaign=root.parent/'rq2-rq4-travel-pause-v1-20261202/release/CONSENT_CAMPAIGN.json';c=read(campaign);parent=read(c[policy.KEY]);state=replay(c['ledger_root']);baseline=read(root/'BASELINE_LEDGER.json')
require(state['sequence']==baseline['ledger_sequence'] and state['chain_sha256']==baseline['ledger_head'] and state['statuses']==baseline['snapshot_statuses'],'Production changed during preparation')
rows=control.journal(c);oldcontrol=read(root/'BASELINE_CONTROL.json');require(rows[-1]['sequence']==oldcontrol['sequence'] and rows[-1]['sha256']==oldcontrol['head'],'Control history changed during preparation')
implementation=policy.source_inventory();acceptance=max((p for p in root.glob('FOCUSED_ACCEPTANCE*.json') if read(p)['implementation']==implementation),key=lambda p:p.stat().st_mtime_ns)
a=read(acceptance);require(a['status']=='PASS' and len(a['integration']['rejection_checks'])==6,'Focused acceptance incomplete')
host=read(root/'INDEPENDENT_HOST_DIAGNOSIS.json');require(host['status']=='PASS' and host['history_intact'] and host['no_live_processes'] and host['no_scientific_claim'],'Independent host diagnosis failed')
ends={r['evidence']['actor_id'] for r in rows if r['kind']=='ACTOR_END'};failures=[r for r in rows if r['kind']=='LAUNCH_TERMINAL' and r['evidence']['outcome']=='FAILED'];actors=[r for r in rows if r['kind']=='ACTOR_BEGIN' and r['evidence']['role'] not in {'worker','verify'} and r['evidence']['actor_id'] not in ends]
f,aids=classify(rows,failures,actors,oldcontrol,state);require(f==host['failure_sha256s'] and aids==host['actor_ids'],'Final corrected classification differs')
create(out/'FINAL_CLASSIFICATION.json',dict(status='PASS',implementation=implementation,failure_sha256s=f,actor_ids=aids,no_production_writes=True))
original=read(root/'ORIGINAL_SOURCE.json');require([dict(path=r['path'],sha256=r['sha256']) for r in original]==parent['implementation'],'Original release seal does not match archived source')
for r in original:require(sha(r['copy'])==r['sha256'],'Archived original source differs')
patch=[];originals={r['path']:r for r in original}
for r in implementation:
 p=Path(r['path']);old=Path(originals[r['path']]['copy']).read_text().splitlines(True) if r['path'] in originals else []
 patch.extend(difflib.unified_diff(old,p.read_text().splitlines(True),fromfile=r['path']+' (original)',tofile=r['path']+' (corrected)'))
(out/'CORRECTION.patch').write_text(''.join(patch))
request=out/'RECOVERY_REQUEST.txt';request.write_text('Retain the same campaign, control journal, ledger, launcher, supervisor, qualifier and scientific workers.\nRecover only the exact investigated historical administrative startups and future positively evidenced global OOM failures during idle startup binding, after independent no-claim, process/cgroup absence, history, STOP, deadline and fresh qualification checks.\nAppend separate recovery receipts; do not create missing ACTOR_END records, rewrite outcomes, retry identities, extend deadlines or loosen resource/failure policies.\nA separate researcher decision is required before the corrected existing launcher can proceed. No decision or production launch occurs during preparation.\n')
paths=dict(acceptance=str(acceptance),preservation=str(root/'PRESERVED_FILES.jsonl'),diagnosis=str(root/'INDEPENDENT_HOST_DIAGNOSIS.json'),original_inventory=str(root/'ORIGINAL_SOURCE.json'),baseline_control=str(root/'BASELINE_CONTROL.json'),baseline_ledger=str(root/'BASELINE_LEDGER.json'),kernel=str(root/'KERNEL_OOM_EVIDENCE.txt'),validation=str(root/'validate_correction.py'),final_classification=str(out/'FINAL_CLASSIFICATION.json'),patch=str(out/'CORRECTION.patch'),request=str(request))
for i,r in enumerate(original):paths['original_source_'+str(i)]=r['copy']
p=dict(model=recovery.MODEL,campaign_path=str(campaign),campaign_sha256=digest(c),parent_amendment_sha256=sha(c[policy.KEY]),original_implementation=parent['implementation'],implementation=implementation,historical_startups=oldcontrol['historical_startups'],eligible_future_profile='GLOBAL_OOM_DURING_IDLE_STARTUP_BIND',**baseline,bindings={k:dict(path=v,sha256=sha(v)) for k,v in paths.items()})
create(out/'RECOVERY_AMENDMENT.json',p)
policy.inspect(c)
wording=recovery.wording(c,'H.K.T.Jayaranga');(out/'RESEARCHER_WORDING.txt').write_text(wording)
require(not (out/'RESEARCHER_RECOVERY_DECISION.json').exists(),'Production correction was authorized during preparation')
create(out/'PREPARATION_RECEIPT.json',dict(status='PASS',acceptance=str(acceptance),amendment_sha256=sha(out/'RECOVERY_AMENDMENT.json'),verified=5604,unattempted=2748,failed=194,production_identities_consumed=0,production_learner_fits=0,production_authorization_recorded=False,production_launched=False,ledger_sequence=state['sequence'],ledger_head=state['chain_sha256'],control_sequence=rows[-1]['sequence'],control_head=rows[-1]['sha256']))
print('Prepared',out/'RECOVERY_AMENDMENT.json');print(wording)
