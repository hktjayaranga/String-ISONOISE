"""Fresh bounded children; immutable stage logs and explicit incomplete outcomes."""
from .common import *
from tools.expanded_v11.supervision import run


def phase(request,stage,external_destination=None,remaining=None):
    limits={'prepare':'prepare_seconds','build':'build_seconds','learn':'learning_seconds',
        'verify':'independent_verification_seconds','external_verify':'independent_verification_seconds'}
    seconds=request['resources'][limits[stage]]
    if remaining is not None:seconds=min(seconds,remaining)
    if seconds<=0:raise TimeoutError('Whole-subject generation deadline exhausted')
    r=dict(request,stage_seconds=seconds)
    root=Path(request['output'])
    if external_destination is not None:
        root=safe_audit(external_destination)
        if root.is_relative_to(Path(request['output']).resolve()):raise ValueError('External audit cannot modify the immutable package')
        root.mkdir(parents=True,exist_ok=False);r['audit_output']=str(root)
    path=root/(stage+'_request.json');create(path,r)
    report=run([str(ROOT/'.venv/bin/python'),'-m','tools.expanded_v13.worker',str(path),stage],
        root/(stage+'_process.log'),seconds)
    worker=root/(stage+'_worker_result.json')
    report['worker_result']=strict_read(worker) if worker.exists() else None
    if report['status']=='COMPLETED' and (not report['worker_result'] or report['worker_result']['status']!='COMPLETED'):
        report['status']='INCOMPLETE'
    if report['status']=='PROCESS_FAILED' and report['worker_result']:
        report['status']=report['worker_result']['status']
    create(root/(stage+'_process_receipt.json'),report)
    return report
