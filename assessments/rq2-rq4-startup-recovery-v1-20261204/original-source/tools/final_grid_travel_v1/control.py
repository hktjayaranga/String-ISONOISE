"""Campaign-bound append-only travel control; no scientific state transitions."""
from contextlib import contextmanager
from pathlib import Path
import fcntl,os,threading,uuid,time
from tools.final_grid_v2.common import read,sha,digest,require,identity,utc
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.ledger import replay
from . import policy

_local=threading.local()

class TravelPause(KeyboardInterrupt):pass

def plan(c):return read(policy.base(c)[policy.KEY])
def root(c):
    expected=Path(policy.base(c)[policy.KEY]).resolve().parent/'control'
    require(Path(plan(c)['control_root']).resolve()==expected,'Travel control namespace redirected')
    return expected

@contextmanager
def boundary(c):
    directory=root(c);directory.mkdir(parents=True,exist_ok=True)
    key=str(directory.resolve());held=getattr(_local,'held',{})
    if held.get(key):yield;return
    with (directory/'boundary.lock').open('a+') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        held[key]=True;_local.held=held
        try:yield
        finally:held.pop(key,None);fcntl.flock(stream,fcntl.LOCK_UN)

def journal(c):
    rows=[];campaign_digest=digest(policy.base(c));previous=campaign_digest
    for number,path in enumerate(sorted((root(c)/'events').glob('*.json')),1):
        row=read(path);value=dict(row);value.pop('sha256')
        require(row['sequence']==number and row['previous']==previous and row['campaign_sha256']==campaign_digest and digest(value)==row['sha256'],'Travel control chain changed')
        rows.append(row);previous=row['sha256']
    return rows

def append(c,kind,**evidence):
    with boundary(c):
        rows=journal(c);row=dict(sequence=len(rows)+1,previous=rows[-1]['sha256'] if rows else digest(policy.base(c)),campaign_sha256=digest(policy.base(c)),kind=kind,utc=utc(),evidence=evidence)
        row['sha256']=digest(row);create(root(c)/'events'/f'{row["sequence"]:08d}.json',row);return row

def pending(c):
    request=None
    for row in journal(c):
        if row['kind']=='PAUSE_REQUEST':request=row
        elif row['kind']=='RESUME':
            require(request and row['evidence']['request_sha256']==request['sha256'],'Unmatched travel resume')
            request=None
    return request

def check(c):
    if pending(c):raise TravelPause('Graceful pause at safe administrative/unit boundary')

def request(c):
    policy.authority(c)
    with boundary(c):
        existing=pending(c)
        s=replay(c['ledger_root'])
        result=existing or append(c,'PAUSE_REQUEST',nonce=uuid.uuid4().hex,ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'],admitted=[uid for uid,status in s['statuses'].items() if status in {'CLAIMED','ACTIVE','COMPLETED_UNVERIFIED'}])
        rows=journal(c)
        if not any(r['kind']=='ACTOR_BEGIN' for r in rows) and not any(r['kind']=='ADMIN_PAUSE_TERMINAL' and r['evidence']['request_sha256']==result['sha256'] for r in rows):
            append(c,'ADMIN_PAUSE_TERMINAL',actor_id='BEFORE_FIRST_START',request_sha256=result['sha256'],ledger_head=s['chain_sha256'])
        return result

def alive(owner):
    try:
        if identity(owner['pid'])!=owner:return False
        return Path('/proc',str(owner['pid']),'stat').read_text().rsplit(')',1)[1].split()[0]!='Z'
    except (FileNotFoundError,ProcessLookupError):return False

@contextmanager
def actor(c,role,**metadata):
    aid=uuid.uuid4().hex;owner=identity();append(c,'ACTOR_BEGIN',actor_id=aid,owner=owner,role=role,**metadata)
    outcome='COMPLETED'
    try:yield aid
    except TravelPause:
        outcome='PAUSE_BOUNDARY'
        req=pending(c)
        append(c,'ADMIN_PAUSE_TERMINAL',actor_id=aid,request_sha256=req['sha256'] if req else None,ledger_head=replay(c['ledger_root'])['chain_sha256'])
        raise
    except BaseException as exc:
        # Successful delegated CLIs use SystemExit(0).
        if not isinstance(exc,SystemExit) or exc.code not in (0,None):outcome='FAILED'
        raise
    finally:append(c,'ACTOR_END',actor_id=aid,owner=owner,role=role,outcome=outcome)

def phase(c,value,**metadata):
    rows=journal(c)
    if not rows or rows[-1]['kind']!='PHASE' or rows[-1]['evidence'].get('phase')!=value:append(c,'PHASE',phase=value,owner=identity(),**metadata)

def resource_sleep(c,sleep,seconds,clock=time.monotonic,pause_guard=None):
    # Resource sampling remains at 60 seconds; only control requests are checked
    # during sleep. Scientific workers/auditors never call this idle helper.
    end=clock()+seconds
    check_request=pause_guard or (lambda:check(c))
    while clock()<end:
        check_request();part=min(1,max(0,end-clock()));sleep(part)
    check_request()
