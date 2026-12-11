"""Independent clean-label audit after generation, outside detection/query budgets."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import sys
import time

from .common import *


def worker(request):
    worker_limits(90)
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.oracle.trusted_oracle import UnitDeadline
    r=read(request);out=Path(r['output']);e=load_evidence(out/'fresh_clean')
    receipt=read(out/'receipt.json');subject=r['subject']
    backend=oracle(subject,receipt,out/'build',UnitDeadline(time.monotonic()+60),timeout=2)
    errors=[];completed=0
    for x,label in e.T.items():
        try:
            b,g=backend.run('buggy',x),backend.run('golden',x)
            from string_isonoise.models import Label
            observed=Label.PASS if b==g else Label.FAIL
            row=dict(input=list(x),recorded_label=label.value,observed_label=observed.value,
                status='MATCH' if label is observed else 'LABEL_DISAGREEMENT',
                buggy_output_sha256=digest(b),golden_output_sha256=digest(g))
            if label is not observed:
                b2,g2=backend.run('buggy',x),backend.run('golden',x)
                row['repeat_observed_label']='Pass' if b2==g2 else 'Fail'
                row['repeat_output_stable']=b==b2 and g==g2
            if label is not observed:errors.append(row)
            completed+=1
        except Exception as exc:
            row=dict(input=list(x),recorded_label=label.value,observed_label=None,status='UNLABELLED_EXECUTION',
                error_type=type(exc).__name__,reason=str(exc));errors.append(row)
        append(out/'independent_clean_label_probe.jsonl',row)
    report=dict(status='PASS' if not errors else 'FAIL',training_count=len(e.T),completed_labels=completed,
        errors=errors,scope='INDEPENDENT_PREPARATION_AUDIT_NOT_SISON_QUERIES',subject_id=subject['subject_identifier'])
    create(out/'independent_clean_label_audit.json',report)


def one(out):
    result=run([sys.executable,'-m','tools.expanded_v9.reference_audit','--worker',str(out/'request.json')],out/'reference_audit.log',65)
    create(out/'reference_audit_execution.json',result)
    if not (out/'independent_clean_label_audit.json').exists():
        create(out/'independent_clean_label_audit.json',dict(status='NOT_TESTED',reason=result['status'],metrics=None))
    return str(out),read(out/'independent_clean_label_audit.json')['status']


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--worker');a=p.parse_args()
    if a.worker:return worker(a.worker)
    matrix=read(OUT/'compatibility_matrix_200.json')['subjects']
    dirs=[Path(x['output']) for x in matrix if (Path(x['output'])/'fresh_clean/manifest.json').exists()]
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for f in as_completed([pool.submit(one,x) for x in dirs]):
            r=f.result();rows.append(r);print(len(rows),*r,flush=True)
    create(OUT/'independent_clean_reference_audit_index.json',dict(artifacts=rows))


if __name__=='__main__':main()
