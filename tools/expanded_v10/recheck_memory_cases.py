"""Two explicit controls for memory failures whose initial exceptions were lost."""
from pathlib import Path
import threading
import time
from .common import *


def main():
    ids=['393-A-bug-14052177-14052206','41-C-bug-10643130-10643148']
    plan=dict(scope='DISPOSABLE_NONFINAL_SMOKE',subject_ids=ids,
        reason='Earlier initiating exceptions were lost when error publication encountered MemoryError. Verify once with frozen, failure-reserved diagnostic scaffolding.',
        whole_unit_seconds=900,memory_bytes=1536*1024**2,N=30,D=22,seed=7601,rate=.1,
        automatic_retry=False,scientific_parameters_changed=False,reserved_final_execution=False,
        worker_sha256=sha(Path(__file__).with_name('worker.py')),max_concurrent_units=1)
    create(OUT/'remaining_memory_controls_plan_before_execution.json',plan)
    while not (OUT/'diagnostic_recheck_execution_report.json').exists():time.sleep(2)
    from .controller import perform
    from .monitor import sample
    from .verification import audit_completed
    reports=[]
    for index,sid in enumerate(ids,3):
        assert sha(Path(__file__).with_name('worker.py'))==plan['worker_sha256']
        old=next(r for r in cases() if r['subject_id']==sid)
        settings=read(Path(old['evidence'])/'unit_request.json')
        directory=OUT/'diagnostic_recheck'/f'{index:02d}_error_capture_control'
        settings.update(output=str(directory),unit_timeout=900,unit_id=digest(['V10_DISPOSABLE_ERROR_CAPTURE_CONTROL',settings['unit_id']]))
        settings['investigation_plan_sha256']=sha(OUT/'remaining_memory_controls_plan_before_execution.json')
        stop=threading.Event()
        def observe():
            while not stop.is_set():sample();stop.wait(1)
        observer=threading.Thread(target=observe,daemon=True);observer.start();started=time.monotonic()
        try:result=perform(settings,timeout=900)
        finally:stop.set();observer.join(3)
        profile=read(directory/'profile_summary.json') if (directory/'profile_summary.json').exists() else None
        if result['status']=='COMPLETED':audit=audit_completed(directory)
        else:
            from tools.expanded_v9.schema import validate
            validate(read(directory/'failed_result.json'));audit=None
        row=dict(family=old['family'],subject_id=sid,status=result['status'],runtime_seconds=time.monotonic()-started,
            output=str(directory),profile=profile,execution=result['execution'],query_budget=audit['actual_queries'] if audit else None,
            original_attempt_preserved=True,original_attempt=str(OUT/'deadline_cases'/f'{index:02d}'),
            remaining_workers_in_this_exec_namespace=sample())
        create(directory/'control_investigation.json',row);reports.append(row)
        append(OUT/'remaining_memory_controls_progress.jsonl',row);print(sid,result['status'],row['runtime_seconds'],flush=True)
    create(OUT/'remaining_memory_controls_execution_report.json',dict(subjects=reports,new_reserved_final_units_executed=0))


if __name__=='__main__':main()
