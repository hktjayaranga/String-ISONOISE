"""Ten-profile entry guard, with unchanged V3 host controls, executor and journal."""
import signal
import time
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3 import host,runner
from tools.full_rq1_ivp_case_study_v1.backend import ImportedQualificationExecutor
from .profile import authorize,verify_extension


def host_check(manifest_path,auth_path,phase,resume_path=None):
    m,a,p=authorize(manifest_path,auth_path,phase,resume=resume_path is not None)
    root=Path(m['output_root'])
    if resume_path is not None:
        runner.validate_resume(dict(m,_manifest_sha256=sha(manifest_path)),a,load(resume_path))
    elif root.exists():
        require(phase!='PREFLIGHT' and load(root/'campaign.json')['manifest_sha256']==sha(manifest_path),
                'Create-only preflight/unknown campaign already exists')
    require(a.get('host_setup_authorized') is True,'Private host setup permission missing')
    receipt=Path(m['host_readiness_root'])/(a['session_id']+'.json')
    require(not receipt.exists() and not receipt.is_symlink() and not receipt.parent.is_symlink(),
            'Create-only readiness exists or is linked')
    snapshot=host.prepare(m['host_binding'],p);host.verify_snapshot(snapshot,m['host_binding'],p);host.finish(m['host_binding'],p)
    new_json(receipt,{'status':'HOST_READY_ONLY','manifest_sha256':sha(manifest_path),
                     'authorization_sha256':sha(auth_path),'session_id':a['session_id'],
                     'unix_time':time.time(),'snapshot':snapshot,'workloads_executed':0,
                     'resume_authorization_sha256':sha(resume_path) if resume_path else None})
    return {'status':'HOST_READY_ONLY','path':str(receipt),'sha256':sha(receipt)}


def execute(manifest_path,auth_path,phase,readiness_path,resume_path=None):
    m,a,p=authorize(manifest_path,auth_path,phase,resume=resume_path is not None)
    mh,ah=sha(manifest_path),sha(auth_path)
    host.verify_readiness(readiness_path,manifest_path,auth_path,m,p)
    require(load(readiness_path).get('resume_authorization_sha256')==(sha(resume_path) if resume_path else None),
            'Readiness does not bind the exact resume permission')
    host.checked._service_only(m['host_binding'])
    m=dict(m,_manifest_sha256=mh,_manifest_path=str(manifest_path),_authorization_path=str(auth_path))
    a=dict(a,_authorization_sha256=ah,_authorization_path=str(auth_path))
    backend=ImportedQualificationExecutor(m,p,Path(m['output_root']))
    from tools.full_rq1_ivp_case_study_v1.profile import A
    acceptance_hashes={str(A/n):sha(A/n) for n in ('DATASET_ACCEPTANCE_PENDING.json','COHORT_ADMISSION_PENDING.json')}
    from .profile import RELEASE
    acceptance_hashes[str(RELEASE)]=sha(RELEASE)
    for ref in a['decisions'].values():acceptance_hashes[ref['path']]=sha(bound(ref))
    def checked(job,folder):
        require(sha(manifest_path)==mh and sha(auth_path)==ah,'Phase scope changed during session')
        require(all(sha(f)==h for f,h in acceptance_hashes.items()),'Acceptance changed during session')
        verify_extension(m)
        bound(m['resource_policy'])
        return backend(job,folder)
    def interrupted(*_):raise KeyboardInterrupt()
    previous=signal.signal(signal.SIGTERM,interrupted)
    try:
        return runner.run_core(m,a,p,m['output_root'],checked,resume_record=load(resume_path) if resume_path else None)
    finally:signal.signal(signal.SIGTERM,previous)
