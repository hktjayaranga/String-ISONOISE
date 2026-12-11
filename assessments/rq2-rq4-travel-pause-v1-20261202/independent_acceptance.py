"""Independent raw JSON/hash reconstruction. Imports no execution/pause modules."""
import hashlib,json,sys
from pathlib import Path

def read(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def require(ok,message):
    if not ok:raise AssertionError(message)

receipt=read(sys.argv[1]);root=Path(receipt['fixture_root']);cases={};events_checked=0;controls_checked=0
require(receipt['status']=='PASS' and receipt['production_identities_consumed']==0 and receipt['all_learner_fits']==0,'Acceptance was not inert/disposable')
for row in receipt['implementation']:require(sha(row['path'])==row['sha256'],'Accepted implementation changed')
for mode,result in receipt['cases'].items():
    folder=Path(result.get('fixture_root',root/mode));c=read(folder/'travel/CONSENT_CAMPAIGN.json');plan=read(c['resource_autowait_amendment']);parent=read(plan['parent_campaign'])
    require('resource_autowait_amendment' not in parent and 'sampler_recovery_amendment' in parent,'Consolidation requires redundant intermediate consent')
    require(c==dict(parent,resource_autowait_amendment=c['resource_autowait_amendment'],runtime_bindings_root=plan['runtime_bindings_root']),'Scientific campaign projection changed')
    for row in plan['bindings'].values():require(sha(row['path'])==row['sha256'],'Changed consolidated evidence')
    sampler=read(c['sampler_recovery_amendment'])
    for row in sampler['bindings'].values():require(sha(row['path'])==row['sha256'],'Historical sampler/STOP evidence changed')
    require(read(sampler['terminal_path'])['resume_allowed'] is False,'Original prohibited STOP erased')
    bpath=Path(c['ledger_root'])/'LEDGER_BOOTSTRAP.json';states={u['unit_id']:u['status'] for u in read(bpath)['units']};previous=sha(bpath);events=[]
    permitted={'UNATTEMPTED':{'CLAIMED'},'CLAIMED':{'ACTIVE','INTERRUPTED_UNRESOLVED','COMPLETED_UNVERIFIED'},'ACTIVE':{'COMPLETED_UNVERIFIED','INTERRUPTED_UNRESOLVED','FAILED'},'COMPLETED_UNVERIFIED':{'VERIFIED','INTERRUPTED_UNRESOLVED'}}
    for n,path in enumerate(sorted((Path(c['ledger_root'])/'events').glob('*.json')),1):
        e=read(path);raw=dict(e);raw.pop('event_sha256')
        require(e['sequence']==n and e['previous_sha256']==previous and digest(raw)==e['event_sha256'],'Scientific ledger chain invalid')
        uid=e['unit_id']
        if uid:
            require(states[uid]==e['from'] and e['to'] in permitted.get(states[uid],set()),'Illegal consumed identity transition')
            states[uid]=e['to']
        events.append(e);previous=e['event_sha256'];events_checked+=1
    claims=[e for e in events if e['kind']=='UNIT_INTENT'];require(len({e['unit_id'] for e in claims})==len(claims),'Duplicate identity claim')
    require(not any(s=='INTERRUPTED_UNRESOLVED' for s in states.values()),'Graceful pause lost an identity')
    ledger_heads={e['event_sha256']:e['sequence'] for e in events};controls=[];previous=digest(c);pending=None;clearances=[]
    for n,path in enumerate(sorted((Path(plan['control_root'])/'events').glob('*.json')),1):
        r=read(path);raw=dict(r);raw.pop('sha256')
        require(r['sequence']==n and r['previous']==previous and r['campaign_sha256']==digest(c) and digest(raw)==r['sha256'],'Travel journal chain invalid')
        if r['kind']=='PAUSE_REQUEST':
            require(pending is None,'Second unmatched pause request');pending=r
        elif r['kind']=='CLAIM_ADMITTED':
            require(pending is None,'Claim admitted while pause was accepted')
            e=events[r['evidence']['ledger_sequence']-1]
            require(e['kind']=='UNIT_INTENT' and e['event_sha256']==r['evidence']['ledger_event_sha256'],'Claim admission not bound to actual ledger')
        elif r['kind']=='SHUTDOWN_CLEARANCE':
            require(pending and r['evidence']['request_sha256']==pending['sha256'],'Clearance not bound to pending pause')
            a=pending['evidence']['ledger_sequence'];z=r['evidence']['ledger_sequence']
            require(not any(e['kind'] in {'UNIT_INTENT','STAGE_START'} for e in events[a:z]),'Claim/stage start after pause acceptance before clearance')
            require(ledger_heads[r['evidence']['ledger_head']]==z and r['evidence']['eligible_for_ordinary_resume'] and r['evidence']['no_live_actors'],'Unreconciled clearance')
            for terminal in r['evidence']['terminals']:
                require(sha(terminal['path'])==terminal['sha256'] and read(terminal['path'])['resume_allowed'],'Clearance referenced non-resumable terminal')
            clearances.append(r)
        elif r['kind']=='RESUME':
            require(pending and r['evidence']['request_sha256']==pending['sha256'],'Resume without matching pause')
            require(any(x['sha256']==r['evidence']['clearance_sha256'] for x in clearances),'Resume without prior clearance')
            z=ledger_heads[r['evidence']['ledger_head']];a=pending['evidence']['ledger_sequence']
            require(not any(e['kind'] in {'UNIT_INTENT','STAGE_START'} for e in events[a:z]),'Post-pause claim/stage start before resume')
            pending=None
        controls.append(r);previous=r['sha256'];controls_checked+=1
    for i,r in enumerate(controls):
        if r['kind']=='LAUNCH_ACCEPTED':require(controls[i+1]['kind']=='PHASE' and controls[i+1]['evidence']['phase']=='STARTING','Resume lifecycle did not enter STARTING')
    if mode in {'unknown','integrity','deadline','pause-oom'}:
        require(any(e['kind']=='SESSION_TERMINAL' and e['sequence']>plan['ledger_sequence'] and e['evidence']['resume_allowed'] is False for e in events),'Required future STOP absent')
        require(not clearances,'Genuine failure converted into shutdown clearance')
    elif mode!='long':require(clearances,'Graceful workflow lacks durable clearance')
    if mode=='repeated':require(len(clearances)>=3,'Repeated cycles not tested')
    require(plan['remaining_ids']==[u['unit_id'] for u in read(bpath)['units'] if plan['snapshot_statuses'][u['unit_id']]=='UNATTEMPTED'],'Remaining subject order changed')
    for path in Path(c['runtime_bindings_root']).glob('*/RUNTIME_CAMPAIGN.json'):
        runtime=read(path);binding=read(runtime['runtime_binding'])
        require(binding['resource_amendment_sha256']==sha(c['resource_autowait_amendment']) and binding['resource_decision_sha256']==sha(plan['decision_path']),'Runtime lacks consolidated authority')
        require(binding['sampler_recovery_sha256']==sha(c['sampler_recovery_amendment']),'Sampler decision lost')
    for path in Path(c['output']).glob('*/sampler_amendment.json'):require(read(path)['policy']=='TIMED_BACKGROUND_TRACEBACK_DISABLED','Sampler correction lost')
    cases[mode]=dict(status='PASS',claims=[e['unit_id'] for e in claims],clearances=len(clearances),control_events=len(controls),ledger_events=len(events))
Path(sys.argv[2]).write_text(json.dumps(dict(status='PASS',checker='raw JSON/hash reconstruction; no controller/travel imports',cases=cases,scientific_events_checked=events_checked,control_events_checked=controls_checked,production_units_executed=0,learner_fits=0,implementation=receipt['implementation']),sort_keys=True,indent=2)+'\n')
print('Independent acceptance PASS',len(cases),'cases;',events_checked,'scientific events;',controls_checked,'travel events')
