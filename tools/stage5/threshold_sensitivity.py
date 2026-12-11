#!/usr/bin/env python3
"""Descriptive development-only F1 sensitivity; never approves a criterion."""
import argparse
from collections import Counter
import csv
import itertools
import json
from pathlib import Path
import statistics

from string_isonoise.stage4.common import atomic, digest, now
from string_isonoise.stage5.allocation import load_allocation


def analyse(summary, allocation, thresholds):
    assigned = {r['subject_key']:r for r in allocation['proposal']['subjects']}
    records = summary['subjects']
    if len({r['subject_key'] for r in records}) != len(records) or set(assigned) != {r['subject_key'] for r in records}:
        raise ValueError('Screening/allocation identity mismatch')
    development = []
    for row in records:
        frozen = assigned[row['subject_key']]
        if row['allocation'] != frozen['allocation']:
            raise ValueError('Allocation changed in screening result')
        if row['allocation'] == 'reserved_final':
            if row['outcome'] != 'NOT_SCREENED' or 'metrics' in row:
                raise ValueError('Reserved-final performance must remain unobserved')
            continue
        if row['outcome'] in {'NOT_SCREENED','INTERRUPTED','INTERNAL_ERROR','VALIDATION_EXECUTION_FAILED','HANDOFF_INVALID','BENCHMARK_UNAVAILABLE'}:
            raise ValueError('Development screening is incomplete or requires failure investigation')
        development.append(row)
    usable = [r for r in development if r.get('metrics') and not r['metrics']['one_class_collapse']]
    if len(usable)<2:
        raise ValueError('At least two non-collapsing development models required for quartiles')
    def family(row):
        return row['subject_id'].split('/')[0] if row['benchmark']=='introclass' else row['benchmark']
    def distribution(label):
        values = sorted(r['metrics'][label]['f1'] for r in usable)
        q1,q2,q3 = statistics.quantiles(values,n=4,method='inclusive')
        bins = Counter()
        for v in values:
            name = '0' if v==0 else '(0,0.10)' if v<.10 else '[0.10,0.25)' if v<.25 else '[0.25,0.50)' if v<.50 else '[0.50,0.75)' if v<.75 else '[0.75,1.00]'
            bins[name]+=1
        return dict(n=len(values),minimum=min(values),q1=q1,median=q2,q3=q3,maximum=max(values),
                    histogram={k:bins[k] for k in ['0','(0,0.10)','[0.10,0.25)','[0.25,0.50)','[0.50,0.75)','[0.75,1.00]']},
                    sorted_values=values)
    pairs=[]
    for p,f in itertools.product(thresholds,repeat=2):
        passed=[r for r in usable if r['metrics']['Pass']['f1']>=p and r['metrics']['Fail']['f1']>=f]
        pairs.append(dict(Pass_min_f1=p,Fail_min_f1=f,total=len(passed),
                     by_benchmark={k:sum(family(r)==k for r in passed) for k in ['checksum','syllables','codeflaws','quixbugs']},
                     distinct_allocation_groups=len({assigned[r['subject_key']]['group_id'] for r in passed}),
                     subject_keys=sorted(r['subject_key'] for r in passed)))
    rows=[dict(subject_key=r['subject_key'],benchmark=family(r),group_id=assigned[r['subject_key']]['group_id'],
               Pass_f1=r['metrics']['Pass']['f1'],Fail_f1=r['metrics']['Fail']['f1'],
               Pass_support=r['metrics']['Pass']['support'],Fail_support=r['metrics']['Fail']['support'],
               validation_size=r['metrics']['validation_size']) for r in usable]
    return dict(status='EXPLORATORY_NOT_APPROVED',development_count=len(development),noncollapsing_count=len(usable),
                reserved_final_unscored=sum(r['allocation']=='reserved_final' for r in records),
                development_outcomes=dict(Counter(r['outcome'] for r in development)),
                quartile_method='statistics.quantiles(n=4, method=inclusive); linear interpolation at (n-1)*p',
                weighting='one score per noncollapsing subject; related revisions are not independent observations',
                distributions={k:distribution(k) for k in ['Pass','Fail']},sensitivity=pairs,subjects=rows,
                zero_f1_subjects=[r for r in rows if min(r['Pass_f1'],r['Fail_f1'])==0],
                approval=None,thresholds_frozen=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--screening',type=Path,required=True)
    p.add_argument('--allocation',type=Path,required=True)
    p.add_argument('--handoff',type=Path,required=True)
    p.add_argument('--thresholds',type=float,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():p.error('Use a fresh output directory; analysis artifacts are immutable')
    if not args.thresholds or any(not 0<=v<=1 for v in args.thresholds) or len(set(args.thresholds))!=len(args.thresholds):
        p.error('Distinct exploratory thresholds in [0,1] required')
    allocation=load_allocation(args.allocation,args.handoff)
    result=analyse(json.loads(args.screening.read_text()),allocation,sorted(args.thresholds))
    result.update(created=now(),screening_sha256=digest(args.screening),allocation_sha256=digest(args.allocation),
                  handoff_sha256=digest(args.handoff),analysis_source_sha256=digest(__file__))
    args.output.mkdir(parents=True,exist_ok=False)
    atomic(args.output/'sensitivity.json',result)
    for name,rows in [('subject-scores',result['subjects']),('candidate-thresholds',
          [{k:v for k,v in row.items() if k not in {'by_benchmark','subject_keys'}}|row['by_benchmark'] for row in result['sensitivity']])]:
        with (args.output/f'{name}.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps({k:result[k] for k in ['status','development_count','noncollapsing_count','distributions']},indent=2))


if __name__=='__main__':main()
