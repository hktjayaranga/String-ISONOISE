"""Adapt module/control routing in the existing reusable shell; retain its flags."""
from pathlib import Path
import fcntl,os,shlex,subprocess
from tools.final_grid_v2.common import ROOT,read,require,identity
from tools.final_grid_resourcewait_v1.domain import disposable
from . import policy,control,clearance

def run(c,path,args,actor_id):
    with (Path(c['ledger_root'])/'.launch.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        from .startup_recovery import reconcile, accepted_failures
        reconcile(c,ignore_actor=actor_id)
        with control.boundary(c):
            policy.authority(c)
            rows=control.journal(c)
            cleared=accepted_failures(c,rows)
            require(not any(r['kind']=='LAUNCH_TERMINAL' and r['evidence']['outcome']=='FAILED' and r['sha256'] not in cleared for r in rows),'Historical failed startup requires investigation; no automatic recovery')
            for row in rows:
                if row['kind']=='ACTOR_BEGIN' and row['evidence']['actor_id']!=actor_id:
                    require(not control.alive(row['evidence']['owner']),'A campaign launch/execution remains active')
            req=control.pending(c)
            if req:
                prior=[r for r in rows if r['kind']=='SHUTDOWN_CLEARANCE' and r['evidence']['request_sha256']==req['sha256']]
                require(prior,'Persistent pause requires confirmed shutdown clearance before resume')
                proof=clearance.prove(c,ignore_actor=actor_id,write=False)
                control.append(c,'RESUME',request_sha256=req['sha256'],clearance_sha256=prior[-1]['sha256'],ledger_head=proof['ledger_head'])
            from tools.final_grid_resumable_v1.ledger import replay
            state=replay(c['ledger_root'])
            control.append(c,'LAUNCH_ACCEPTED',actor_id=actor_id,owner=identity(),ledger_sequence=state['sequence'],ledger_head=state['chain_sha256'])
            control.phase(c,'STARTING')
        source=(ROOT/'tools/final_grid_resumable_v1/launch.sh').read_text()
        require(source.count('-m tools.final_grid_resumable_v1.cli')==3 and source.count('-m tools.final_grid_resumable_v1.runtime_binding')==1,'Inherited shell routing changed')
        source=source.replace('-m tools.final_grid_resumable_v1.cli','-m tools.final_grid_travel_v1.entry cli').replace('-m tools.final_grid_resumable_v1.runtime_binding','-m tools.final_grid_travel_v1.entry bind')
        old='exec 9>"${INPUTS[4]}/.launch.lock"\nflock -n 9 || { echo \'Another resumable launch is active\' >&2; exit 2; }'
        require(old in source,'Inherited launch lock changed');source=source.replace(old,'# The outer additive launch owns this same lock through submission.')
        line='bash tools/final_grid_resourcewait_v1/qualify_host.sh "${INPUTS[0]}" "${INPUTS[1]}" "${INPUTS[2]}" "$QUAL"'
        require(line in source,'Qualification route changed')
        source=source.replace(line,'.venv/bin/python -m tools.final_grid_travel_v1.entry qualify "$CONSENT" "${INPUTS[0]}" "${INPUTS[1]}" "${INPUTS[2]}" "$QUAL"')
        source=source.replace('-m tools.final_grid_resumable_v1.fixture_host "$CONSENT" "$QUAL"','-m tools.final_grid_travel_v1.entry qualify-fixture "$CONSENT" "$QUAL"')
        # Register the exact owned service before systemd can start it. A pause
        # after this registration is still blocked by the controller's claim gate.
        service_line='printf \'%s\\n\' "$SERVICE" > "$(dirname "$RUNTIME")/service.txt"'
        require(service_line in source,'Service binding route changed')
        source=source.replace(service_line,'.venv/bin/python -m tools.final_grid_travel_v1.entry own-service "$CONSENT" "$SERVICE"\n'+service_line)
        rc=subprocess.call(['bash','-c',source,'travel-launch',*args],cwd=ROOT)
        outcome='PAUSE_BOUNDARY' if rc==75 and control.pending(c) else 'SUBMITTED' if rc==0 else 'FAILED'
        control.append(c,'LAUNCH_TERMINAL',actor_id=actor_id,outcome=outcome,returncode=rc)
        return rc

def qualify(c,args,fixture=False,recovery=False):
    if not recovery:control.check(c)
    import uuid
    name='string-isonoise-grid-qualification-'+uuid.uuid4().hex+'.service'
    control.append(c,'SERVICE',name=name,role='qualifier',owner=identity())
    if fixture:
        require(disposable(c),'Receipt-only qualification forbidden in production')
        from tools.final_grid_resumable_v1.fixture_host import main
        main(*args);rc=0
    else:
        source=(ROOT/'tools/final_grid_oom_v1/qualify_host.sh').read_text()
        line=next(line for line in source.splitlines() if line.startswith('SERVICE='))
        source=source.replace(line,'SERVICE='+shlex.quote(name))
        rc=subprocess.call(['bash','-c',source,'travel-qualification',*args],cwd=ROOT)
    require(rc==0,'Host qualification failed')
    if not recovery:control.check(c)
    return rc
