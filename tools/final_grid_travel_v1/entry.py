"""Production-intended travel entry points; no request authorizes science alone."""
import argparse,json,os,signal,subprocess,sys
from pathlib import Path
from tools.final_grid_v2.common import read,ROOT,require,identity
from . import policy,control

def campaign(action,args):
    if action in {'worker','verify'}:
        return read(Path(args[0])/'request.json')['campaign'] if action=='verify' else read(args[0])['campaign']
    if action=='bind':return read(args[args.index('--consent')+1])
    if action=='cli':return read(args[1])
    return read(args[-1] if action=='launch' else args[0])

def emergency(c):
    from tools.final_grid_resourcewait_v1.domain import disposable
    for row in control.journal(c):
        if row['kind']=='SERVICE' and not disposable(c):
            subprocess.run(['systemctl','--user','stop',row['evidence']['name']],check=True,timeout=30)
    for row in control.journal(c):
        if row['kind']=='ACTOR_BEGIN' and control.alive(row['evidence']['owner']):
            owner=row['evidence']['owner']
            if owner['pid']!=os.getpid():os.kill(owner['pid'],signal.SIGTERM)
    print('Emergency termination requested; active identities/audits may be lost or STOP. This is not shutdown clearance.')

def main():
    action=sys.argv[1];args=sys.argv[2:]
    from .install import install
    install()
    if action in {'recovery-wording','recovery-record'}:
        from .startup_recovery import wording,record
        p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--researcher',required=True)
        if action=='recovery-record':p.add_argument('--evidence',required=True)
        a=p.parse_args(args)
        if action=='recovery-record':record(read(a.campaign),a.evidence,a.researcher);print('Startup recovery decision recorded; no launch')
        else:print(wording(read(a.campaign),a.researcher),end='')
        return
    if action in {'record','wording'}:
        p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--researcher',required=True)
        if action=='record':p.add_argument('--evidence',required=True)
        a=p.parse_args(args)
        if action=='record':policy.record(a.campaign,a.evidence,a.researcher);print('One consolidated decision recorded; no launch')
        else:print(policy.wording(read(a.campaign),a.researcher),end='')
        return
    c=campaign(action,args)
    from . import install as amendment
    amendment.current_campaign=c
    if action=='pause':
        r=control.request(c);print(json.dumps(dict(state='PAUSE_REQUESTED',safe_to_shutdown=False,request=r)));return
    if action=='confirm':
        from .clearance import prove
        try:print(json.dumps(prove(c),sort_keys=True));return
        except Exception as exc:
            print(json.dumps(dict(state='PAUSE_REQUESTED' if control.pending(c) else 'STOPPED',safe_to_shutdown=False,blocker=str(exc))));raise SystemExit(2)
    if action in {'status','dashboard'}:
        from .dashboard import status,render
        if action=='status':print(json.dumps(status(c),sort_keys=True))
        else:render(c)
        return
    # Emergency containment relies on the hash-bound ownership journal and
    # exact boot/PID identities, not execution authorization that may be failing.
    if action=='emergency-stop':emergency(c);return
    if action=='own-service':
        policy.authority(c);control.check(c);control.append(c,'SERVICE',name=args[1],role='controller',owner=identity());return
    if action=='cli' and args[0] in {'preflight','inspect','status'}:
        from tools.final_grid_resumable_v1.cli import main as original
        sys.argv=[sys.argv[0],*args];return original()
    metadata={}
    if c.get('session_id'):metadata['session_id']=c['session_id']
    if action=='worker':metadata['unit_id']=read(args[0])['unit_id']
    if action=='verify':metadata['unit_id']=read(Path(args[0])/'request.json')['unit_id']
    with control.actor(c,action,**metadata) as aid:
        policy.authority(c)
        if action=='launch':
            from .launch import run
            raise SystemExit(run(c,args[-1],args,aid))
        if action=='recovery-qualify':
            from .startup_recovery import authority
            from .launch import qualify
            from tools.final_grid_resourcewait_v1.domain import disposable
            authority(c)
            inputs=[args[0],args[1]] if disposable(c) else [c['execution_controls'],c['implementation'],c['environment_sha256'],args[1]]
            return qualify(c,inputs,fixture=disposable(c),recovery=True)
        if action in {'qualify','qualify-fixture'}:
            from .launch import qualify
            control.phase(c,'STARTING')
            return qualify(c,args if action=='qualify-fixture' else args[1:],fixture=action=='qualify-fixture')
        if action=='bind':
            from tools.final_grid_resumable_v1.controller import install_signals
            from tools.final_grid_resumable_v1.runtime_binding import bind
            install_signals();control.check(c);control.phase(c,'STARTING')
            output=bind(args[args.index('--consent')+1],args[args.index('--qualification')+1]);control.check(c);print(output);return
        if action=='cli':
            control.check(c)
            if args[0]=='resume':
                from .startup_recovery import require_clear
                require_clear(c)
            from tools.final_grid_resumable_v1.cli import main as original
            sys.argv=[sys.argv[0],*args];return original()
        if action=='worker':
            from tools.final_grid_resumable_v1.worker_guard import main as original
            from tools.final_grid_samplerfix_v1.instrumentation import without_timed_sampler
            with without_timed_sampler(read(args[0])['output']):return original(*args)
        if action=='verify':
            from tools.final_grid_resumable_v1.verification import main as original
            sys.argv=[sys.argv[0],*args];return original()
        raise ValueError('Unknown travel action')

if __name__=='__main__':
    try:main()
    except control.TravelPause:print('Graceful administrative pause; confirm separately before shutdown');raise SystemExit(75)
