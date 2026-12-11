"""Two sequential disposable controls of the unchanged production-compatible path."""
from .common import *


def main():
    from tools.expanded_v11 import execution_controller as dispatcher
    from tools.expanded_v10.verification import audit_completed
    sources=[V11/'final_dispatch_controls/2',V11/'final_dispatch_controls/1']
    create(OUT/'controller_control_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL_SMOKE',
        reason='One C and one two-component Python control of the actual V11 dispatcher; reuse existing development evidence; no fresh production data or reserved IDs.',
        subjects=[read(p/'request.json')['subject']['subject_identifier'] for p in sources],
        output_routing_only='Scoped V11 dispatcher.OUT override to the new assessment; worker/kernel sources unchanged',
        resource_mode='GC_ONLY',max_concurrent_units=1,whole_unit_seconds=900,
        automatic_retry=False,implementation={str(ROOT/'tools/expanded_v11'/n):sha(ROOT/'tools/expanded_v11'/n) for n in
          ['execution_controller.py','execution_worker.py','campaign_authorization.py','memory.py','supervision.py']}))
    reports=[];previous=dispatcher.OUT;dispatcher.OUT=OUT
    try:
        for i,source in enumerate(sources):
            request=read(source/'request.json');destination=OUT/'controller_disposable_checks'/str(i)
            request.update(scope='DISPOSABLE_NONFINAL_SMOKE',output=str(destination),resource_mode='GC_ONLY',
                unit_id=digest(['V12_AUDIT_ONLY',request['unit_id'],i]))
            receipt=dispatcher.perform(request,timeout=900)
            row=dict(subject=request['subject']['subject_identifier'],status=receipt['status'],output=str(destination))
            if receipt['status']=='COMPLETED':
                row['raw_audit']=audit_completed(destination)
                row['raw_exactly_matches_previous']=read(destination/'raw_evidence_bundle.json')==read(source/'raw_evidence_bundle.json')
                row['trace_exactly_matches_previous']=read(destination/'trace.json')==read(source/'trace.json')
                row['resume_returns_original_receipt']=dispatcher.perform(request,timeout=900,resume=True)==receipt
                result=read(destination/'result.json')
                row['four_conditions']=list(sorted(result['conditions']))
                row['query_budget']=result['query_budget']
                row['resources']=receipt['execution']['resources']
            reports.append(row)
            print(row['subject'],row['status'],flush=True)
            if receipt['status']!='COMPLETED':break
    finally:dispatcher.OUT=previous
    passed=len(reports)==2 and all(r['status']=='COMPLETED' and r.get('raw_exactly_matches_previous') and r.get('trace_exactly_matches_previous') and r.get('resume_returns_original_receipt') for r in reports)
    create(OUT/'actual_controller_check_results.json',dict(status='PASS' if passed else 'FAIL',subjects=reports,
        production_dataset_scope='NOT_TESTED_NO_APPROVED_PRODUCTION_EVIDENCE',reserved_units_executed=0))
    if not passed:raise SystemExit(1)


if __name__=='__main__':main()
