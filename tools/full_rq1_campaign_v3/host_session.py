"""One systemd MainPID performs fresh readiness then the exact authorized batch.

Do not wrap this in a shell that remains MainPID: the live identity guard rejects
that arrangement. This module never grants authority or creates a host service.
"""
import argparse
import resource
import os
from pathlib import Path
from .common import *


def controller_limit(policy):
    # Bound trusted controller allocations while preserving its inherited hard
    # ceiling so contained ASan children can receive their approved allowance.
    # The learner itself always receives the ordinary SOFT=HARD limit.
    _,hard=resource.getrlimit(resource.RLIMIT_AS);soft=policy['per_process_address_space_bytes']
    require(hard==resource.RLIM_INFINITY or hard>=max(soft,policy.get('c_diagnostic_address_space_bytes') or soft),
            'Service inherited hard address-space cap cannot support approved diagnostic children')
    resource.setrlimit(resource.RLIMIT_AS,(soft,hard))
    require(resource.getrlimit(resource.RLIMIT_AS)==(soft,hard),'Controller address-space readback changed')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind',choices=['preparation','campaign'],required=True)
    parser.add_argument('--mode',choices=['host-only','check-and-run','check-and-resume'],required=True)
    parser.add_argument('--manifest',type=Path,required=True);parser.add_argument('--authorization',type=Path,required=True)
    parser.add_argument('--phase',choices=['PREFLIGHT','PILOT','FULL']);parser.add_argument('--resume-authorization',type=Path)
    a=parser.parse_args(argv)
    try:
        if a.kind=='preparation':
            from .preparation import authorize
            m,auth,p=authorize(a.manifest,a.authorization,load(a.manifest)['phase'])
        else:
            from .manifest import authorize
            require(a.phase is not None,'Campaign phase required');m,auth,p=authorize(a.manifest,a.authorization,a.phase,resume=a.mode=='check-and-resume')
        require(a.mode!='check-and-resume' or a.resume_authorization is not None,'Checkpoint-bound resume record required')
        require(a.resume_authorization is None or a.mode=='check-and-resume',
                'Resume authorization cannot be attached to a fresh or host-only session')
        if a.mode=='check-and-resume':
            from .runner import validate_resume
            validate_resume(dict(m,_manifest_sha256=sha(a.manifest)),auth,load(a.resume_authorization))
        expected=dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C')
        require(all(os.environ.get(k)==v for k,v in expected.items()),'Host controller environment differs from pinned thread/reproducibility policy')
        controller_limit(p)
        # Both operations occur in this exact Python MainPID and fresh delegated service.
        command=['--manifest',str(a.manifest),'--authorization',str(a.authorization)]
        if a.kind=='preparation':
            from .preparation import main as invoke
        else:
            from .cli import main as invoke
            command+=['--phase',a.phase]
        extra=['--resume-authorization',str(a.resume_authorization)] if a.mode=='check-and-resume' else []
        result=invoke(['host-check',*command,*extra])
        if result or a.mode=='host-only':return result
        readiness=Path(m['host_readiness_root'])/(auth['session_id']+'.json')
        return invoke(['resume' if extra else 'run',*command,'--readiness',str(readiness),*extra])
    except Exception as exc:print({'result':'FAIL_CLOSED','reason':str(exc)});return 2

if __name__=='__main__':raise SystemExit(main())
