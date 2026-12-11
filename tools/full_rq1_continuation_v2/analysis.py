"""All 120 intended identities, including the two permanently failed outcomes."""
from collections import Counter
from statistics import mean,median,stdev
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_oracle_replay_v2.admission import intent
from .profile import bindings,historical


def analyze(verification):
    m,p,r=bindings();old,prior=historical(m);i=intent()
    root=Path(m['output_root']);audit=audit_ledger(m,root)
    oldroot=Path(i['source_output_root']);results={};rows=[]
    for j in old['plan']['learning']:
        key=j['job_id'];previous=key in prior['started'];a=prior if previous else audit
        directory=oldroot if previous else root;t=a['terminal'].get(key)
        status=t['status'] if t else 'INTERRUPTED_UNVERIFIED' if key in a['started'] else 'NOT_ATTEMPTED'
        saved=load(directory/'runs'/key/'terminal.json') if t else {}
        row={'job':j,'status':status,'evidence_root':str(directory),'historical_consumed':previous,
             'metrics':saved.get('metrics') if status=='VERIFIED' else None,
             'class_metrics':saved.get('class_metrics') if status=='VERIFIED' else None,
             'noise':saved.get('noise'),'queries':saved.get('queries'),'runtime':saved.get('runtime'),
             'reason':saved.get('reason') or saved.get('failure')}
        rows.append(row);results[key]=row
    release=load(bound(i['source_full_release']));pairs=[]
    for pair in release['comparisons']:
        c,n=(results[pair[k]] for k in ('clean_job_id','noisy_job_id'))
        ok=c['status']==n['status']=='VERIFIED'
        pairs.append(dict(pair,complete=ok,clean_status=c['status'],noisy_status=n['status'],
            noisy_minus_clean_accuracy=n['metrics']['accuracy']-c['metrics']['accuracy'] if ok else None,
            missing_pair_delta_bounds=None if ok else [-1,1]))
    summary={}
    for arm in ('NOISY_05','NOISY_10','NOISY_20'):
        group=[v for v in pairs if v['arm']==arm];xs=[v['noisy_minus_clean_accuracy'] for v in group if v['complete']]
        missing=30-len(xs)
        summary[arm]={'intended_pairs':30,'complete_pairs':len(xs),'incomplete_pairs':missing,
                      'mean':mean(xs) if xs else None,'median':median(xs) if xs else None,
                      'sample_sd':stdev(xs) if len(xs)>1 else None,
                      'range':[min(xs),max(xs)] if xs else None,
                      'all_intended_pair_mean_bounds':[(sum(xs)-missing)/30,(sum(xs)+missing)/30]}
    return {'verification':verification,'intended_runs':120,'run_counts':dict(Counter(v['status'] for v in rows)),
            'runs':rows,'pairs':pairs,'paired_summary':summary,
            'majority_baseline':{'label':'PASS','accuracy':232/256,'FAIL_recall':0.0,
                                 'FAIL_precision':None,'FAIL_f1':None},
            'interpretation':'One selected subject and the unchanged fixed length-separated source-agreement population. Seeds measure conditional stochastic variability, not independent subjects. SD/range and missing-pair bounds are descriptive, not confidence intervals. Both historical failures remain in the denominator. Technical replay correction does not change learning or add an evaluation seed; replay provenance is reported per run.'}
