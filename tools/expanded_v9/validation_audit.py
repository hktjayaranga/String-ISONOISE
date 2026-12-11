"""Repeat every proposed held-out reference label without exposing it to learning."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import sys
import time
from .common import *


def worker(request):
    worker_limits(140)
    from tools.expanded_v7.packaging import source_input
    from string_isonoise.oracle.trusted_oracle import UnitDeadline
    r=read(request);out=Path(r['output']);receipt=read(out/'receipt.json')
    backend=oracle(r['subject'],receipt,out/'build',UnitDeadline(time.monotonic()+120),timeout=2)
    errors=[];count=0
    for source in r['split']['validation']:
        x=source_input(source)
        try:
            values=[];outputs=[]
            for _ in range(2):
                b,g=backend.run('buggy',x),backend.run('golden',x)
                values.append('PASS' if b==g else 'FAIL');outputs.append([digest(b),digest(g)])
            record=dict(input=list(x),expected=source['label'].upper(),labels=values,output_hashes=outputs,
                status='MATCH' if all(v==source['label'].upper() for v in values) and outputs[0]==outputs[1] else 'UNSTABLE_OR_DISAGREEMENT')
        except Exception as exc:
            record=dict(input=list(x),expected=source['label'].upper(),status='UNLABELLED_EXECUTION',
                error_type=type(exc).__name__,reason=str(exc),label=None)
        count+=1
        if record['status']!='MATCH':errors.append(record)
        append(out/'heldout_repeat_probe.jsonl',record)
    result=dict(status='PASS' if not errors else 'FAIL',distinct_inputs=count,errors=errors,
        scope='INDEPENDENT_FIXED_HELDOUT_CHECK_NO_LEARNER_ACCESS')
    create(out/'heldout_repeat_audit.json',result)


def one(row):
    out=Path(row['output']);result=run([sys.executable,'-m','tools.expanded_v9.validation_audit','--worker',str(out/'request.json')],out/'heldout_repeat.log',125)
    create(out/'heldout_repeat_execution.json',result)
    if not (out/'heldout_repeat_audit.json').exists():create(out/'heldout_repeat_audit.json',dict(status='NOT_TESTED',reason=result['status']))
    return row['subject_id'],read(out/'heldout_repeat_audit.json')['status']


def main():
    p=argparse.ArgumentParser();p.add_argument('--worker');a=p.parse_args()
    if a.worker:return worker(a.worker)
    rows=read(OUT/'compatibility_matrix_200.json')['subjects'];result=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for f in as_completed([pool.submit(one,r) for r in rows]):
            r=f.result();result.append(r);print(len(result),*r,flush=True)
    create(OUT/'heldout_repeat_audit_index.json',dict(subjects=result))


if __name__=='__main__':main()
