"""Same bounded process supervisor and resource policy, new isolated dispatcher."""
from .common import *
from tools.expanded_v11.supervision import run


def phase(request,stage,external_destination=None,remaining=None,continuation_authorization=None):
    limits={'prepare':'prepare_seconds','build':'build_seconds','learn':'learning_seconds',
        'verify':'independent_verification_seconds','external_verify':'independent_verification_seconds'}
    seconds=request['resources'][limits[stage]]
    if remaining is not None:seconds=min(seconds,remaining)
    if seconds<=0:raise TimeoutError('Whole-subject deadline exhausted')
    r=dict(request,stage_seconds=seconds)
    root=Path(request['output'])
    if continuation_authorization:r['continuation_authorization']=str(Path(continuation_authorization).resolve())
    if external_destination is not None:
        root=(safe_disposable(external_destination) if request['scope']==DISPOSABLE else safe_audit(external_destination))
        if root.is_relative_to(Path(request['output']).resolve()) or root.is_relative_to(PRIOR_ROOT) or root.is_relative_to(SECOND_ROOT):
            raise ValueError('External verification cannot change a package or prior run')
        root.mkdir(parents=True,exist_ok=False);r['audit_output']=str(root)
    path=root/(stage+'_request.json');create(path,r)
    report=run([str(ROOT/'.venv/bin/python'),'-m','tools.expanded_v18.worker',str(path),stage],root/(stage+'_process.log'),seconds)
    p=root/(stage+'_worker_result.json');report['worker_result']=strict_read(p) if p.exists() else None
    if report['status']=='COMPLETED' and (not report['worker_result'] or report['worker_result']['status']!='COMPLETED'):
        report['status']='INCOMPLETE'
    if report['status']=='PROCESS_FAILED' and report['worker_result']:report['status']=report['worker_result']['status']
    create(root/(stage+'_process_receipt.json'),report)
    return report
