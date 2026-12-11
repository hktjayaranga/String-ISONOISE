"""One generic, create-only study epoch. No automatic resume or retry API."""
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from tools.final_grid_v2.common import (ROOT, FINAL_OUTPUT, read, sha, digest, require, identity,
                     utc, SafetyError, Deadline, artifact_list)
from tools.final_grid_v2.evidence_store import Store, create, study_lock
from .authorization import authorize_campaign, preflight_absence, execution_gate
from tools.final_grid_v2.resources import CgroupStudy, host_snapshot, check_health
from .dispatch import perform
from .transport import make_study, snapshot, supervise
from .domain import scope
from .resource_wait import wait_ready, check_running_boundary, VirtualBoundary

CONSUMED = ROOT/'results/expanded-fixed-v9/v11/final-grid-consumed-v1'

def drive(units, *, gate, execute, audit, event):
    """Pure orchestration; production callbacks are constructed exclusively below."""
    for unit in units:
        gate(unit)
        result = execute(unit)
        event('OBSERVED_TERMINAL', unit_id=unit['unit_id'], status=result['status'])
        proof = audit(unit, result)
        event('INDEPENDENT_AUDIT', unit_id=unit['unit_id'], **proof)
        if result['status'] == 'COMPLETED':
            if proof.get('status') != 'PASS':
                return 'INDEPENDENT_VERIFICATION_FAILURE'
        elif proof.get('status') != 'PASS_CONTINUE':
            return 'TERMINAL_FAILURE'
        gate(unit, after=True)
    return 'FINITE_CAMPAIGN_ACCOUNTED'

def run_campaign(path):
    c = read(path)
    from .deadlines import check_start
    check_start(c)
    execution_gate(c)
    controls = read(c['execution_controls'])
    global_deadline = Deadline(controls['campaign_seconds'])
    lineage=read(c['deadline_lineage'])
    def inherit_deadline(deadline, end):
        if end:
            remaining=(datetime.fromisoformat(end)-datetime.now(timezone.utc)).total_seconds()
            deadline.end=min(deadline.end,time.monotonic()+remaining)
    inherit_deadline(global_deadline,lineage.get('campaign_end_utc'))
    with study_lock(c['study_lock']):
        # Lock and checks apply across all new campaign packages.
        authorize_campaign(c)
        preflight_absence(c)
        check_health(snapshot(c), controls, initial=True)
        study = make_study(c, controls)
        store = Store(c['epoch_root'], sha(path))
        store.put('claim.json', dict(campaign_path=str(Path(path).resolve()), campaign_sha256=sha(path),
                                    controller=identity(), utc=utc(), no_retry=True))
        store.put('startup_resources.json', study.snapshot())
        stages = read(c['stage_manifest'])['stages']
        stage_map = {uid: n for n, s in enumerate(stages) for uid in s['unit_ids']}
        grid = {u['unit_id']: u for u in read(c['unit_manifest'])['units']}
        units = [grid[uid] for uid in read(c['remaining_manifest'])['unit_ids']]
        subjects = {(s['benchmark_family'], s['subject_identifier']): s for s in read(c['cohort'])['subjects']}
        packages = {(s['family'], s['subject_id']): s for s in read(c['production_dataset'])['subjects']}
        state = dict(stage=None, stage_deadline=None, output_bytes=0, registry_bytes=0,
                     wait_seconds=0, reference=snapshot(c))
        status = 'CONTROLLER_ERROR'
        error = None
        def gate(u, after=False):
            before = time.monotonic()
            waited_before=state['wait_seconds']
            reserve = controls['whole_unit_seconds'] + controls['verifier_seconds'] + 2*controls['cleanup_seconds'] + controls['administrative_seconds']
            global_deadline.reserve(controls['final_reconciliation_seconds'] + (0 if after else reserve))
            if not after and stage_map[u['unit_id']] != state['stage']:
                from .reconcile import audit_epoch
                audit_epoch(c, require_terminal=False)
                state['stage'] = stage_map[u['unit_id']]
                state['stage_deadline'] = Deadline(controls['stage_seconds'])
                inherit_deadline(state['stage_deadline'],lineage.get('stage_end_utc',{}).get(str(state['stage']+1)))
                store.event('STAGE_START', stage=state['stage']+1)
            state['stage_deadline'].reserve(0 if after else reserve)
            authorize_campaign(c)
            if after:
                observed=snapshot(c)
                from tools.final_grid_v2.resources import compare_health
                compare_health(state['reference'],observed,0)
                check_running_boundary(observed,controls,store.event,u['unit_id'])
                state['reference']=observed
            else:
                require(time.monotonic()-before<=controls['administrative_seconds'],'Pre-wait administrative deadline exceeded')
                def reserve_wait(extra=0):
                    global_deadline.reserve(controls['final_reconciliation_seconds']+reserve+extra)
                    state['stage_deadline'].reserve(reserve+extra)
                def idle():
                    from .domain import disposable
                    if not disposable(c):
                        from tools.final_grid_v2.resources import counters
                        for child in study.root.iterdir():
                            if child.is_dir() and child.name!='controller':
                                require(counters(child/'cgroup.events')['populated']==0,'Active process tree at idle boundary')
                sample=lambda:snapshot(c)
                kwargs={}
                from .domain import disposable
                if disposable(c) and u['unit_id'] in c.get('fixture_wait_scenarios',{}):
                    virtual=VirtualBoundary(c['fixture_wait_scenarios'][u['unit_id']])
                    sample=virtual.sample;kwargs=dict(clock=virtual.clock,sleep=virtual.sleep)
                state['reference']=wait_ready(sample=sample,authorize=lambda:authorize_campaign(c),
                    reserve=reserve_wait,idle=idle,event=store.event,controls=controls,
                    policy=read(c['resource_wait_policy']),state=state,unit_id=u['unit_id'],
                    reference=state['reference'],**kwargs)
                # Each wait iteration has its own unchanged administrative limit.
                # Do not aggregate many bounded rechecks into a false 60s failure.
                before=time.monotonic();waited_before=state['wait_seconds']
            if state['output_bytes'] + state['registry_bytes'] + store.global_bytes >= controls['max_new_output_bytes']:
                raise SafetyError('New output bound exhausted')
            if not after:
                require(not (Path(c['output'])/u['unit_id']).exists() and not (Path(c['consumed_root'])/(u['unit_id']+'.json')).exists(), 'Consumed ID: no retry')
            if time.monotonic()-before-(state['wait_seconds']-waited_before) > controls['administrative_seconds']:
                raise SafetyError('Administrative gate deadline exceeded')
        def execute(u):
            uid = u['unit_id']
            key = u['family'], u['subject_id']
            package = packages[key]
            settings = dict(scope=scope(c), campaign=c, subject=subjects[key],
                            receipt=package['receipt'], evidence=package['evidence'], validation=package['validation'],
                            build=package['build'], seed=u['seed'], rate=u['rate'], unit_id=uid,
                            output=str(Path(c['output'])/uid), unit_timeout=900,
                            algorithm_sha256=c['algorithm_sha256'], environment_sha256=c['environment_sha256'])
            intent = dict(unit_id=uid, epoch_root=c['epoch_root'], settings_sha256=digest(settings),
                          campaign_sha256=sha(path), utc=utc())
            create(Path(c['consumed_root'])/(uid+'.json'), intent)
            state['registry_bytes'] += (Path(c['consumed_root'])/(uid+'.json')).stat().st_size
            store.put('units/'+uid+'/intent.json', intent)
            store.event('CLAIMED', unit_id=uid)
            result = perform(settings, study=study, controls=controls, new_bytes_before=state['output_bytes']+state['registry_bytes']+store.global_bytes)
            store.put('units/'+uid+'/observed.json', dict(unit_id=uid, completion_sha256=sha(Path(c['output'])/uid/'completion.json'),
                                                        status=result['status']))
            return result
        def audit(u, result):
            uid = u['unit_id']
            # Revalidate sources/data/implementation after the worker, before accepting any outcome.
            authorize_campaign(c)
            folder = Path(c['output'])/uid
            admin = Path(c['epoch_root'])/'units'/uid
            kind = 'success' if result['status'] == 'COMPLETED' else 'failure'
            command = [sys.executable, '-m', 'tools.final_grid_resourcewait_v1.verification', kind, str(folder), str(admin/'audit.json')]
            if kind == 'failure':
                command += ['--policy', c['failure_policy']]
            receipt = supervise(c, command, admin/'audit.log', controls['verifier_seconds'],
                          group=study.unit('audit-'+uid), controls=controls, handshake=admin/'audit_owner.json',
                          new_bytes_before=state['output_bytes']+state['registry_bytes']+store.global_bytes, extra_output_roots=(folder,))
            store.put('units/'+uid+'/audit_process.json', receipt)
            if receipt['status'] != 'COMPLETED' or not receipt['cleanup_confirmed'] or not (admin/'audit.json').exists():
                return dict(status='AUDIT_PROCESS_FAILED')
            proof = read(admin/'audit.json')
            state['reference']=receipt.get('host_after') or snapshot(c)
            require(proof['status'] in {'PASS', 'PASS_CONTINUE'}, 'Unknown audit status')
            require(proof['unit_id'] == uid and proof['completion_sha256'] == sha(folder/'completion.json'), 'Unbound audit result')
            store.put('units/'+uid+'/disposition.json', dict(unit_id=uid, status='VERIFIED_SUCCESS' if proof['status']=='PASS' else 'VERIFIED_ELIGIBLE_FAILURE',
                                                          completion_sha256=proof['completion_sha256'], audit_sha256=sha(admin/'audit.json')))
            state['output_bytes'] += sum(f['bytes'] for f in artifact_list(folder)) + sum(f['bytes'] for f in artifact_list(admin))
            return dict(status=proof['status'], receipt_sha256=sha(admin/'audit.json'))
        try:
            store.event('EPOCH_START')
            status = drive(units, gate=gate, execute=execute, audit=audit, event=store.event)
        except (KeyboardInterrupt, SystemExit) as exc:
            status, error = 'INTERRUPTED', type(exc).__name__
        except BaseException as exc:
            status, error = 'STUDY_STOP', type(exc).__name__+': '+str(exc)
        finally:
            store.terminal(dict(status=status, error=error, utc=utc(), no_retry=True, controller=identity()))
            # Separate bounded read-only final reconciliation, with no learner/subject dispatch.
            admin = Path(c['epoch_root'])
            receipt = supervise(c, [sys.executable, '-m', 'tools.final_grid_resourcewait_v1.reconcile', str(path), str(admin/'final_reconciliation.json')],
                          admin/'final_reconciliation.log', controls['final_reconciliation_seconds'],
                          group=study.unit('final-reconciliation'), controls=controls,
                          handshake=admin/'final_reconciliation_owner.json')
            create(admin/'final_reconciliation_process.json', receipt)
            overall = status if receipt['status']=='COMPLETED' and receipt['cleanup_confirmed'] else 'FINAL_RECONCILIATION_FAILURE'
            create(admin/'final_status.json', dict(status=overall, unit_sequence_status=status, reconciliation_status=receipt['status']))
            status = overall
        return status

def install_signals():
    def stop(signum, frame):
        raise KeyboardInterrupt('Stop requested: '+str(signum))
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, stop)
