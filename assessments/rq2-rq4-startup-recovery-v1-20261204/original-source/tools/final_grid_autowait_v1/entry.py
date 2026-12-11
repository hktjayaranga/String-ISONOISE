"""Reuse the sealed launch shell, scientific worker and independent verifier."""
import argparse,json,os,signal,subprocess,sys
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,require,identity,digest
from . import policy

def main():
    action=sys.argv[1];args=sys.argv[2:]
    if action=='launch':
        source=(ROOT/'tools/final_grid_resumable_v1/launch.sh').read_text()
        require(source.count('-m tools.final_grid_resumable_v1.cli')==3 and source.count('-m tools.final_grid_resumable_v1.runtime_binding')==1,'Inherited launcher changed')
        source=source.replace('-m tools.final_grid_resumable_v1.cli','-m tools.final_grid_autowait_v1.entry cli').replace('-m tools.final_grid_resumable_v1.runtime_binding','-m tools.final_grid_autowait_v1.entry bind')
        raise SystemExit(subprocess.call(['bash','-c',source,'resource-autowait-launch',*args],cwd=ROOT))
    if action=='status':
        from tools.final_grid_resumable_v1.ledger import summary
        c=read(args[0]);p=read(c[policy.KEY]);result=summary(c['ledger_root']);path=Path(p['status_path'])
        result['sessions']=len(list(Path(c['session_root']).glob('*/SESSION.json')))
        result['resource_wait']=read(path) if path.exists() else dict(status='NO_RESOURCE_WAIT_RECORDED')
        owner=result['resource_wait'].get('owner');alive=False
        if owner:
            try:alive=identity(owner['pid'])==owner
            except (FileNotFoundError,ProcessLookupError):pass
        result['resource_wait']['owner_alive']=alive
        if not alive and result['resource_wait']['status']=='WAITING_FOR_RESOURCES':result['resource_wait']['status']='STALE_WAIT_RECORD'
        print(json.dumps(result,sort_keys=True));return
    if action=='stop':
        # Existing service stop is reused; its exact-consent namespace is separate.
        subprocess.run(['bash',str(ROOT/'tools/final_grid_resumable_v1/stop.sh'),*args],check=True)
        c=read(args[0]);path=Path(read(c[policy.KEY])['status_path'])
        if path.exists():
            r=read(path);o=r['owner']
            if r['status']=='WAITING_FOR_RESOURCES' and r['campaign_sha256']==digest(policy.base(c)):
                try:
                    if identity(o['pid'])==o:
                        argv=Path('/proc',str(o['pid']),'cmdline').read_bytes().split(b'\0')
                        require(b'tools.final_grid_autowait_v1.entry' in argv and (b'bind' in argv or b'cli' in argv),'Unexpected wait owner')
                        os.kill(o['pid'],signal.SIGTERM)
                except (FileNotFoundError,ProcessLookupError):pass
        return
    from .install import install
    install()
    if action=='cli':
        from tools.final_grid_resumable_v1.cli import main as original
        sys.argv=[sys.argv[0],*args];return original()
    if action=='bind':
        from tools.final_grid_resumable_v1.controller import install_signals
        from tools.final_grid_resumable_v1.runtime_binding import main as original
        install_signals();sys.argv=[sys.argv[0],*args];return original()
    if action=='worker':
        from tools.final_grid_resumable_v1.worker_guard import main as original
        from tools.final_grid_samplerfix_v1.instrumentation import without_timed_sampler
        settings=read(args[0]);policy.authority(settings['campaign'])
        with without_timed_sampler(settings['output']):return original(*args)
    if action=='verify':
        from tools.final_grid_resumable_v1.verification import main as original
        sys.argv=[sys.argv[0],*args];return original()
    if action=='wording':
        p=argparse.ArgumentParser();p.add_argument('campaign');p.add_argument('--researcher',required=True);a=p.parse_args(args)
        print(policy.wording(read(a.campaign),a.researcher),end='');return
    if action=='record':
        p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--evidence',required=True);p.add_argument('--researcher',required=True);a=p.parse_args(args)
        policy.record(a.campaign,a.evidence,a.researcher);print('Resource decision recorded; no execution');return
    raise ValueError('Unknown resource amendment command')

if __name__=='__main__':main()
