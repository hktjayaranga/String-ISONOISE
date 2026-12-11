"""Two cheap actual-dispatch controls after the sequential target investigations."""
from .common import *


def main():
    from .execution_controller import perform
    from tools.expanded_v10.verification import audit_completed
    reports=[]
    first=OUT/'count_replay_cross_family/cross_family_controls/0'
    sources=[(first,'EXACT_DOCUMENT_COUNT_REPLAY_GC'),(OUT/'count_replay_two_component','EXACT_DOCUMENT_COUNT_REPLAY_GC'),(first,'GC_ONLY')]
    create(OUT/'final_dispatch_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL',
       reason='Verify new cohort-aware final dispatcher containment/worker route; same already-tested data and no final approvals.',
       source_requests=[dict(path=str(s/'request.json'),mode=m) for s,m in sources],max_concurrent_units=1))
    for index,(source,mode) in enumerate(sources):
        settings=read(source/'request.json');output=OUT/'final_dispatch_controls'/str(index)
        settings.update(output=str(output),resource_mode=mode,unit_id=digest(['V11_FINAL_DISPATCH_DISPOSABLE',settings['unit_id'],mode]))
        result=perform(settings,timeout=900)
        equal=result['status']=='COMPLETED' and read(output/'raw_evidence_bundle.json')==read(source/'raw_evidence_bundle.json')
        trace=result['status']=='COMPLETED' and read(output/'trace.json')==read(source/'trace.json')
        audit=audit_completed(output) if result['status']=='COMPLETED' else None
        reports.append(dict(subject_id=settings['subject']['subject_identifier'],status=result['status'],
                            mode=mode,raw_equal=equal,trace_equal=trace,audit=audit,output=str(output)))
        print(reports[-1]['subject_id'],result['status'],equal,trace,flush=True)
    create(OUT/'final_dispatch_integration_results.json',dict(subjects=reports,
       status='PASS' if all(r['status']=='COMPLETED' and r['raw_equal'] and r['trace_equal'] for r in reports) else 'FAIL',
       approved_production_execution='NOT_TESTED_NO_APPROVED_DATASET'))


if __name__=='__main__':main()
