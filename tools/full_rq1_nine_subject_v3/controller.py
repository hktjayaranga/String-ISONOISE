"""One guarded phase/session, using the inherited immutable V3 scheduler and host."""
import os,signal,time,subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,new_json
from tools.full_rq1_campaign_v3 import host,runner
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import copy_exact
from .scope import inputs
from .admission import authorize


class Backend:
    def __init__(self,m,p):self.m,self.p=m,p
    def __call__(self,job,folder):
        m,p=self.m,self.p
        if m['kind']=='QUALIFICATION':
            from .qualification import Backend as Collector,prepare_plans
            if not (Path(m['output_root'])/'all_subject_plans.json').exists():prepare_plans(m,m['output_root'])
            return Collector(m,p)(job,folder)
        if job['phase']=='LEARNING':
            from .replay_executor import RealExecutor
            return RealExecutor(m,p,m['output_root'])(job,folder)
        require(job in m['plan']['preflight'],'Unknown metadata-only import')
        row=next(s for s in inputs()['subjects'] if s['canonical_identity']==job['subject']);truth=row['training_truth']
        copy_exact(bound(truth),Path(folder)/'preflight_truth.json',truth['sha256'])
        new_json(Path(folder)/'qualification_import.json',{'truth':truth,'new_source_calls':0,'historical_learning_reuse':False})
        return {'status':'VERIFIED_PREFLIGHT','metrics':None,'metadata_import_only':True,'new_source_calls':0}


def inspect(manifest_path):
    from .admission import verify_replay_manifest
    m=load(manifest_path);verify_replay_manifest(m,require_gates=False)
    return {'status':'STATIC_PACKAGE_BINDINGS_PASS','phase':m['kind'],'execution_authorized':False,
            'jobs':len(m['plan']['preparation']) or len(m['plan']['learning'])}


def session(manifest_path,auth_path,phase,resume_path=None,host_only=False):
    m,a,p=authorize(manifest_path,auth_path,phase)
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
    m,a,p=authorize(manifest_path,auth_path,phase)
    from .scope import B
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
    command += [m['python_path'],'-B','-m','tools.full_rq1_nine_subject_v3','session','--manifest',str(manifest_path),'--authorization',str(auth_path),'--phase',phase]
    if resume_path:command+=['--resume-authorization',str(resume_path)]
    new_json(reservation,{'manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),'command':command,'no_retry':True})
    result=subprocess.run(command,cwd=ROOT);new_json(receipt,{'command':command,'exit_code':result.returncode})
    from .analysis import reconcile
    check=reconcile(manifest_path);new_json(B/(a['session_id']+'-verification.json'),check)
    return dict(check,service_exit_code=result.returncode)
