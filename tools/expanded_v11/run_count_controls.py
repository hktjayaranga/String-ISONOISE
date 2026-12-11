"""Finite follow-up for a concrete, independently tested count-replay change.

Wait for the sequential GC controls so the one-unit concurrency rule is kept.
No terminal attempt is overwritten or automatically retried as a scientific unit.
"""
import time
from .common import *


def main():
    create(OUT/'exact_count_followup_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL',
        reason='GC removes memory growth but the largest case still hits 900s. Test exact-count replay, with sparse-matrix and full-trace equivalence gates.',
        prerequisite='Prior sequential GC controls finished, matrix/trace tests passed, and cross-family raw equivalence passed',
        whole_unit_seconds=900,address_space_bytes=1536*1024**2,N=30,D=22,seed=7601,rate=.1,
        concurrent_units=1,automatic_retry=False,
        implementation={str(p):sha(p) for p in Path(__file__).parent.glob('*.py')}))
    deadline=time.monotonic()+3600
    while not (OUT/'three_memory_execution_results.json').exists():
        if time.monotonic()>deadline:raise TimeoutError('Prerequisite controls did not finish; no follow-up units started')
        time.sleep(2)
    from .counted_controls import main as check
    check()
    eq=read(OUT/'count_replay_cross_family/cross_family_equivalence_results.json')
    if eq['status']!='PASS':raise ValueError('Scientific equivalence gate failed; target controls not started')
    from .counted_controller import perform
    reports=[]
    for index,name in enumerate(['02_instrumentation_control','03_error_capture_control','04_error_capture_control']):
        settings=read(V10/'diagnostic_recheck'/name/'request.json')
        directory=OUT/'count_memory_cases'/str(index)
        settings.update(output=str(directory),unit_id=digest(['V11_EXACT_COUNT_ENGINEERING_CONTROL',settings['unit_id']]))
        started=time.monotonic();result=perform(settings,timeout=900)
        row=dict(subject_id=settings['subject']['subject_identifier'],status=result['status'],
            elapsed_seconds=time.monotonic()-started,execution=result['execution'],output=str(directory))
        for key,file in [('profile','profile_summary.json'),('reclamation','reclamation_summary.json'),('count_replay','count_replay_summary.json'),('failure','execution_failure.json')]:
            row[key]=read(directory/file) if (directory/file).exists() else None
        if result['status']=='COMPLETED':
            from tools.expanded_v10.verification import audit_completed
            row['independent_raw_audit']=audit_completed(directory)
        create(directory/'investigation.json',row);reports.append(row)
        append(OUT/'count_memory_progress.jsonl',row)
        print(row['subject_id'],row['status'],row['elapsed_seconds'],flush=True)
    create(OUT/'exact_count_target_execution_results.json',dict(subjects=reports,new_reserved_final_units_executed=0))


if __name__=='__main__':main()
