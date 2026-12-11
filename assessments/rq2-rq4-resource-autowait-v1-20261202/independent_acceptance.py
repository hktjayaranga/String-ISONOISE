"""Read raw disposable evidence without importing the amended implementation."""
import hashlib,json,sys
from pathlib import Path

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise AssertionError(message)

root=Path(sys.argv[1]);receipt=read(sys.argv[2]);checked=0;cases={}
require(receipt['status']=='PASS' and receipt['all_learner_fits']==0 and receipt['production_identities_consumed']==0,'Wrong acceptance domain')
for row in receipt['implementation']:require(sha(row['path'])==row['sha256'],'Changed accepted source')
for mode in ['long','startup','timeout','unknown','integrity','deadline','stop']:
    folder=root/mode;c=read(folder/'autowait/CONSENT_CAMPAIGN.json');plan=read(c['resource_autowait_amendment'])
    bootstrap=Path(c['ledger_root'])/'LEDGER_BOOTSTRAP.json';statuses={u['unit_id']:u['status'] for u in read(bootstrap)['units']}
    previous=sha(bootstrap);claims=[];events=[]
    for sequence,path in enumerate(sorted((Path(c['ledger_root'])/'events').glob('*.json')),1):
        e=read(path);raw=dict(e);raw.pop('event_sha256');digest=hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        require(e['sequence']==sequence and e['previous_sha256']==previous and e['event_sha256']==digest,'Invalid raw chain')
        uid=e['unit_id']
        if uid:
            require(e['from']==statuses[uid] and e['to']!='UNATTEMPTED','Illegal consumed-state reset')
            statuses[uid]=e['to']
        if e['kind']=='UNIT_INTENT':claims.append(uid)
        previous=e['event_sha256'];events.append(e);checked+=1
    require(len(claims)==len(set(claims)),'Identity executed twice')
    parent=read(plan['parent_campaign']);sampler=read(parent['sampler_recovery_amendment'])
    for row in sampler['bindings'].values():require(sha(row['path'])==row['sha256'],'Historical STOP/recovery evidence changed')
    require(read(sampler['terminal_path'])['resume_allowed'] is False,'Historical prohibited stop erased')
    require(read(sampler['audit_path'])['policy_class']=='UNKNOWN_WORKER_FAILURE','Historical unknown audit changed')
    if mode in {'long','startup','timeout','stop'}:
        require(all(statuses[u] in {'VERIFIED','FAILED'} for u in statuses),'Expected finite fixture accounting')
    if mode in {'deadline','unknown','integrity'}:
        untouched='routing-fixture-1' if mode=='deadline' else 'routing-fixture-2'
        require(statuses[untouched]=='UNATTEMPTED','Claim beyond prohibited boundary')
        require(any(e['kind']=='SESSION_TERMINAL' and e['sequence']>plan['ledger_sequence'] and e['evidence']['resume_allowed'] is False for e in events),'Missing new STOP latch')
    if mode=='long':
        require(sum(e['evidence'].get('seconds',0) for e in events if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'})>86400,'Cumulative wait not crossed')
        recovered=next(e for e in events if e['kind']=='RESOURCE_RECOVERED')
        claim=next(e for e in events if e['kind']=='UNIT_INTENT' and e['unit_id']=='routing-fixture-1')
        require(recovered['evidence']['wait_seconds']>=1920 and recovered['sequence']<claim['sequence'],'Claim before recovery/short boundary test')
    if mode=='startup':require(any(e['kind']=='RESOURCE_WAIT' and e['evidence'].get('startup_gate') for e in events),'No startup wait')
    if mode=='stop':require(any(e['kind']=='SESSION_TERMINAL' and e['evidence']['status']=='INTERRUPTED' for e in events),'No safe stop')
    runtime_files=list(Path(c['runtime_bindings_root']).glob('*/RUNTIME_CAMPAIGN.json'))
    for path in runtime_files:
        r=read(path);b=read(r['runtime_binding'])
        require(b['resource_amendment_sha256']==sha(c['resource_autowait_amendment']) and b['resource_decision_sha256']==sha(plan['decision_path']),'Unbound resource runtime')
        require(b['sampler_recovery_sha256']==sha(parent['sampler_recovery_amendment']),'Sampler runtime authority lost')
    for path in Path(c['output']).glob('*/sampler_amendment.json'):
        require(read(path)['policy']=='TIMED_BACKGROUND_TRACEBACK_DISABLED','Sampler correction lost')
    cases[mode]=dict(status='PASS',unique_claims=claims,runtime_bindings=len(runtime_files),ledger_events=len(events))
out=dict(status='PASS',checker='raw JSON/hash replay; no amendment/controller imports',checked_events=checked,cases=cases,implementation=receipt['implementation'],production_learner_fits=0,production_identities_consumed=0)
Path(sys.argv[3]).write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print('Independent acceptance PASS',checked,'raw ledger events')
