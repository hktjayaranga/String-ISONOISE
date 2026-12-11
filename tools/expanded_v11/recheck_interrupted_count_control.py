"""Explicit disposable recheck after the host interrupted target 2; create only."""
import time
from .common import *


def main():
    from .counted_controller import perform
    from tools.expanded_v10.verification import audit_completed
    old=OUT/'count_memory_cases/2'
    if (old/'completion.json').exists():
        raise ValueError('Original target completed; recheck is forbidden')
    if not (old/'claim.json').exists() or not (old/'fit_progress.jsonl').exists():
        raise ValueError('Missing interrupted disposable evidence')
    settings=read(V10/'diagnostic_recheck/04_error_capture_control/request.json')
    destination=OUT/'count_memory_cases/2_explicit_recheck_after_host_interruption'
    settings.update(output=str(destination),unit_id=digest(['V11_EXPLICIT_DISPOSABLE_RECHECK_AFTER_HOST_INTERRUPTION',settings['unit_id']]))
    create(OUT/'explicit_recheck_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL',
        reason='Prior count control has an incomplete claim following host/session interruption; original files are preserved.',
        interrupted_claim=str(old/'claim.json'),recheck_output=str(destination),
        whole_unit_seconds=900,address_space_bytes=1536*1024**2,
        automatic_final_retry=False,concurrent_units=1))
    started=time.monotonic()
    result=perform(settings,timeout=900)
    row=dict(subject_id=settings['subject']['subject_identifier'],status=result['status'],
        elapsed_seconds=time.monotonic()-started,execution=result['execution'],output=str(destination),
        prior_incomplete_output=str(old))
    for key,name in [('profile','profile_summary.json'),('reclamation','reclamation_summary.json'),
                     ('count_replay','count_replay_summary.json'),('failure','execution_failure.json')]:
        row[key]=read(destination/name) if (destination/name).exists() else None
    if result['status']=='COMPLETED':row['independent_raw_audit']=audit_completed(destination)
    create(destination/'investigation.json',row)
    create(OUT/'explicit_interrupted_case_recheck_result.json',row)
    print(row['subject_id'],row['status'],row['elapsed_seconds'],flush=True)


if __name__=='__main__':main()
