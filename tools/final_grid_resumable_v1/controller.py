"""Persistent ledger with immutable operational sessions, using the sealed supervisor."""
import signal, sys, time
from pathlib import Path
from tools.final_grid_v2.common import SafetyError, read, sha, digest, require, utc, identity, artifact_list
from tools.final_grid_v2.evidence_store import create, study_lock
from tools.final_grid_v2.resources import compare_health
from tools.final_grid_resourcewait_v1.transport import snapshot, supervise, make_study
from tools.final_grid_resourcewait_v1.resource_wait import wait_ready, check_running_boundary, VirtualBoundary
from tools.final_grid_resourcewait_v1.domain import disposable, scope
from .authorization import validate_runtime, execution_gate
from .ledger import locked, replay, transition, next_unattempted, summary
from .safety import idle, reserve, prior_sessions, boot
from .recovery import classify
from .dispatch import perform


def settings(c,u):
    key=u['family'],u['subject_id']
    s={(r['benchmark_family'],r['subject_identifier']):r for r in read(c['cohort'])['subjects']}[key]
    p={(r['family'],r['subject_id']):r for r in read(c['production_dataset'])['subjects']}[key]
    return dict(scope=scope(c),campaign=c,subject=s,**{k:p[k] for k in ('receipt','evidence','validation','build')},seed=u['seed'],rate=u['rate'],unit_id=u['unit_id'],output=str(Path(c['output'])/u['unit_id']),unit_timeout=900,algorithm_sha256=c['algorithm_sha256'],environment_sha256=c['environment_sha256'])


def _bytes(c):
    # Count all new population outputs and permanent administrative evidence
    # across sessions, never reset the 10 GiB allowance on resume.
    roots=[Path(c['ledger_root']),Path(c['session_root']),Path(c['runtime_bindings_root']),Path(c['output']),Path(c['consumed_root'])]
    return sum(p.stat().st_size for root in roots for p in ([root] if root.is_file() else root.rglob('*')) if p.is_file())


def stage_of(c,uid):
    return next(i for i,s in enumerate(read(c['stage_manifest'])['stages'],1) if uid in s['unit_ids'])


def audit(c,study,controls,session,u,recovery=False,failure=False):
    uid=u['unit_id'];admin=session/'units'/uid;admin.mkdir(parents=True,exist_ok=True)
    folder=Path(c['output'])/uid
    reserve(c,controls['verifier_seconds']+controls['cleanup_seconds']+controls['final_reconciliation_seconds'],stage_of(c,uid))
    command=[sys.executable,'-m','tools.final_grid_resumable_v1.verification',str(folder),str(admin/'audit.json')]
    if recovery:command+=['--recovery-campaign',str(Path(c['runtime_binding']).parent/'RUNTIME_CAMPAIGN.json')]
    if failure:command+=['--failure']
    receipt=supervise(c,command,admin/'audit.log',controls['verifier_seconds'],group=study.unit('audit-'+uid),controls=controls,handshake=admin/'audit_owner.json',new_bytes_before=_bytes(c),extra_output_roots=(folder,))
    create(admin/'audit_process.json',receipt)
    require(receipt['status']=='COMPLETED' and receipt['cleanup_confirmed'] and receipt['reap_confirmed'] and (admin/'audit.json').exists(),'Independent audit process failed: '+(admin/'audit.log').read_text()[-1600:])
    proof=read(admin/'audit.json');require(proof['unit_id']==uid and proof['completion_sha256']==sha(folder/'completion.json'),'Unbound independent audit')
    require(proof['status'] in {'PASS','PASS_CONTINUE','STOP'},'Invalid independent audit outcome')
    create(admin/'disposition.json',dict(unit_id=uid,status='VERIFIED_SUCCESS' if proof['status']=='PASS' else 'VERIFIED_ELIGIBLE_FAILURE' if proof['status']=='PASS_CONTINUE' else 'STOP',completion_sha256=proof['completion_sha256'],audit_sha256=sha(admin/'audit.json')))
    return proof,receipt


def recover(c,study,controls,session,event):
    grid={u['unit_id']:u for u in read(c['unit_manifest'])['units']}
    for uid,status in replay(c['ledger_root'])['statuses'].items():
        if status not in {'CLAIMED','ACTIVE','COMPLETED_UNVERIFIED'}:continue
        info=classify(c,grid[uid]);reserve(c,controls['verifier_seconds']+controls['cleanup_seconds'],stage_of(c,uid))
        completion_path=Path(c['output'])/uid/'completion.json'
        if completion_path.exists() and read(completion_path)['status'] not in {'COMPLETED','INTERRUPTED'}:
            proof,_=audit(c,study,controls,session,grid[uid],recovery=True,failure=True)
            event('RECOVERY_FAILURE_AUDIT',uid,'FAILED',proof)
            require(proof['status']=='PASS_CONTINUE','Saved failure requires prohibited study stop')
            continue
        if info['status']=='COMPLETED_UNVERIFIED':
            if status!='COMPLETED_UNVERIFIED':event('RECOVERY_COMPLETION_OBSERVED',uid,'COMPLETED_UNVERIFIED',info)
            proof,_=audit(c,study,controls,session,grid[uid],recovery=True)
            require(proof['status']=='PASS','Recovery audit rejected')
            event('RECOVERED_INDEPENDENT_VERIFICATION',uid,'VERIFIED',proof)
        else:
            # No learner retry: preserve incomplete output and consume identity.
            event('INTERRUPTION_RECONCILIATION',uid,'INTERRUPTED_UNRESOLVED',info)


def run(path):
    c=read(path);controls=read(c['execution_controls']);validate_runtime(c)
    with study_lock(c['study_lock']),locked(Path(c['ledger_root'])):
        execution_gate(c);idle(c);prior_sessions(c)
        session=Path(c['epoch_root']);session.mkdir(parents=True,exist_ok=False)
        create(session/'SESSION.json',dict(session_id=c['session_id'],utc=utc(),controller=identity(),boot_id=boot(c),runtime_campaign_sha256=sha(path)))
        study=make_study(c,controls);create(session/'startup_resources.json',study.snapshot())
        def event(kind,uid=None,to=None,evidence=None,**payload):
            return transition(c['ledger_root'],unit_id=uid,to=to,session_id=c['session_id'],kind=kind,evidence=evidence if evidence is not None else payload)
        status='STUDY_STOP';allowed=False;error=None
        try:
            event('SESSION_START',host=snapshot(c))
            recover(c,study,controls,session,event)
            events=replay(c['ledger_root'])['events']
            wait_state=dict(wait_seconds=sum(e['evidence'].get('seconds',0) for e in events if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'}))
            reference=snapshot(c);grid={u['unit_id']:u for u in read(c['remaining_manifest'])['units']}
            while (row:=next_unattempted(c['ledger_root'])):
                uid=row['unit_id'];u=grid[uid];stage=stage_of(c,uid)
                if not any(e['kind']=='STAGE_START' and e['evidence']['stage']==stage for e in replay(c['ledger_root'])['events']):event('STAGE_START',stage=stage)
                required=controls['whole_unit_seconds']+controls['verifier_seconds']+2*controls['cleanup_seconds']+controls['administrative_seconds']
                def reservation(extra=0):
                    reserve(c,required+controls['final_reconciliation_seconds']+extra,stage)
                    waited=sum(e['evidence'].get('seconds',0) for e in replay(c['ledger_root'])['events'] if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'} and e['evidence'].get('unit_id')==uid)
                    if extra and waited+extra>read(c['resource_wait_policy'])['per_boundary_seconds']:
                        raise SafetyError('Approved resource waiting allowance exhausted')
                sample=lambda:snapshot(c);kwargs={}
                if disposable(c) and uid in c.get('fixture_wait_scenarios',{}):
                    virtual=VirtualBoundary(c['fixture_wait_scenarios'][uid]);sample=virtual.sample;kwargs=dict(clock=virtual.clock,sleep=virtual.sleep)
                before_wait=wait_state['wait_seconds']
                try:
                    reference=wait_ready(sample=sample,authorize=lambda:validate_runtime(c),reserve=reservation,idle=lambda:idle(c,study),event=lambda k,**v:event(k,**v),controls=controls,policy=read(c['resource_wait_policy']),state=wait_state,unit_id=uid,reference=reference,**kwargs)
                except SafetyError as exc:
                    if str(exc)=='Approved resource waiting allowance exhausted':status='RESOURCE_WAIT_EXPIRED';allowed=True
                    raise
                finally:
                    # Reserved sleep seconds survive a crash conservatively;
                    # persist any observed oversleep so reboot cannot erase it.
                    recorded=sum(e['evidence'].get('seconds',0) for e in replay(c['ledger_root'])['events'] if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'})
                    if wait_state['wait_seconds']>recorded:
                        event('RESOURCE_WAIT_ELAPSED_ADJUSTMENT',unit_id=uid,seconds=wait_state['wait_seconds']-recorded)
                reservation();idle(c,study)
                require(_bytes(c)<controls['max_new_output_bytes'],'Cumulative output allowance exhausted')
                require(replay(c['ledger_root'])['statuses'][uid]=='UNATTEMPTED','Consumed ledger identity: no retry')
                require(not (Path(c['output'])/uid).exists() and not (Path(c['consumed_root'])/(uid+'.json')).exists(),'Consumed marker/output before intent')
                s=settings(c,u);admin=session/'units'/uid
                intent=dict(unit_id=uid,epoch_root=c['epoch_root'],session_id=c['session_id'],settings_sha256=digest(s),campaign_sha256=sha(path),utc=utc())
                event('UNIT_INTENT',uid,'CLAIMED',dict(settings_sha256=digest(s)))
                create(Path(c['consumed_root'])/(uid+'.json'),intent);create(admin/'intent.json',intent)
                event('WORKER_DISPATCH',uid,'ACTIVE')
                completion=perform(s,study=study,controls=controls,new_bytes_before=_bytes(c))
                create(admin/'observed.json',dict(unit_id=uid,status=completion['status'],completion_sha256=sha(Path(c['output'])/uid/'completion.json')))
                if completion['status']=='COMPLETED':
                    event('WORKER_TERMINAL',uid,'COMPLETED_UNVERIFIED',dict(completion_sha256=sha(Path(c['output'])/uid/'completion.json')))
                    # Explicit inert fixture control, confined by disposable().
                    if disposable(c) and c.get('fixture_pause_file') and Path(c['fixture_pause_file']).read_text().strip()==uid:
                        create(admin/'PAUSED_BEFORE_AUDIT.json',dict(fixture_only=True))
                        while Path(c['fixture_pause_file']).read_text().strip()==uid:time.sleep(.02)
                    proof,process=audit(c,study,controls,session,u)
                    require(proof['status']=='PASS','Successful output failed independent verification')
                    event('INDEPENDENT_VERIFICATION',uid,'VERIFIED',proof)
                else:
                    proof,process=audit(c,study,controls,session,u,failure=True)
                    interrupted=completion['status']=='INTERRUPTED' and completion['execution']['cleanup_confirmed'] and completion['execution']['reap_confirmed']
                    event('WORKER_TERMINAL',uid,'INTERRUPTED_UNRESOLVED' if interrupted else 'FAILED',proof)
                    if interrupted:status='INTERRUPTED';allowed=True;break
                    require(proof['status']=='PASS_CONTINUE','Independent failure audit requires study stop')
                # The unchanged supervisor already attributes local OOM events.
                # Use its post-audit baseline, preserving no-unattributed-OOM checks.
                current=process.get('host_after') or snapshot(c)
                check_running_boundary(current,controls,lambda k,**v:event(k,**v),uid);reference=current
                require(_bytes(c)<controls['max_new_output_bytes'],'Cumulative output allowance exhausted')
            else:status='FINITE_CAMPAIGN_ACCOUNTED';allowed=True
        except (KeyboardInterrupt,SystemExit) as exc:
            status='INTERRUPTED';allowed=True;error=type(exc).__name__
        except BaseException as exc:
            error=type(exc).__name__+': '+str(exc)
            create(session/'ERROR.json',dict(error=error,utc=utc()))
        finally:
            # Receipt first: failure to publish this leaves an unclean session;
            # next start performs strict evidence recovery under both locks.
            event('SESSION_TERMINAL',status=status,resume_allowed=allowed,error=error)
            create(session/'FINAL_RECONCILIATION.json',summary(c['ledger_root']))
            create(session/'TERMINAL.json',dict(status=status,resume_allowed=allowed,error=error,utc=utc(),ledger=summary(c['ledger_root']),no_retry=True))
        return status

def install_signals():
    def stop(signum,frame):raise KeyboardInterrupt('Operator stop '+str(signum))
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):signal.signal(sig,stop)
