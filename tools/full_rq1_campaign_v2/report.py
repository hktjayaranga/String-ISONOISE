"""Complete-grid denominators and descriptive within-subject RQ1 contrasts."""
from __future__ import annotations
from collections import Counter,defaultdict
from pathlib import Path
from .common import *
from .ledger import replay
from .manifest import job_id


def summarize(manifest,root,*,rehash=True):
    from .ledger import audit_ledger
    audit_ledger(manifest,root,rehash=rehash)
    root=Path(root);rows=replay(root/'outcomes.jsonl');starts={r['job_id'] for r in rows if r['event']=='START'}
    terminals={r['job_id']:r for r in rows if r['event']=='TERMINAL'}
    verified={};outcomes=[]
    for job in manifest['plan']['learning']:
        row=terminals.get(job['job_id']);status=row['status'] if row else 'INTERRUPTED_UNVERIFIED' if job['job_id'] in starts else 'NOT_ATTEMPTED'
        metrics=None
        if row and row['status']=='VERIFIED':
            run=root/'runs'/job['job_id'];require(sha(run/'terminal.json')==row['terminal_sha256'] and sha(run/'file_inventory.json')==row['inventory_sha256'] and
                                               (not rehash or load(run/'file_inventory.json')==inventory(run)),'Completed evidence changed')
            record=load(run/'terminal.json');metrics=record['metrics'];verified[job['job_id']]=record
        details={}
        path=root/'runs'/job['job_id']/'terminal.json'
        if row and path.is_file():
            require(not row.get('terminal_sha256') or sha(path)==row['terminal_sha256'], 'Terminal evidence changed')
            terminal=load(path)
            details={k:terminal.get(k) for k in ('class_metrics','noise','queries','runtime','elapsed_seconds','failure_category','failure','started_at_utc','ended_at_utc')}
            details['timed_out']=terminal['status']=='FAILED_TIMEOUT' or any((terminal.get(k) or {}).get('timed_out',False) for k in ('worker','evaluation','verification'))
            details['phase_elapsed_seconds']={k:(terminal.get(k) or {}).get('elapsed_seconds',(terminal.get('runtime') or {}).get(k)) for k in ('worker','evaluation','verification')}
        outcomes.append(dict(job,status=status,metrics=metrics,**details))
    contrasts=[];subject_rate=defaultdict(list)
    for s in manifest['subjects']:
        for seed in SEEDS:
            clean=verified.get(job_id(s['canonical_identity'],seed,'CLEAN'))
            for arm,rate in ARMS[1:]:
                noisy=verified.get(job_id(s['canonical_identity'],seed,arm));delta=None
                if clean and noisy:
                    require(clean['dataset_sha256']==noisy['dataset_sha256'],'Paired held-out set differs')
                    delta=noisy['metrics']['accuracy']-clean['metrics']['accuracy']
                    subject_rate[(s['canonical_identity'],rate)].append(delta)
                contrasts.append({'subject':s['canonical_identity'],'family':s['benchmark_family'],'seed':seed,'rate':rate,
                                  'noisy_minus_clean_accuracy':delta,'complete_pair':delta is not None})
    aggregates=[{'subject':s['canonical_identity'],'family':s['benchmark_family'],
                 'configuration_identity':s.get('configuration_identity','PENDING_IN_SYNTHETIC_FIXTURE'),
                 'rate':rate,'planned_seeds':30,'complete_seeds':len(subject_rate[(s['canonical_identity'],rate)]),
                 'mean_accuracy_difference':sum(subject_rate[(s['canonical_identity'],rate)])/len(subject_rate[(s['canonical_identity'],rate)])
                 if subject_rate[(s['canonical_identity'],rate)] else None}
                for s in manifest['subjects'] for _,rate in ARMS[1:]]
    by_family={f:dict(Counter(r['status'] for r in outcomes if r['family']==f)) for f in FAMILIES}
    preflight=[]
    for job in manifest['plan']['preflight']:
        row=terminals.get(job['job_id']);path=root/'runs'/job['job_id']/'terminal.json'
        details=load(path) if row and path.is_file() else {}
        if row and row.get('terminal_sha256'):require(sha(path)==row['terminal_sha256'],'Preflight terminal changed')
        preflight.append(dict(job,status=row['status'] if row else 'NOT_ATTEMPTED',failure=details.get('failure'),
                              elapsed_seconds=details.get('elapsed_seconds'),evidence_path=str(path) if path.exists() else None))
    return {'planned_learning_runs':len(outcomes),'planned_clean_references':len(manifest['subjects'])*30,
            'planned_noisy_runs':len(manifest['subjects'])*90,'planned_paired_contrasts':len(contrasts),
            'outcome_counts':dict(Counter(r['status'] for r in outcomes)),
            'attempted_learning_runs':sum(r['status']!='NOT_ATTEMPTED' for r in outcomes),
            'verified_learning_runs':sum(r['status']=='VERIFIED' for r in outcomes),
            'timed_out_learning_runs':sum(bool(r.get('timed_out')) for r in outcomes),
            'outcome_counts_by_family':by_family,
            'source_preflight_outcomes':preflight,
            'source_preflight_counts':dict(Counter(r['status'] for r in preflight)),
            'blocked_learning_job_ids':sorted({r['job_id'] for r in rows if r['event']=='BLOCKED'}),
            'configuration_count':len({s.get('configuration_identity',s['canonical_identity']) for s in manifest['subjects']}),
            'complete_pairs':sum(r['complete_pair'] for r in contrasts),'outcomes':outcomes,'contrasts':contrasts,
            'subject_rate_descriptive_aggregation':aggregates,
            'inference':'No inferential tests or population-level claims; repeated seeds and shared CLEAN references remain dependent.'}
