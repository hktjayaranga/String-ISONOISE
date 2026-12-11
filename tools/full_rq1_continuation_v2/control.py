"""Same private MainPID readiness and one append-only bounded session."""
import signal,time
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3 import host,runner
from tools.full_rq1_oracle_replay_v2.backend import ImportedQualificationExecutor
from .profile import MANIFEST,RELEASE,authorize,bindings


def host_check(auth_path,resume_path=None):
    m,a,p=authorize(auth_path,resume_path=resume_path)
    receipt=Path(m['host_readiness_root'])/(a['session_id']+'.json')
    require(not receipt.exists() and not receipt.is_symlink() and not receipt.parent.is_symlink(),
            'Create-only readiness already exists/linked')
    snapshot=host.prepare(m['host_binding'],p)
    host.verify_snapshot(snapshot,m['host_binding'],p);host.finish(m['host_binding'],p)
    new_json(receipt,{'status':'HOST_READY_ONLY','manifest_sha256':sha(MANIFEST),
        'authorization_sha256':sha(auth_path),'session_id':a['session_id'],'unix_time':time.time(),
        'snapshot':snapshot,'workloads_executed':0,
        'resume_authorization_sha256':sha(resume_path) if resume_path else None})
    return {'status':'HOST_READY_ONLY','path':str(receipt),'sha256':sha(receipt)}


def scheduler_authority(m,a,*,resume):
    """Explicit signed zero-call import directive; never expands learning authority.

    The raw FULL record still permits exactly eighty learning IDs at the worker
    boundary. The scheduler also performs one *new metadata import* in the fresh
    namespace. It neither reruns a source preflight nor copies learning outcomes.
    """
    require(a['metadata_only_qualification_import_authorized'] is True and
            a['metadata_import_job']==m['plan']['preflight'][0],'Metadata import not authorized')
    if resume:return a
    metadata=m['plan']['preflight'][0]
    return dict(a,permitted_job_ids=[metadata['job_id']]+a['permitted_job_ids'],
                session_job_limit=a['session_job_limit']+1)


def execute(auth_path,readiness_path,resume_path=None):
    m,a,p=authorize(auth_path,resume_path=resume_path);mh,ah,rh=sha(MANIFEST),sha(auth_path),sha(RELEASE)
    host.verify_readiness(readiness_path,MANIFEST,auth_path,m,p)
    require(load(readiness_path).get('resume_authorization_sha256')==(sha(resume_path) if resume_path else None),
            'Readiness does not bind exact resume permission')
    host.checked._service_only(m['host_binding'])
    m=dict(m,_manifest_sha256=mh,_manifest_path=str(MANIFEST),_authorization_path=str(auth_path))
    a=dict(a,_authorization_sha256=ah,_authorization_path=str(auth_path))
    backend=ImportedQualificationExecutor(m,p,Path(m['output_root']))
    def checked(job,folder):
        require(sha(MANIFEST)==mh and sha(auth_path)==ah and sha(RELEASE)==rh,
                'Release/authority changed during session')
        bindings()
        require(job in m['plan']['learning'] or
                job==a['metadata_import_job'] and a['metadata_only_qualification_import_authorized'] is True,
                'Job outside exact continuation/import scope')
        return backend(job,folder)
    prior=signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        return runner.run_core(m,scheduler_authority(m,a,resume=resume_path is not None),p,
            m['output_root'],checked,resume_record=load(resume_path) if resume_path else None)
    finally:signal.signal(signal.SIGTERM,prior)
