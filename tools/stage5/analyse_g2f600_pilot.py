#!/usr/bin/env python3
"""Summarize every pilot candidate and independently apply the approved rule."""
from pathlib import Path
from collections import defaultdict,Counter
import csv,statistics
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic,digest,now,hashes
from string_isonoise.experiment.runner import source_identity,fingerprint
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'results/stage5/g2f600';OUT=BASE/'uncapped-pilot-experiment'


def summarize(rows):
    complete=[r for r in rows if r['outcome']=='completed']
    out=dict(planned=len(rows),completed=len(complete),outcomes=dict(Counter(r['outcome'] for r in rows)))
    if not complete:return out
    mean=lambda f:statistics.mean(f(r) for r in complete)
    out.update(precision=mean(lambda r:r['detection']['precision']),recall=mean(lambda r:r['detection']['recall']),f1=mean(lambda r:r['detection']['f1']),queries=mean(lambda r:r['query']['SISON']['trusted_relabelling_queries']),runtime_seconds=mean(lambda r:r['runtime_seconds']),confirmed=mean(lambda r:r['query']['SISON']['confirmed_noisy_labels']),corrections_per_query=mean(lambda r:r['query']['SISON']['noisy_labels_per_query']),random_queries=mean(lambda r:r['query']['RND']['trusted_relabelling_queries']),random_confirmed=mean(lambda r:r['query']['RND']['confirmed_noisy_labels']),random_corrections_per_query=mean(lambda r:r['query']['RND']['noisy_labels_per_query']),recovery={n:mean(lambda r:r['recovery'][n]['accuracy']) for n in ['NC','RND','SISON','FULL']})
    return out


def main():
    audit=read_json(OUT/'independent-audit.json');assert audit['verdict']=='PASS' and audit['checked']==2700
    rows=audit['rows'];grouped=defaultdict(list)
    for r in rows:grouped[(r['N'],r['D'])].append(r)
    assert len(grouped)==25 and all(len(v)==108 for v in grouped.values())
    candidates=[];supplement=[]
    for (N,D),units in sorted(grouped.items()):
        row=dict(N=N,D=D,eligible=all(r['outcome']=='completed' for r in units),**summarize(units))
        # Ineligible candidates retain descriptive partial results, never selection scores.
        gs=defaultdict(lambda:defaultdict(list))
        for r in units:
            if r['outcome']=='completed':gs[r['group']][r['subject']].append(r['detection']['f1'])
        row['group_mean_f1']=statistics.mean(statistics.mean(statistics.mean(scores) for scores in subjects.values()) for subjects in gs.values()) if gs else None
        candidates.append(row)
        for field in ['rate','benchmark','subject','group']:
            sub=defaultdict(list)
            for r in units:sub[r.get(field,'unavailable')].append(r)
            for value,part in sub.items():supplement.append(dict(N=N,D=D,dimension=field,value=value,**summarize(part)))
    eligible=[r for r in candidates if r['eligible']]
    tied=[];best=None
    if eligible:
        best=max(r['f1'] for r in eligible)
        close=[r for r in eligible if best-r['f1']<=.01]
        q=min(r['queries'] for r in close);tied=[r for r in close if r['queries']==q]
    status='NO_FEASIBLE_PARAMETER_CANDIDATE' if not eligible else 'unique_winner' if len(tied)==1 else 'unresolved_tie'
    automatic=read_json(OUT/'summaries/parameters.json')
    expected_status='no_feasible_candidates' if not eligible else status
    assert automatic['selection']['status']==expected_status
    assert {(r['N'],r['D']) for r in automatic['selection']['tied']}=={(r['N'],r['D']) for r in tied}
    for r in automatic['candidates']:
        row=next(v for v in candidates if (v['N'],v['D'])==(r['N'],r['D']))
        assert abs(row['f1']-r['score'])<1e-12 and abs(row['queries']-r['queries'])<1e-12 and r['units']==108
    result=dict(status=status,completed=now(),best_mean_f1=best,tied=tied,candidates=candidates,approved_rule='Complete 108-unit candidates only; mean F1 within 0.01 of best; minimum mean actual SISON queries; no further tie-breaker',audit_sha256=digest(OUT/'independent-audit.json'))
    atomic(OUT/'parameter-analysis.json',result);atomic(OUT/'supplementary-analysis.json',supplement)
    fields=['N','D','eligible','planned','completed','precision','recall','f1','queries','random_queries','confirmed','corrections_per_query','runtime_seconds','group_mean_f1']
    with (OUT/'parameter-comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(candidates)
    atomic(OUT/'failure-report.json',[r for r in rows if r['outcome']!='completed'])
    if status=='unique_winner':
        freeze=read_json(OUT/'candidate_parameters.json')
        assert freeze['status']=='provisional_unique_pilot_winner'
        winner=tied[0]
        assert all(freeze['parameters'][k]==winner[k] for k in ['N','D'])
        assert freeze['source_sha256']==source_identity()
        assert freeze['summary_sha256']==fingerprint(automatic)
        assert freeze['manifest_sha256']==fingerprint(read_json(OUT/'manifest.json'))
        freeze['status']='frozen_unique_pilot_winner'
        atomic(OUT/'frozen_parameters.json',freeze)
        atomic(OUT/'accepted-parameter-freeze.json',dict(status='INDEPENDENTLY_VERIFIED_PILOT_WINNER',recorded_at=now(),parameters=freeze['parameters'],frozen_artifact=str(OUT/'frozen_parameters.json'),frozen_sha256=digest(OUT/'frozen_parameters.json'),protocol_sha256=digest(BASE/'uncapped-pilot-preparation/protocol-receipt.json'),handoff_sha256=read_json(BASE/'uncapped-pilot-preparation/protocol-receipt.json')['handoff_sha256'],accepted_manifest_sha256=digest(BASE/'corpus-report/clean-accepted-subjects.json'),analysis_sha256=digest(OUT/'parameter-analysis.json'),independent_audit_sha256=digest(OUT/'independent-audit.json'),source_sha256=source_identity(),final_seeds=None,final_repetitions=None,stage6_executed=False))
    print(status,[(r['N'],r['D']) for r in tied],flush=True)

if __name__=='__main__':main()
