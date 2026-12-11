"""Single sequential campaign with phase scopes, durable progress and explicit resume."""
from __future__ import annotations
import os
import signal
import shutil
import time
from datetime import datetime,timezone
from pathlib import Path
from .common import *
from .ledger import Ledger,replay
from .manifest import authorize,job_id


def _resume_contract(manifest, auth, root, record, audit):
    """Pure contract check used both before host setup and under the journal lock."""
    import re
    checkpoint = sha(root/'outcomes.jsonl')
    require(record.get('status')=='APPROVED_CAMPAIGN_RESUME' and
            record.get('manifest_sha256')==manifest['_manifest_sha256'] and
            record.get('checkpoint_sha256')==checkpoint and
            record.get('session_id')==auth['session_id'] and
            record.get('researcher_name')==auth.get('researcher_name') and record.get('researcher_name') and
            record.get('review_date')==auth.get('review_date') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}',record.get('review_date','')) and
            record.get('confirmation')==f"I authorize resume session {auth['session_id']} from exact checkpoint {checkpoint}, without retrying any started or terminal job.",
            'Explicit checkpoint-bound resume authorization absent')
    require(record.get('permitted_remaining_job_ids')==[
        j['job_id'] for j in remaining_jobs(manifest,auth['permitted_job_ids'],set(audit['started']))],
        'Resume adds/skips/retries jobs')


def validate_resume(manifest, auth, resume_record):
    """Read-only validation; never creates a namespace, receipt or journal row.

    A shared nonblocking lock rejects a running controller. The exclusive execution
    lock rechecks the checkpoint before any job starts, closing the host-check gap.
    """
    import fcntl
    from .ledger import audit_ledger
    root=Path(manifest['output_root'])
    require(root.is_dir() and not root.is_symlink() and root.resolve()==root,
            'Resume cannot create a replacement campaign')
    require(load(root/'campaign.json')['manifest_sha256']==manifest['_manifest_sha256'], 'Wrong campaign namespace')
    sessions=root/'sessions';session=sessions/auth['session_id']
    require(not sessions.is_symlink() and (not sessions.exists() or sessions.is_dir()) and
            not session.exists() and not session.is_symlink(),
            'Resume session already exists; create-only session required')
    fd=os.open(root/'outcomes.jsonl',os.O_RDONLY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
        audit=audit_ledger(manifest,root)
        _resume_contract(manifest,auth,root,resume_record,audit)
    finally:os.close(fd)
    return audit


def remaining_jobs(manifest,allowed,started):
    jobs=manifest['plan'].get('preparation',[])+manifest['plan'].get('preflight',[])+manifest['plan'].get('learning',[])
    return [j for j in jobs if j['job_id'] in allowed and j['job_id'] not in started]


def run_core(manifest,auth,policy,root,executor,*,resume_record=None):
    """Executor injection is test-only API; real CLI always constructs RealExecutor after authorization."""
    root=Path(root);resuming=root.exists()
    if resuming:
        require(load(root/'campaign.json')['manifest_sha256']==manifest['_manifest_sha256'],'Wrong campaign namespace')
        if resume_record is None:
            rows=replay(root/'outcomes.jsonl')
            require(rows and rows[-1]['event']=='SESSION_STOP' and rows[-1]['reason']=='FINITE_AUTHORIZED_SCOPE_OR_SESSION_LIMIT_REACHED' and
                    auth.get('previous_checkpoint_sha256')==sha(root/'outcomes.jsonl') and auth.get('phase') in {'PILOT','FULL'} and
                    next(r for r in reversed(rows) if r['event']=='SESSION_START').get('phase')!=auth['phase'],
                    'Existing campaign namespace requires explicit checkpoint-bound resume/next-phase authorization')
            require({r['job_id'] for r in rows if r['event']=='START'}=={r['job_id'] for r in rows if r['event']=='TERMINAL'}, 'Incomplete prior session requires resume record')
        else:
            validate_resume(manifest,auth,resume_record)
    else:
        require(resume_record is None,'Resume cannot create a replacement campaign')
        root.mkdir(parents=False,exist_ok=False)
        new_json(root/'campaign.json',{'manifest_sha256':manifest['_manifest_sha256'],'initial_authorization_sha256':auth['_authorization_sha256']})
    session=root/'sessions'/auth['session_id'];session.mkdir(parents=True,exist_ok=False)
    for label,source in (('manifest',manifest.get('_manifest_path')),('authorization',auth.get('_authorization_path'))):
        if source is not None:
            with Path(source).open('rb') as inp,(session/(label+'.json')).open('xb') as out:
                shutil.copyfileobj(inp,out);out.flush();os.fsync(out.fileno())
    if resume_record is not None:new_json(session/'resume_authorization.json',resume_record)
    log=Ledger(root/'outcomes.jsonl');before=time.monotonic();fatal=None
    try:
        from .ledger import audit_ledger
        audit=audit_ledger(manifest,root)
        started=log.started();terminal=log.terminals()
        if resuming and resume_record is not None:
            _resume_contract(manifest,auth,root,resume_record,audit)
            # A durable START with no terminal is never silently re-executed.
            for stranded in sorted(started-set(terminal)):
                log.append('TERMINAL',job_id=stranded,status='INTERRUPTED_UNVERIFIED',metrics=None,
                           reason='Prior external interruption; preserved without automatic retry',session_id=auth['session_id'])
        log.append('SESSION_START',session_id=auth['session_id'],phase=auth.get('phase'),authorization_sha256=auth['_authorization_sha256'],
                   resume_sha256=digest(resume_record) if resume_record else None)
        jobs=remaining_jobs(manifest,auth['permitted_job_ids'],log.started())
        processed=0
        for job in jobs:
            if processed>=auth['session_job_limit'] or auth['session_wall_seconds']-(time.monotonic()-before)<policy['run_wall_seconds']:
                break
            if job['phase']=='LEARNING':
                pref=log.terminals().get(job_id(job['subject'],0,'PREFLIGHT'))
                if not pref or pref['status']!='VERIFIED_PREFLIGHT':
                    log.append('BLOCKED',job_id=job['job_id'],reason='SOURCE_PREFLIGHT_NOT_VERIFIED',session_id=auth['session_id'])
                    continue
            if shutil.disk_usage(root).free<policy['minimum_free_disk_bytes']:
                raise CampaignFatal('Shared disk reserve insufficient')
            run_dir=root/'runs'/job['job_id'];run_dir.mkdir(parents=True,exist_ok=False)
            start=log.append('START',job_id=job['job_id'],job=job,session_id=auth['session_id'])
            started_at=time.monotonic();result=None
            try:
                result=executor(job,run_dir)
                require(result.get('status') in {'VERIFIED','VERIFIED_PREFLIGHT','FAILED_SOURCE_PREFLIGHT',
                        'VERIFIED_VALIDATION','VERIFIED_CALIBRATION','FAILED_COLLECTION','FAILED_VALIDATION_ADEQUACY','FAILED_CALIBRATION','FAILED_NO_DEFINED_FAIL_SEED','FAILED_TIMEOUT','FAILED_LEARNING','FAILED_EVALUATION','FAILED_COMPILATION','FAILED_VERIFICATION'},
                        'Malformed executor outcome')
                if not result['status'].startswith('VERIFIED'):
                    require(result.get('metrics') is None,'Incomplete result contains measured metrics')
            except (KeyboardInterrupt,SystemExit) as exc:
                result={'status':'INTERRUPTED_INCOMPLETE','metrics':None,'reason':type(exc).__name__};fatal='EXTERNAL_INTERRUPTION'
            except BaseException as exc:
                result={'status':'CAMPAIGN_FATAL','metrics':None,'error_type':type(exc).__name__,'reason':str(exc)};fatal=str(exc)
            result=dict(result,job=job,elapsed_seconds=time.monotonic()-started_at,
                        session_id=auth['session_id'],manifest_sha256=manifest['_manifest_sha256'],
                        started_at_utc=start['observed_at_utc'],ended_at_utc=datetime.now(timezone.utc).isoformat())
            new_json(run_dir/'terminal.json',result)
            new_json(run_dir/'file_inventory.json',inventory(run_dir))
            log.append('TERMINAL',job_id=job['job_id'],status=result['status'],metrics=result.get('metrics'),
                       terminal_sha256=sha(run_dir/'terminal.json'),inventory_sha256=sha(run_dir/'file_inventory.json'),
                       session_id=auth['session_id'])
            failure=result.get('failure') or {}
            if failure.get('source_outcome') is None and failure.get('error_type') in {
                    'ImportError','ModuleNotFoundError','AttributeError','NameError','KeyError','TypeError','SyntaxError'}:
                affected=set()
                for terminal in log.terminals().values():
                    saved=root/'runs'/terminal['job_id']/'terminal.json'
                    if not saved.is_file():continue
                    previous=load(saved);error=previous.get('failure') or {}
                    if error.get('error_type')==failure.get('error_type') and error.get('stage')==failure.get('stage'):
                        affected.add(previous['job']['subject'])
                if len(affected)>=policy.get('shared_failure_subject_threshold',2):
                    fatal='REPEATED_CROSS_SUBJECT_IMPLEMENTATION_FAILURE_REQUIRES_REVIEW'
            processed+=1
            from collections import Counter
            new_json(session/f'progress-{processed:04d}.json',{'processed_in_session':processed,
                'terminal_counts':dict(Counter(row['status'] for row in log.terminals().values())),
                'checkpoint_sha256':sha(root/'outcomes.jsonl')})
            if fatal:break
        log.append('SESSION_STOP',session_id=auth['session_id'],reason=fatal or 'FINITE_AUTHORIZED_SCOPE_OR_SESSION_LIMIT_REACHED')
        new_json(session/'summary.json',{'status':'STOPPED_FATAL' if fatal else 'SESSION_FINISHED',
                                        'processed':processed,'failure':fatal,'elapsed_seconds':time.monotonic()-before,
                                        'checkpoint_sha256':sha(root/'outcomes.jsonl')})
    except BaseException as exc:
        # Shared failure before a new job must still be explicit and durable.
        try:log.append('CAMPAIGN_FATAL',session_id=auth['session_id'],error_type=type(exc).__name__,reason=str(exc))
        finally:raise
    finally:log.close()
    return load(session/'summary.json')


def execute(manifest_path,auth_path,phase,readiness_path,resume_path=None):
    manifest,auth,policy=authorize(manifest_path,auth_path,phase,resume=resume_path is not None)
    manifest=dict(manifest,_manifest_sha256=sha(manifest_path),_manifest_path=str(manifest_path),_authorization_path=str(auth_path))
    auth=dict(auth,_authorization_sha256=sha(auth_path),_authorization_path=str(auth_path))
    root=Path(manifest['output_root'])
    from .executor import RealExecutor
    # Every phase is a new dedicated systemd session; check isolation before any run/cgroup creation.
    from .host import checked
    from .host import verify_readiness
    verify_readiness(readiness_path,manifest_path,auth_path,manifest,policy)
    checked._service_only(manifest['host_binding'])
    def interrupted(*_):raise KeyboardInterrupt()
    old=signal.signal(signal.SIGTERM,interrupted)
    try:
        return run_core(manifest,auth,policy,root,RealExecutor(manifest,policy,root),
                        resume_record=load(resume_path) if resume_path else None)
    finally:signal.signal(signal.SIGTERM,old)
