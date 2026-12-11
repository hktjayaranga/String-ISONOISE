"""One guarded phase/session, using the inherited immutable V3 scheduler and host."""
import os,signal,time,subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,new_json
from tools.full_rq1_campaign_v3 import host,runner
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import copy_exact
from .admission import R as B, SEAL, inspect_overlay
from .admission import authorize as raw_authorize


def authorize(manifest_path,auth_path,phase):
    m,a,p=raw_authorize(manifest_path,auth_path,phase)
    a=dict(a,permitted_job_ids=a['classifier_permitted_job_ids'],session_job_limit=114,
           session_wall_seconds=a['classifier_session_wall_seconds'])
    return m,a,p


class Backend:
    def __init__(self,m,p):self.m,self.p=m,p
    def __call__(self,job,folder):
        require(job['phase']=='LEARNING','Classifier continuation permits zero metadata imports')
        from .executor import RealExecutor
        return RealExecutor(self.m,self.p,self.m['output_root'])(job,folder)


def inspect(manifest_path=None):
    seal=inspect_overlay(SEAL)
    from .admission import inspect_integration, REGRESSION_CERTIFICATE
    integration,_ = inspect_integration()
    return {'status':'STATIC_V3_CLI_RECOVERY_BINDINGS_PASS','classifier_source_files':len(seal['source_sha256']),
            'integration_source_files':len(integration['files']),'regression_certificate_sha256':sha(REGRESSION_CERTIFICATE),
            'execution_authorized':False}


def session(manifest_path,auth_path,phase,resume_path=None,host_only=False):
    m,a,p=authorize(manifest_path,auth_path,phase)
    require(resume_path is not None and a.get('classifier_resume') and str(bound(a['classifier_resume']))==str(Path(resume_path).resolve()),'Exact separately approved resume record required')
    m=dict(m,_manifest_path=str(manifest_path),_manifest_sha256=sha(manifest_path),_authorization_path=str(auth_path))
    a=dict(a,_authorization_path=str(auth_path),_authorization_sha256=sha(auth_path))
    resume=load(resume_path) if resume_path else None
    if resume:runner.validate_resume(m,a,resume)
    expected=dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C')
    require(all(os.environ.get(k)==v for k,v in expected.items()),'Service environment changed')
    controller_limit(p);host.checked._service_only(m['host_binding'])
    receipt=Path(m['host_readiness_root'])/(a['session_id']+'.json')
    require(not receipt.exists() and not receipt.is_symlink() and receipt.resolve()==receipt,'Readiness already consumed or linked')
    before=host.prepare(m['host_binding'],p);host.verify_snapshot(before,m['host_binding'],p);host.finish(m['host_binding'],p)
    new_json(receipt,{'status':'HOST_READY_ONLY','manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),
             'session_id':a['session_id'],'snapshot':before,'unix_time':time.time(),'workloads_executed':0})
    if host_only:return {'status':'HOST_READY_ONLY','workloads_executed':0}
    host.verify_readiness(receipt,manifest_path,auth_path,m,p)
    previous=signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt()))
    try:return runner.run_core(m,a,p,m['output_root'],Backend(m,p),resume_record=resume)
    finally:signal.signal(signal.SIGTERM,previous)


def workflow(manifest_path,auth_path,phase,resume_path=None):
    proposed=build_session_argv(load(manifest_path)['python_path'],manifest_path,auth_path,resume_path)
    validate_session_argv(proposed,load(manifest_path)['python_path'],manifest_path,auth_path,resume_path)
    m,a,p=authorize(manifest_path,auth_path,phase)
    require(resume_path is not None and a.get('classifier_resume') and str(bound(a['classifier_resume']))==str(Path(resume_path).resolve()),'Exact separately approved resume record required')
    from .admission import R
    fresh=load(R/'MINIMAL_ADDITIVE_LAUNCH_CORRECTION_SCOPE.json')['fresh_paths']
    require(all(not Path(x).exists() and not Path(x).is_symlink() for x in fresh.values()),'Fresh recovery evidence namespace already consumed')
    receipt=B/(a['session_id']+'-launch.json');reservation=receipt.with_suffix('.reserved.json')
    require(not receipt.exists() and not reservation.exists() and not receipt.is_symlink() and not reservation.is_symlink(),'Launch consumed; no automatic retry')
    if resume_path:runner.validate_resume(dict(m,_manifest_sha256=sha(manifest_path)),a,load(resume_path))
    root=Path(m['output_root'])
    if not root.exists():require(resume_path is None,'Resume cannot replace evidence')
    elif phase!='FULL' and not resume_path:require(False,'Existing phase requires separately checkpoint-bound resume')
    state=subprocess.run(['/usr/bin/systemctl','show',m['host_binding']['service_unit'],'--property=LoadState','--value'],capture_output=True,text=True,timeout=10)
    require(state.returncode==0 and state.stdout.strip()=='not-found','Dedicated service exists or status unknown; do not stop/reuse it')
    command=['sudo','/usr/bin/systemd-run','--unit='+m['host_binding']['service_unit'],'--wait','--collect','--pipe',
      '--uid=thilina-jayaranga','--gid=thilina-jayaranga','--property=Delegate=cpu memory pids','--property=DelegateSubgroup=controller',
      '--property=KillMode=control-group','--property=SendSIGKILL=yes','--property=TimeoutStopSec=2s',
      '--property=RuntimeMaxSec='+str(a['session_wall_seconds'])+'s','--property=NoNewPrivileges=yes','--working-directory='+str(ROOT)]
    for k,v in dict(p['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():command+=['--setenv='+k+'='+v]
    command += build_session_argv(m['python_path'],manifest_path,auth_path,resume_path)
    validate_session_argv(command[command.index(m['python_path']):],m['python_path'],manifest_path,auth_path,resume_path)
    new_json(reservation,{'manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),'command':command,'no_retry':True})
    result=subprocess.run(command,cwd=ROOT);new_json(receipt,{'command':command,'exit_code':result.returncode})
    from .verification import reconcile
    check=reconcile(manifest_path);new_json(B/(a['session_id']+'-verification.json'),check)
    return dict(check,service_exit_code=result.returncode)



def build_session_argv(python,manifest,authorization,resume):
    """Single canonical source for the actual service child command."""
    require(resume is not None,'Exact resume path required before launch')
    paths=[str(Path(p).resolve()) for p in (manifest,authorization,resume)]
    result=[python,'-B','-m','tools.full_rq1_seven_subject_fatal_v3','session',
            '--manifest',paths[0],'--authorization',paths[1],'--phase','FULL','--resume-authorization',paths[2]]
    validate_session_argv(result,python,*paths)
    return result


def validate_session_argv(argv,python,manifest,authorization,resume):
    """Parse without dispatch. Any mismatch aborts before a reservation exists."""
    import contextlib,io
    from .__main__ import parse_only
    require(type(argv) is list and argv[:4]==[python,'-B','-m','tools.full_rq1_seven_subject_fatal_v3'], 'Child interpreter/module prefix mismatch')
    captured=io.StringIO()
    try:
        with contextlib.redirect_stderr(captured):args=parse_only(argv[4:])
    except SystemExit as exc:
        require(False,'Child argv incompatible with actual V3 parser: '+captured.getvalue().strip())
    expected=[str(Path(p).resolve()) for p in (manifest,authorization,resume)]
    require(args.command=='session' and args.phase=='FULL' and
            [args.manifest,args.authorization,args.resume_authorization]==expected and
            all(Path(p).is_absolute() and str(Path(p).resolve())==p for p in expected),
            'Child command/phase/path binding mismatch')
    require(argv==[python,'-B','-m','tools.full_rq1_seven_subject_fatal_v3','session',
                  '--manifest',expected[0],'--authorization',expected[1],'--phase','FULL','--resume-authorization',expected[2]],
            'Noncanonical or contradictory service argv')
    return {'status':'CHILD_ARGV_COMPATIBLE','command':'session','phase':'FULL','paths':expected}
