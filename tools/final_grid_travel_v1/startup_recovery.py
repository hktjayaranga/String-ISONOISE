"""Append-only adjudication of idle startup OOMs; no scientific recovery route."""
from contextlib import ExitStack
from pathlib import Path
import os,subprocess,sys
import uuid
from tools.final_grid_v2.common import ROOT,read,sha,digest,require,utc,identity,SafetyError
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resourcewait_v1.domain import disposable

MODEL='idle-startup-oom-recovery-v1'
RELEASE=ROOT/'assessments/rq2-rq4-startup-recovery-v1-20261204/release-final'

def release(c):
    return Path(c['fixture_root'])/'startup-recovery' if disposable(c) else RELEASE

def plan(c):return read(release(c)/'RECOVERY_AMENDMENT.json')

def inspect_release(c,parent):
    from . import policy
    p=plan(c)
    require(p['model']==MODEL and p['campaign_sha256']==digest(policy.base(c)),'Recovery campaign/model differs')
    require(p['parent_amendment_sha256']==sha(policy.base(c)[policy.KEY]),'Recovery parent differs')
    require(p['original_implementation']==parent['implementation'],'Recovery changed the original implementation seal')
    require(p['implementation']==policy.source_inventory(),'Recovery executable source changed')
    # The large preservation inventory is verified by the independent checker
    # whenever recovery consumes it, rather than adding a bulk scan to each
    # ordinary worker authorization. Its expected hash remains sealed here.
    for key,row in p['bindings'].items():
        if key!='preservation':require(sha(row['path'])==row['sha256'],'Recovery evidence changed: '+row['path'])
    a=read(p['bindings']['acceptance']['path'])
    require(a['status']=='PASS' and a['implementation']==p['implementation'] and a['production_identities_consumed']==0 and a['production_learner_fits']==0,'Recovery correction not independently accepted')
    return p

def preserve_scope(c,s):
    p=plan(c);n=p['ledger_sequence']
    require(n<=s['sequence'] and s['events'][n-1]['event_sha256']==p['ledger_head'],'Recovery ledger prefix changed')
    ids=[u['unit_id'] for u in s['bootstrap']['units'] if p['snapshot_statuses'][u['unit_id']]=='UNATTEMPTED']
    require(ids==p['remaining_ids'],'Recovery remaining population/order differs')
    for uid,status in p['snapshot_statuses'].items():
        if status!='UNATTEMPTED':require(s['statuses'][uid]==status,'Recovery altered a historical consumed identity')
    allowed=set(ids)
    for e in s['events'][n:]:require(e.get('unit_id') is None or e['unit_id'] in allowed,'Recovery escaped remaining scope')

def wording(c,researcher):
    p=plan(c)
    return (f'I approve idle-startup OOM recovery amendment {sha(release(c)/"RECOVERY_AMENDMENT.json")}, '
        f'bound to campaign {p["campaign_sha256"]} and ledger head {p["ledger_head"]}. '
        f'I authorize continuation of exactly {len(p["remaining_ids"])} unattempted identities in their existing order. '
        'I authorize append-only adjudication of the specifically investigated historical failed startup and unmatched startup actor, '
        'and equivalent future positively evidenced global OOM failures during idle startup binding only. '
        'Every recovery must independently establish no scientific claim or identity consumption, process and cgroup absence, '
        'intact historical evidence, absence of prohibited scientific or integrity STOP, unchanged deadlines, and fresh successful host qualification. '
        'An unmatched future actor without positively evidenced eligible failure is not automatically recoverable. '
        'All original unsuccessful outcomes and verification evidence remain preserved. Scientific algorithms, datasets, seeds, metrics, '
        '900-second timeout, RAM thresholds, automatic resource waiting, graceful pause, shutdown confirmation, independent verification, '
        'absolute deadlines, no-retry policy and genuine scientific/integrity STOP protections remain unchanged. '
        'This decision authorizes the corrected existing execution paths; it does not itself launch production.\n'
        f'Researcher: {researcher}\n')

def authority(c):
    from . import policy
    p=inspect_release(c,read(policy.base(c)[policy.KEY]));r=read(release(c)/'RESEARCHER_RECOVERY_DECISION.json')
    require(r['model']==MODEL and r['status']=='DECISION_RECORDED_NOT_A_LAUNCH' and r['amendment_sha256']==sha(release(c)/'RECOVERY_AMENDMENT.json'),'Recovery authorization absent or changed')
    expected='Synthetic Fixture Researcher' if disposable(c) else read(policy.base(c)['researcher_consent'])['researcher']
    require(r['researcher']==expected and sha(r['evidence_path'])==r['evidence_sha256'] and Path(r['evidence_path']).read_text()==wording(c,expected),'Exact recovery researcher attestation absent')
    return p

def record(c,evidence,researcher):
    from . import policy
    inspect_release(c,read(policy.base(c)[policy.KEY]))
    expected='Synthetic Fixture Researcher' if disposable(c) else read(policy.base(c)['researcher_consent'])['researcher']
    require(researcher==expected and Path(evidence).read_text()==wording(c,researcher),'Exact recovery wording/researcher required')
    create(release(c)/'RESEARCHER_RECOVERY_DECISION.json',dict(model=MODEL,status='DECISION_RECORDED_NOT_A_LAUNCH',researcher=researcher,utc=utc(),amendment_sha256=sha(release(c)/'RECOVERY_AMENDMENT.json'),evidence_path=str(Path(evidence).resolve()),evidence_sha256=sha(evidence)))

def accepted(c,rows):
    failures=set();actors=set()
    for row in rows:
        if row['kind']!='STARTUP_RECOVERY':continue
        e=row['evidence'];path=Path(e['proof_path'])
        require(path.resolve().is_relative_to((release(c)/'proofs').resolve()) and sha(path)==e['proof_sha256'],'Startup recovery proof changed')
        r=read(path)
        require(r['status']=='PASS' and r['model']==MODEL and r['amendment_sha256']==sha(release(c)/'RECOVERY_AMENDMENT.json') and r['no_scientific_claim'] and r['no_live_processes'] and r['history_intact'] and r['fresh_qualification'],'Unaccepted startup recovery proof')
        require(r['failure_sha256s']==e['failure_sha256s'] and r['actor_ids']==e['actor_ids'],'Recovery journal/report differs')
        require(sha(r['qualification_path'])==r['qualification_sha256'],'Recovery qualification changed')
        for test in read(r['qualification_path'])['tests']:
            require(sha(test['receipt_path'])==test['receipt_sha256'],'Recovery qualification evidence changed')
        # The proof is anchored to an immutable prefix, never a mutable status.
        from tools.final_grid_resumable_v1.ledger import replay
        s=replay(c['ledger_root']);n=r['ledger_sequence']
        require(s['events'][n-1]['event_sha256']==r['ledger_head'],'Recovered ledger prefix changed')
        failures.update(e['failure_sha256s']);actors.update(e['actor_ids'])
    return failures,actors

def accepted_failures(c,rows):return accepted(c,rows)[0]
def accepted_actors(c,rows):return accepted(c,rows)[1]

def require_clear(c):
    """Also protect direct inherited resume; reconciliation stays in launcher."""
    from . import control
    rows=control.journal(c);failures,actors=pending(c,rows)
    require(not failures,'Unrecovered administrative startup failure; use the existing launcher')
    for r in actors:
        if r['evidence']['role'] in {'launch','bind','qualify','qualify-fixture','recovery-qualify'}:
            require(control.alive(r['evidence']['owner']),'Unreconciled administrative startup actor; use the existing launcher')

def pending(c,rows,ignore_actor=None):
    f,a=accepted(c,rows)
    ends={r['evidence']['actor_id'] for r in rows if r['kind']=='ACTOR_END'}
    failures=[r for r in rows if r['kind']=='LAUNCH_TERMINAL' and r['evidence']['outcome']=='FAILED' and r['sha256'] not in f]
    actors=[r for r in rows if r['kind']=='ACTOR_BEGIN' and r['evidence']['role'] not in {'worker','verify'} and r['evidence']['actor_id'] not in ends|a|{ignore_actor}]
    return failures,actors

def record_wait_failure(c,exc,kwargs):
    """Positive, typed evidence at the original failure site, never a whitelist."""
    if type(exc) is not SafetyError or str(exc)!='Global/unattributed OOM activity':return
    from . import control
    from tools.final_grid_resumable_v1.ledger import replay
    rows=control.journal(c);owner=identity()
    begins=[r for r in rows if r['kind']=='ACTOR_BEGIN' and r['evidence']['owner']==owner and r['evidence']['role']=='bind']
    if not begins:return
    before=kwargs['reference'];after=kwargs['sample']()
    if before['boot_id']!=after['boot_id'] or after['global_oom_kill']<=before['global_oom_kill']:return
    s=replay(c['ledger_root'])
    control.append(c,'STARTUP_RESOURCE_FAILURE',actor_id=begins[-1]['evidence']['actor_id'],owner=owner,profile='GLOBAL_OOM_DURING_IDLE_STARTUP_BIND',reference=before,observed=after,ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'],error_type='SafetyError',error=str(exc))

def reconcile(c,ignore_actor):
    from . import control,policy
    from .startup_recovery_check import prove
    rows=control.journal(c);failures,actors=pending(c,rows,ignore_actor)
    if not failures and not actors:return
    authority(c)
    from .clearance import idle_lock
    # Outer existing launcher owns .launch.lock. Reuse the same study/ledger
    # locks and control boundary as shutdown clearance; never run a learner.
    with control.boundary(c),ExitStack() as stack:
        stack.enter_context(idle_lock(c['study_lock']))
        stack.enter_context(idle_lock(Path(c['ledger_root'])/'.ledger.lock'))
        prove(c,plan(c),rows,failures,actors,ignore_actor,qualification=None,history=True)
    out=release(c)/'proofs'/uuid.uuid4().hex
    out.mkdir(parents=True,exist_ok=False)
    # Exactly the inherited host qualifier, with pause preemption deferred only
    # for this administrative proof. No runtime or execution service is made.
    qualified=subprocess.run([sys.executable,'-B','-m','tools.final_grid_travel_v1.entry','recovery-qualify',plan(c)['campaign_path'],str(out/'qualification')],cwd=ROOT,capture_output=True,text=True,timeout=120)
    require(qualified.returncode==0,'Fresh startup recovery qualification failed: '+qualified.stderr)
    qualification=out/'qualification/qualification.json'
    with control.boundary(c),ExitStack() as stack:
        stack.enter_context(idle_lock(c['study_lock']))
        stack.enter_context(idle_lock(Path(c['ledger_root'])/'.ledger.lock'))
        rows=control.journal(c);failures,actors=pending(c,rows,ignore_actor)
        result=prove(c,plan(c),rows,failures,actors,ignore_actor,qualification=qualification,history=True)
        result.update(model=MODEL,amendment_sha256=sha(release(c)/'RECOVERY_AMENDMENT.json'))
        create(out/'proof.json',result)
        control.append(c,'STARTUP_RECOVERY',proof_path=str(out/'proof.json'),proof_sha256=sha(out/'proof.json'),failure_sha256s=result['failure_sha256s'],actor_ids=result['actor_ids'])

def bind_runtime():
    from tools.final_grid_resumable_v1 import runtime_binding,authorization,controller
    original=runtime_binding.create
    def create_binding(path,value):
        if value.get('schema')=='resumable-runtime-binding-v1':
            c=read(Path(path).parent/'RUNTIME_CAMPAIGN.json');authority(c)
            value=dict(value,startup_recovery_amendment_sha256=sha(release(c)/'RECOVERY_AMENDMENT.json'),startup_recovery_decision_sha256=sha(release(c)/'RESEARCHER_RECOVERY_DECISION.json'))
        return original(path,value)
    runtime_binding.create=create_binding
    previous=authorization.validate_runtime
    def runtime(c):
        authority(c);b=read(c['runtime_binding'])
        require(b.get('startup_recovery_amendment_sha256')==sha(release(c)/'RECOVERY_AMENDMENT.json') and b.get('startup_recovery_decision_sha256')==sha(release(c)/'RESEARCHER_RECOVERY_DECISION.json'),'Runtime lacks startup recovery authority')
        return previous(c)
    authorization.validate_runtime=controller.validate_runtime=runtime
