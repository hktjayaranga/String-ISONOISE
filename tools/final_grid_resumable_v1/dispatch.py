"""Explicit governed transport; no replacement of legacy authorization globals."""
import sys
from pathlib import Path
from tools.final_grid_v2.common import read,sha,digest,require,artifact_list
from tools.final_grid_v2.evidence_store import create
from .authorization import authorize_unit
from tools.final_grid_resourcewait_v1.transport import supervise

def perform(settings, *, study, controls, new_bytes_before=0):
    c=settings['campaign']; uid=settings['unit_id']; output=Path(settings['output'])
    authorize_unit(c,uid,settings)
    from tools.expanded_v9.controller import verify_final_settings
    from tools.expanded_v10.verification import validate_record
    verify_final_settings(settings)
    admin=Path(c['epoch_root'])/'units'/uid
    claim=read(Path(c['consumed_root'])/(uid+'.json'))
    require(claim==read(admin/'intent.json') and claim['unit_id']==uid and claim['epoch_root']==c['epoch_root']
            and claim['settings_sha256']==digest(settings),'Missing or foreign one-time dispatch intent')
    require(not output.exists(), 'Consumed output: no retry')
    output.mkdir(parents=True,exist_ok=False)
    create(output/'claim.json',dict(settings_sha256=digest(settings),unit_id=uid,status='CLAIMED'))
    create(output/'request.json',settings)
    create(admin/'ticket.json',dict(request_sha256=sha(output/'request.json'),campaign_sha256=digest(c)))
    execution=supervise(c,[sys.executable,'-m','tools.final_grid_resumable_v1.worker_guard',str(output/'request.json'),str(admin/'owner.json')],
        output/'worker.log',controls['whole_unit_seconds'],group=study.unit('unit-'+uid),controls=controls,
        handshake=admin/'owner.json',new_bytes_before=new_bytes_before)
    execution['observed_status']=execution['status']
    if execution['status'] not in {'COMPLETED','TIMEOUT','PROCESS_FAILED','INTERRUPTED'}:
        execution['status']='PROCESS_FAILED'
    status=execution['status']; reason=None
    if (output/'result.json').is_file():
        try:
            row=read(output/'result.json'); validate_record(row)
            require(status=='COMPLETED' and row['status']=='COMPLETED','Incomplete worker result')
        except Exception as exc:
            status='FAILED';reason=str(exc)
    else:
        status='INCOMPLETE' if status=='COMPLETED' else status
        reason='Worker did not publish a complete validated result'
    if status!='COMPLETED':
        from tools.expanded_v9.common import configuration
        import json
        s=settings['subject']
        failure=dict(schema_version=9,scope=settings['scope'],unit_id=uid,subject_id=s['subject_identifier'],
            family=s['benchmark_family'],configuration=configuration(s),source_sha256=s['buggy_sha256'],
            reference_sha256=s['golden_sha256'],suite_sha256=s['original_suite_sha256'],seed=settings['seed'],
            requested_rate=settings['rate'],algorithm_sha256=settings['algorithm_sha256'],environment_sha256=settings['environment_sha256'],
            status=status,runtime_seconds=execution['runtime_seconds'],metrics=None,failure_reason=reason or execution['status'],conditions={})
        for name in ['NC','RND','SISON','FULL']:
            calls=output/(name+'_trusted_calls.jsonl')
            rows=[json.loads(line) for line in calls.read_text().splitlines()] if calls.is_file() else []
            failure['conditions'][name]=dict(status='INCOMPLETE',actual_trusted_queries=None,metrics=None,
                partial_completed_trusted_queries=sum(x.get('event')=='RETURNED' for x in rows),
                attempted_calls=sum(x.get('event')=='STARTED' for x in rows),failure_reason=failure['failure_reason'])
        create(output/'failed_result.json',failure)
    completion=dict(status=status,unit_id=uid,execution=execution,failure_reason=reason,
                    artifacts=artifact_list(output),metrics_available=status=='COMPLETED')
    create(output/'completion.json',completion)
    return completion
