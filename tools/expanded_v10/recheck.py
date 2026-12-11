"""One explicit disposable control for diagnostic interference, never a final retry."""
from pathlib import Path
import threading
import time
from .common import *


def main():
    plan=dict(scope='DISPOSABLE_NONFINAL_SMOKE',subject_id='393-A-bug-13915086-13915488',
        reason='Original MemoryError traceback ended in optional phase diagnostic append; verify once after optional diagnostics cannot mask the kernel exception',
        original_attempt=str(OUT/'deadline_cases/02'),new_attempt=str(OUT/'diagnostic_recheck/02_instrumentation_control'),
        automatic_retry=False,reserved_final_execution=False,whole_unit_seconds=900,memory_bytes=1536*1024**2,
        changed_scientific_parameters=[],max_concurrent_units=1,worker_sha256=sha(Path(__file__).with_name('worker.py')))
    create(OUT/'diagnostic_recheck_plan_before_execution.json',plan)
    while not (OUT/'seven_deadline_execution_report.json').exists():time.sleep(2)
    from .controller import perform
    from .monitor import sample
    from .verification import audit_completed
    old=next(r for r in cases() if r['subject_id']==plan['subject_id'])
    settings=read(Path(old['evidence'])/'unit_request.json')
    settings.update(output=plan['new_attempt'],unit_timeout=900,unit_id=digest(['V10_DISPOSABLE_DIAGNOSTIC_CONTROL',settings['unit_id']]))
    settings['investigation_plan_sha256']=sha(OUT/'diagnostic_recheck_plan_before_execution.json')
    stop=threading.Event()
    def observe():
        while not stop.is_set():
            sample();stop.wait(1)
    observer=threading.Thread(target=observe,daemon=True);observer.start()
    started=time.monotonic()
    try:result=perform(settings,timeout=900)
    finally:stop.set();observer.join(3)
    folder=Path(settings['output']);profile=read(folder/'profile_summary.json') if (folder/'profile_summary.json').exists() else None
    if result['status']=='COMPLETED':audit=audit_completed(folder)
    else:
        from tools.expanded_v9.schema import validate
        validate(read(folder/'failed_result.json'));audit=None
    residual=sample()
    row=dict(family=old['family'],subject_id=old['subject_id'],status=result['status'],runtime_seconds=time.monotonic()-started,
        output=str(folder),profile=profile,execution=result['execution'],query_budget=audit['actual_queries'] if audit else None,
        original_attempt_preserved=True,original_attempt=str(OUT/'deadline_cases/02'),remaining_workers_in_this_exec_namespace=residual)
    create(OUT/'diagnostic_recheck_execution_report.json',row)
    print(row['subject_id'],row['status'],row['runtime_seconds'],flush=True)


if __name__=='__main__':main()
