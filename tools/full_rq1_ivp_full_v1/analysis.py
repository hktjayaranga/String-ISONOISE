"""Descriptive paired seed analysis; all 120 intended outcomes remain visible."""
from collections import Counter
from statistics import mean,median,stdev
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from .profile import bindings,RELEASE


def analyze(verification):
    m,p=bindings();r=load(RELEASE);root=Path(m['output_root']);audit=audit_ledger(m,root)
    rows=[];results={}
    for j in r['learning_jobs']:
        t=audit['terminal'].get(j['job_id']);status=t['status'] if t else 'INTERRUPTED_UNVERIFIED' if j['job_id'] in audit['started'] else 'NOT_ATTEMPTED'
        record=load(root/'runs'/j['job_id']/'terminal.json') if t and (root/'runs'/j['job_id']/'terminal.json').exists() else {}
        out=dict(job=j,status=status,metrics=record.get('metrics') if status=='VERIFIED' else None,
                 class_metrics=record.get('class_metrics') if status=='VERIFIED' else None,
                 noise=record.get('noise'),queries=record.get('queries'),runtime=record.get('runtime'),
                 reason=record.get('reason') or record.get('failure'),reused_pilot=j['job_id'] in r['reuse_job_ids'])
        rows.append(out);results[j['job_id']]=out
    pairs=[]
    for pair in r['comparisons']:
        c=results[pair['clean_job_id']];n=results[pair['noisy_job_id']];ok=c['status']==n['status']=='VERIFIED'
        pairs.append(dict(pair,complete=ok,clean_status=c['status'],noisy_status=n['status'],
                          noisy_minus_clean_accuracy=n['metrics']['accuracy']-c['metrics']['accuracy'] if ok else None,
                          missing_pair_delta_bounds=None if ok else [-1,1]))
    summaries={}
    for arm in ('NOISY_05','NOISY_10','NOISY_20'):
        group=[v for v in pairs if v['arm']==arm];xs=[v['noisy_minus_clean_accuracy'] for v in group if v['complete']];missing=30-len(xs)
        summaries[arm]={'intended_pairs':30,'complete_pairs':len(xs),'incomplete_pairs':missing,
                        'mean':mean(xs) if xs else None,'median':median(xs) if xs else None,
                        'sample_sd':stdev(xs) if len(xs)>1 else None,'range':[min(xs),max(xs)] if xs else None,
                        'all_intended_pair_mean_bounds':[(sum(xs)-missing)/30,(sum(xs)+missing)/30]}
    return {'verification':verification,'run_counts':dict(Counter(v['status'] for v in rows)),
            'intended_runs':120,'runs':rows,'pairs':pairs,'paired_summary':summaries,
            'interpretation':'One selected subject and fixed length-separated source-agreement population; seeds measure conditional stochastic variability, not independent subjects. Descriptive SD/range and missing-pair bounds are not confidence intervals. No effectiveness or broad population claim follows from operational GO.'}
