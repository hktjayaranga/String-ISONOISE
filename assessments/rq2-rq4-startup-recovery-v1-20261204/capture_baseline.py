"""Read-only production capture; writes only the new preparation directory."""
import sys,json,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.final_grid_v2.common import read,sha
from tools.final_grid_resumable_v1.ledger import replay
root=Path(__file__).resolve().parent
campaign=Path('assessments/rq2-rq4-travel-pause-v1-20261202/release/CONSENT_CAMPAIGN.json').resolve();c=read(campaign)
s=replay(c['ledger_root']);assert sum(v=='VERIFIED' for v in s['statuses'].values())==5604;assert sum(v=='UNATTEMPTED' for v in s['statuses'].values())==2748
(root/'BASELINE_LEDGER.json').write_text(json.dumps(dict(ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'],snapshot_statuses=s['statuses'],remaining_ids=[u['unit_id'] for u in s['bootstrap']['units'] if s['statuses'][u['unit_id']]=='UNATTEMPTED']),sort_keys=True,indent=2)+'\n')
rows=[read(p) for p in sorted((Path(c['resource_autowait_amendment']).parent/'control/events').glob('*.json'))]
roots=[Path(c[k]) for k in ('ledger_root','session_root','output','consumed_root','runtime_bindings_root')]+[Path(c['resource_autowait_amendment']).parent/'control']
seen=set();count=0
with (root/'PRESERVED_FILES.jsonl').open('x') as stream:
 for directory in roots:
  for p in sorted(directory.rglob('*')):
   if not p.is_file() or p.name.endswith('.lock'):continue
   path=str(p.resolve())
   if path in seen:continue
   seen.add(path);stream.write(json.dumps(dict(path=path,sha256=sha(p)),sort_keys=True)+'\n');count+=1
(root/'KERNEL_OOM_EVIDENCE.txt').write_text(subprocess.run(['journalctl','-k','--since','2026-12-04 15:15:00','--until','2026-12-04 15:24:00','--no-pager','-g','oom-kill:|Out of memory: Killed process|Memory cgroup out of memory: Killed process'],capture_output=True,text=True,check=True).stdout)
(root/'BASELINE_CONTROL.json').write_text(json.dumps(dict(sequence=rows[-1]['sequence'],head=rows[-1]['sha256'],historical_startups=[dict(actor_id=aid,begin_sha256=next(r['sha256'] for r in rows if r['kind']=='ACTOR_BEGIN' and r['evidence']['actor_id']==aid),accepted_sha256=next(r['sha256'] for r in rows if r['kind']=='LAUNCH_ACCEPTED' and r['evidence']['actor_id']==aid),failure_sha256s=[r['sha256'] for r in rows if r['kind']=='LAUNCH_TERMINAL' and r['evidence']['actor_id']==aid],ledger_sequence=33995,ledger_head=s['events'][33994]['event_sha256'],log_path=str(Path(c['runtime_bindings_root'])/'terminal-runs'/run/'terminal.log'),log_sha256=sha(Path(c['runtime_bindings_root'])/'terminal-runs'/run/'terminal.log')) for aid,run in [('10282a6121b84ef6ad3020fd48cc3cd4','0a7e37e5e7d842b49add7436331e63d7'),('6217dd1882044c1fb307d25ff6156ed2','c526746f15234b938a4388f07ccb8a91')]]),indent=2)+'\n')
print('preserved files',count,'ledger',s['sequence'],'control',rows[-1]['sequence'])
