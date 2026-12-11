"""Seven sequential, explicitly disposable tests at the proposed 900 s ceiling."""
from pathlib import Path
import time
from .common import *


def main():
    from .controller import perform
    from tools.expanded_v9.schema import validate
    selected=[r for r in cases() if r['independent_clean_reference']=='PASS']
    assert len(selected)==7
    plan=dict(scope='DISPOSABLE_NONFINAL',whole_unit_seconds=900,max_concurrent_units=1,
        cpu_seconds=930,address_space_bytes=1536*1024**2,process_limit=4096,seed=7601,rate=.1,N=30,D=22,
        policy='User authorizes bounded investigation at proposed limits; production approval remains absent',
        subject_ids=[r['subject_id'] for r in selected],inputs='Exact retained V9 fresh evidence; no regeneration or label alteration')
    create(OUT/'deadline_plan_before_execution.json',plan)
    results=[]
    for index,r in enumerate(selected):
        directory=OUT/'deadline_cases'/f'{index:02d}'
        settings=read(Path(r['evidence'])/'unit_request.json')
        settings.update(output=str(directory),unit_timeout=900,unit_id=digest(['V10_DISPOSABLE_900',settings['unit_id']]))
        settings['v10_origin']=dict(v9_request=str(Path(r['evidence'])/'unit_request.json'),v9_request_sha256=sha(Path(r['evidence'])/'unit_request.json'))
        started=time.monotonic();result=perform(settings,timeout=900)
        profile=read(directory/'profile_summary.json') if (directory/'profile_summary.json').exists() else None
        row=dict(subject_id=r['subject_id'],family=r['family'],status=result['status'],output=str(directory),
            runtime_seconds=time.monotonic()-started,profile=profile,execution=result['execution'],
            query_budget=None if result['status']!='COMPLETED' else validate(read(directory/'result.json'))['query_budget'])
        create(directory/'deadline_investigation.json',row);results.append(row)
        append(OUT/'deadline_progress.jsonl',row);print(index+1,r['subject_id'],result['status'],row['runtime_seconds'],flush=True)
    create(OUT/'seven_deadline_execution_report.json',dict(scope='DISPOSABLE_NONFINAL',subjects=results,new_reserved_final_units_executed=0))


if __name__=='__main__':main()
