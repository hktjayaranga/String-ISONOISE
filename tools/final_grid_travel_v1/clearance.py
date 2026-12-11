"""Fail-closed, independently observed shutdown clearance after all actors exit."""
from contextlib import ExitStack,contextmanager
from pathlib import Path
import fcntl,os,subprocess
from tools.final_grid_v2.common import read,require,sha,utc
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resourcewait_v1.domain import disposable
from tools.final_grid_resumable_v1.ledger import replay
from . import control,policy

@contextmanager
def idle_lock(path):
    with Path(path).open('a+') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:fcntl.flock(stream,fcntl.LOCK_UN)

def service(c,name):
    require(name.startswith('string-isonoise-grid-') and name.endswith('.service'),'Foreign owned service name')
    if disposable(c):
        # Process transport tests do not assert actual systemd/cgroup qualification.
        return dict(name=name,scope='DISPOSABLE_NO_SYSTEMD',inactive=True,empty=True)
    result=subprocess.run(['systemctl','--user','show',name,'--property=ActiveState','--property=SubState','--property=MainPID','--property=ControlGroup'],capture_output=True,text=True,timeout=10)
    if result.returncode==4:return dict(name=name,inactive=True,empty=True,removed=True)
    require(result.returncode==0,'Cannot establish owned service state: '+result.stderr)
    values=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    require(values.get('ActiveState') in {'inactive','failed'} and values.get('MainPID')=='0','Owned service still active: '+name)
    cg=values.get('ControlGroup')
    if cg:
        path=Path('/sys/fs/cgroup')/cg.lstrip('/');require(path.resolve().is_relative_to(Path('/sys/fs/cgroup')),'Invalid owned cgroup')
        if path.exists():require('populated 0' in (path/'cgroup.events').read_text(),'Owned cgroup remains populated')
    return dict(name=name,inactive=True,empty=True,properties=values)

def evidence(c,ignore_actor=None):
    rows=control.journal(c);begins={r['evidence']['actor_id']:r for r in rows if r['kind']=='ACTOR_BEGIN'}
    ends={r['evidence']['actor_id']:r for r in rows if r['kind']=='ACTOR_END'}
    from .startup_recovery import accepted_actors,accepted_failures
    reconciled=accepted_actors(c,rows)
    recovered_failures=accepted_failures(c,rows)
    for aid,r in begins.items():
        if aid==ignore_actor:continue
        require(not control.alive(r['evidence']['owner']),'Campaign-owned '+r['evidence']['role']+' remains alive')
        # Killed workers may lack ACTOR_END; independently audited completion
        # and cleanup below are authoritative for that scientific process only.
        if r['evidence']['role'] not in {'worker','verify'}:
            require(aid in ends or aid in reconciled,'Unreconciled administrative actor')
    services=[service(c,r['evidence']['name']) for r in rows if r['kind']=='SERVICE']
    # Catch processes still importing the entry point before ACTOR_BEGIN.
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit() or int(proc.name)==os.getpid():continue
        try:
            if proc.stat().st_uid!=os.getuid():continue
            argv=(proc/'cmdline').read_bytes().split(b'\0');module=b'tools.final_grid_travel_v1.entry'
            if module not in argv:continue
            i=argv.index(module);role=argv[i+1:i+2]
            if role and role[0] in {b'worker',b'verify',b'bind',b'qualify',b'qualify-fixture',b'recovery-qualify',b'launch',b'cli'}:
                if ignore_actor and any(control.alive(b['evidence']['owner']) and b['evidence']['owner']['pid']==int(proc.name) and b['evidence']['actor_id']==ignore_actor for b in begins.values()):continue
                require(False,'Live travel execution entry remains: '+proc.name)
        except (FileNotFoundError,ProcessLookupError):pass
    from tools.final_grid_resumable_v1 import safety
    safety.idle(c);safety.prior_sessions(c)
    s=replay(c['ledger_root'])
    require(not any(v in {'CLAIMED','ACTIVE','COMPLETED_UNVERIFIED'} for v in s['statuses'].values()),'An identity still requires reconciliation')
    req=control.pending(c)
    require(req is not None,'No persistent pause request')
    require(not any(e['kind']=='UNIT_INTENT' for e in s['events'][req['evidence']['ledger_sequence']:]),'A claim occurred after accepted pause boundary')
    for uid in req['evidence']['admitted']:
        require(s['statuses'][uid] in {'VERIFIED','FAILED'},'Pause did not independently finish admitted identity')
        transitions=[e for e in s['events'] if e.get('unit_id')==uid and e.get('to') in {'VERIFIED','FAILED'}]
        require(transitions and transitions[-1]['evidence'].get('status') in {'PASS','PASS_CONTINUE'},'Admitted outcome not independently accepted')
        sid=transitions[-1]['session_id'];folder=Path(c['session_root'])/sid;admin=folder/'units'/uid
        proof=read(admin/'audit.json');completion=Path(c['output'])/uid/'completion.json'
        require(proof['completion_sha256']==sha(completion),'Unbound current unit audit')
        require(read(admin/'audit_process.json')['cleanup_confirmed'] and read(admin/'audit_process.json')['reap_confirmed'],'Auditor cleanup unresolved')
        execution=read(completion)['execution'];require(execution['cleanup_confirmed'] and execution['reap_confirmed'],'Worker cleanup unresolved')
        require(read(admin/'disposition.json')['audit_sha256']==sha(admin/'audit.json'),'Disposition not bound')
    current_sessions=set()
    for r in begins.values():
        if r['evidence'].get('session_id'):current_sessions.add(r['evidence']['session_id'])
    terminals=[]
    for sid in current_sessions:
        folder=Path(c['session_root'])/sid
        if not (folder/'SESSION.json').exists():continue
        terminal=folder/'TERMINAL.json';recon=folder/'FINAL_RECONCILIATION.json'
        require(terminal.exists() and recon.exists(),'Session terminal/reconciliation incomplete')
        require(read(terminal)['resume_allowed'] is True,'Session is not resumable')
        require(read(recon)==read(terminal)['ledger'],'Session reconciliation/terminal differs')
        terminals.append(dict(path=str(terminal),sha256=sha(terminal),reconciliation_sha256=sha(recon)))
        startup=read(folder/'startup_resources.json');cg=startup.get('root')
        if cg:
            path=Path(cg);require(path.resolve().is_relative_to(Path('/sys/fs/cgroup')),'Invalid study cgroup')
            if path.exists():require('populated 0' in (path/'cgroup.events').read_text(),'Study execution cgroup remains populated')
    # Pending startup pauses require a durable administrative terminal even
    # where no scientific SESSION was ever created.
    require(terminals or any(r['kind']=='ADMIN_PAUSE_TERMINAL' and r['evidence']['request_sha256']==req['sha256'] for r in rows),'No durable pause/session terminal')
    for r in rows:
        if r['kind']=='LAUNCH_TERMINAL':require(r['evidence']['outcome']!='FAILED' or r['sha256'] in recovered_failures,'Startup failed rather than paused')
    next_uid=next((u['unit_id'] for u in s['bootstrap']['units'] if s['statuses'][u['unit_id']]=='UNATTEMPTED'),None)
    from tools.final_grid_resumable_v1.controller import stage_of
    safety.reserve(c,4700,stage_of(c,next_uid) if next_uid else None)
    return dict(request_sha256=req['sha256'],ledger_head=s['chain_sha256'],ledger_sequence=s['sequence'],terminals=terminals,services=services,actor_count=len(begins),no_live_actors=True,no_post_pause_claim=True,eligible_for_ordinary_resume=True)

def prove(c,ignore_actor=None,write=True):
    from tools.final_grid_resumable_v1.authorization import validate_consent
    validate_consent(c)
    with control.boundary(c),ExitStack() as stack:
        if not ignore_actor:stack.enter_context(idle_lock(Path(c['ledger_root'])/'.launch.lock'))
        stack.enter_context(idle_lock(c['study_lock']));stack.enter_context(idle_lock(Path(c['ledger_root'])/'.ledger.lock'))
        value=evidence(c,ignore_actor)
        if write:
            # This journal receipt is the durable certificate; rechecked live
            # on every confirm/status/resume, never trusted by itself.
            row=control.append(c,'SHUTDOWN_CLEARANCE',**value)
            value['clearance_sha256']=row['sha256']
        return dict(state='PAUSED',safe_to_shutdown=True,**value)
