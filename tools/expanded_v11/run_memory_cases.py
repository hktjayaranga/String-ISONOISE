"""One new finite resource-management control per failed subject; no retries."""
import time
from .common import *
from .controller import perform


def main():
    ids = ['393-A-bug-13915086-13915488', '393-A-bug-14052177-14052206', '41-C-bug-10643130-10643148']
    roots = ['02_instrumentation_control', '03_error_capture_control', '04_error_capture_control']
    plan = dict(subjects=ids, whole_unit_seconds=900, address_space_bytes=1536*1024**2,
        concurrent_units=1, reclaim_interval_fits=100, N=30, D=22, seed=7601, rate=.1,
        scope='DISPOSABLE_NONFINAL_SMOKE', automatic_retries=False, learner_changed=False,
        implementations={str(p):sha(p) for p in Path(__file__).parent.glob('*.py')})
    create(OUT/'memory_control_plan_before_execution.json', plan)
    reports = []
    for index, (sid, root) in enumerate(zip(ids, roots)):
        settings = read(V10/'diagnostic_recheck'/root/'request.json')
        assert settings['subject']['subject_identifier'] == sid
        directory = OUT/'memory_cases'/f'{index:02d}'
        settings.update(output=str(directory), unit_id=digest(['V11_DISPOSABLE_RECLAMATION',settings['unit_id']]))
        settings['v11_plan_sha256'] = sha(OUT/'memory_control_plan_before_execution.json')
        started = time.monotonic()
        result = perform(settings, timeout=900)
        row = dict(subject_id=sid, status=result['status'], seconds=time.monotonic()-started,
                   output=str(directory), execution=result['execution'])
        for key, name in [('profile','profile_summary.json'),('reclamation','reclamation_summary.json'),('failure','execution_failure.json')]:
            row[key] = read(directory/name) if (directory/name).exists() else None
        if result['status'] == 'COMPLETED':
            from tools.expanded_v10.verification import audit_completed
            row['independent_raw_audit'] = audit_completed(directory)
        create(directory/'investigation.json',row)
        append(OUT/'memory_progress.jsonl',row);reports.append(row)
        print(sid,result['status'],row['seconds'],flush=True)
    create(OUT/'three_memory_execution_results.json',dict(subjects=reports,new_reserved_final_units_executed=0))


if __name__ == '__main__': main()
